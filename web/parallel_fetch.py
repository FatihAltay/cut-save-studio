"""Parallel byte-range download of one direct HTTP(S) media file.

Like a torrent client, the file is split into fixed-size pieces that several
connections fetch at the same time; the pieces are written at their own offsets,
so the result is byte-identical to a single sequential download. Only plain
HTTP(S) files with a known size and working Range support use this path;
anything else (HLS, DASH manifests, servers without Range) is left to yt-dlp.

The size probe goes through the caller's guarded ``urlopen``. The pieces use
one persistent connection per worker thread (HTTP keep-alive) to the same
host: urllib opens a new TLS connection for every 10 MiB piece, and each new
connection starts slow. Measured 18 Dec 2026, YouTube 4K file (1.47 GB), 8
connections: 19.5 s with a new connection per piece, 13.7 s kept alive. These
are plain Python sockets, so the worker's socket audit (public addresses,
ports 80/443) still checks every connect. Any answer other than 206 for the
requested range (redirect, 200, server error) switches the remaining pieces
back to ``urlopen``.
"""
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PIECE_BYTES = 10 * 1024 * 1024   # YouTube throttles larger ranges: 20 or 40 MiB took 48 s instead of 3.6 s (282 MB, 18 Dec 2026)
WORKERS = 8
# googlevideo (YouTube) was once kept to one connection (occasional HTTP 403,
# no measured gain). Re-measured 18 Dec 2026, 313 MB 1080p: 1 connection
# 17.2-19.5 s, 4 connections 14.8-15.0 s, no 403 in 5 runs. A failure here still
# falls back to yt-dlp's own downloader, so parallel is the default again.
# 4K (1.47 GB) fetch, 18 Dec 2026: 4 connections 24.9 s, 8: 19.5 s, 12: 18.1 s,
# 16: 16.6 s. 8 keeps most of the gain with half the connections of 16.
SEQUENTIAL_HOSTS = ()


def workers_for(url):
    import os
    from urllib.parse import urlsplit
    if os.environ.get('SCS_PARALLEL_WORKERS'):
        return max(1, int(os.environ['SCS_PARALLEL_WORKERS']))
    host = (urlsplit(url).hostname or '').lower()
    return 1 if any(host == h or host.endswith('.' + h) for h in SEQUENTIAL_HOSTS) else WORKERS
READ_BYTES = 256 * 1024
RETRIES = 3


def denied(error):
    """HTTP 401/403 from the media server (signed URL refused)."""
    return getattr(error, 'status', None) in (401, 403) or getattr(error, 'code', None) in (401, 403)


class RangeUnsupported(Exception):
    """The server ignored Range or the size is unknown: use the normal downloader."""


class HTTPDenied(Exception):
    """401/403 on a kept-alive connection; worded like urllib's HTTPError."""
    def __init__(self, status, reason=''):
        super().__init__(f'HTTP Error {status}: {reason or "Forbidden"}')
        self.status = self.code = status


class _KeepAliveOff(Exception):
    """The server did not answer the range with 206: use urlopen from now on."""


class Connections:
    """One persistent HTTP(S) connection per worker thread to the file's host."""

    def __init__(self, url):
        from urllib.parse import urlsplit
        parts = urlsplit(url)
        self.scheme, self.host, self.port = parts.scheme, parts.hostname, parts.port
        self.target = (parts.path or '/') + ('?' + parts.query if parts.query else '')
        self.local = threading.local()
        self.opened = []
        self.lock = threading.Lock()
        self.context = None
        if self.scheme == 'https':
            import ssl
            import certifi
            # CA data, not a file path: OpenSSL cannot open some non-ASCII paths.
            self.context = ssl.create_default_context(cadata=Path(certifi.where()).read_text(encoding='utf-8'))

    @staticmethod
    def usable(url):
        import os
        from urllib.parse import urlsplit
        parts = urlsplit(url)
        return os.environ.get('SCS_KEEPALIVE', '1') != '0' and parts.scheme in ('http', 'https') and bool(parts.hostname) \
            and not parts.username and not parts.password

    def get(self):
        connection = getattr(self.local, 'connection', None)
        if connection is None:
            import http.client
            if self.scheme == 'https':
                connection = http.client.HTTPSConnection(self.host, self.port, timeout=15, context=self.context)
            else:
                connection = http.client.HTTPConnection(self.host, self.port, timeout=15)
            self.local.connection = connection
            with self.lock:
                self.opened.append(connection)
        return connection

    def drop(self):
        connection = getattr(self.local, 'connection', None)
        self.local.connection = None
        if connection is not None:
            try:
                connection.close()
            except OSError:
                pass

    def close(self):
        with self.lock:
            for connection in self.opened:
                try:
                    connection.close()
                except OSError:
                    pass
            self.opened.clear()


def _request(url, headers, start, end):
    from yt_dlp.networking import Request
    return Request(url, headers={**(headers or {}), 'Range': f'bytes={start}-{end}'})


def probe_size(urlopen, url, headers):
    """Total size from a 1-byte range request; raises RangeUnsupported otherwise."""
    with urlopen(_request(url, headers, 0, 0)) as response:
        status = getattr(response, 'status', None) or response.getcode()
        content_range = response.headers.get('Content-Range', '')
        response.read(1)
    match = re.fullmatch(r'bytes 0-0/(\d+)', content_range.strip())
    if status != 206 or not match:
        raise RangeUnsupported('range_not_supported')
    return int(match.group(1))


def fetch(urlopen, url, headers, destination, size=None, *, progress=None, cancelled=None,
          piece=PIECE_BYTES, workers=None):
    """Download ``url`` into ``destination``. Returns the byte count."""
    destination = Path(destination)
    workers = workers or workers_for(url)
    total = probe_size(urlopen, url, headers)
    if size and abs(int(size) - total) > 0 and int(size) > 0:
        # Extractor size is a hint; the server's own Content-Range is authoritative.
        size = total
    size = total
    if size <= 0:
        raise RangeUnsupported('empty_or_unknown_size')
    partial = destination.with_name(destination.name + '.part')
    with partial.open('xb') as f:
        f.truncate(size)
    lock = threading.Lock()
    done = {'bytes': 0}
    stop = threading.Event()
    kept = Connections(url) if Connections.usable(url) else None
    kept_on = threading.Event()
    if kept:
        kept_on.set()
    stats = {'kept_alive_pieces': 0, 'urlopen_pieces': 0}

    def copy(response, start, end, counter):
        """Write the range body at its offset; returns the byte count."""
        with partial.open('r+b') as out:
            out.seek(start)
            while counter[0] < end - start + 1:
                chunk = response.read(min(READ_BYTES, end - start + 1 - counter[0]))
                if not chunk:
                    break
                out.write(chunk)
                counter[0] += len(chunk)
                with lock:
                    done['bytes'] += len(chunk)

    def kept_alive(start, end, counter):
        connection = kept.get()
        connection.request('GET', kept.target, headers={**(headers or {}), 'Range': f'bytes={start}-{end}',
                                                        'Accept-Encoding': 'identity'})
        response = connection.getresponse()
        if response.status in (401, 403):
            response.read()
            raise HTTPDenied(response.status, response.reason)
        if response.status != 206 or not (response.getheader('Content-Range') or '').startswith(f'bytes {start}-'):
            response.close()
            kept.drop()
            raise _KeepAliveOff()
        copy(response, start, end, counter)
        if counter[0] == end - start + 1 and response.will_close:
            kept.drop()

    def one(start, end):
        for attempt in range(RETRIES):
            if stop.is_set() or (cancelled and cancelled()):
                raise RuntimeError('cancelled')
            counter = [0]
            try:
                if kept and kept_on.is_set():
                    try:
                        kept_alive(start, end, counter)
                        kind = 'kept_alive_pieces'
                    except _KeepAliveOff:
                        kept_on.clear()
                if not (kept and kept_on.is_set()) and not counter[0]:
                    with urlopen(_request(url, headers, start, end)) as response:
                        status = getattr(response, 'status', None) or response.getcode()
                        if status != 206 or not response.headers.get('Content-Range', '').startswith(f'bytes {start}-'):
                            raise RangeUnsupported('range_ignored')
                        copy(response, start, end, counter)
                    kind = 'urlopen_pieces'
                if counter[0] != end - start + 1:
                    raise OSError('short_range')
                with lock:
                    stats[kind] += 1
                return
            except RangeUnsupported:
                raise
            except Exception as error:
                if kept:
                    kept.drop()   # a failed keep-alive connection is never reused
                with lock:
                    done['bytes'] -= counter[0]
                # A denied URL stays denied: retrying the same signed URL only
                # delays the caller's fresh-URL retry.
                if attempt == RETRIES - 1 or denied(error):
                    raise
                time.sleep(0.5 * (attempt + 1))

    ranges = [(s, min(size, s + piece) - 1) for s in range(0, size, piece)]
    try:
        with ThreadPoolExecutor(max_workers=max(1, min(workers, len(ranges)))) as pool:
            futures = [pool.submit(one, s, e) for s, e in ranges]
            pending = set(futures)
            while pending:
                finished = {f for f in pending if f.done()}
                for f in finished:
                    f.result()   # re-raise the first failure
                pending -= finished
                if progress:
                    progress(done['bytes'], size)
                if cancelled and cancelled():
                    raise RuntimeError('cancelled')
                if pending:
                    time.sleep(0.1)
    except BaseException:
        stop.set()
        if kept:
            kept.close()
        try:
            partial.unlink()
        except OSError:
            pass
        raise
    fetch.last_stats = dict(stats, connections=len(kept.opened) if kept else 0)
    if kept:
        kept.close()
    if partial.stat().st_size != size or done['bytes'] != size:
        partial.unlink()
        raise OSError('incomplete_parallel_download')
    partial.rename(destination)
    if progress:
        progress(size, size)
    return size
