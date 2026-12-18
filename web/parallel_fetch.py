"""Parallel byte-range download of one direct HTTP(S) media file.

Like a torrent client, the file is split into fixed-size pieces that several
connections fetch at the same time; the pieces are written at their own offsets,
so the result is byte-identical to a single sequential download. Only plain
HTTP(S) files with a known size and working Range support use this path;
anything else (HLS, DASH manifests, servers without Range) is left to yt-dlp.

All requests go through the caller's guarded ``urlopen`` (same audited transport
as the rest of the worker).
"""
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PIECE_BYTES = 10 * 1024 * 1024   # YouTube serves <=10 MiB ranges without throttling
WORKERS = 4
# googlevideo (YouTube) was once kept to one connection (occasional HTTP 403,
# no measured gain). Re-measured 18 Dec 2026, 313 MB 1080p: 1 connection
# 17.2-19.5 s, 4 connections 14.8-15.0 s, no 403 in 5 runs. A failure here still
# falls back to yt-dlp's own downloader, so parallel is the default again.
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


class RangeUnsupported(Exception):
    """The server ignored Range or the size is unknown: use the normal downloader."""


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

    def one(start, end):
        for attempt in range(RETRIES):
            if stop.is_set() or (cancelled and cancelled()):
                raise RuntimeError('cancelled')
            received = 0
            try:
                with urlopen(_request(url, headers, start, end)) as response:
                    status = getattr(response, 'status', None) or response.getcode()
                    if status != 206 or not response.headers.get('Content-Range', '').startswith(f'bytes {start}-'):
                        raise RangeUnsupported('range_ignored')
                    with partial.open('r+b') as out:
                        out.seek(start)
                        while True:
                            chunk = response.read(min(READ_BYTES, end - start + 1 - received))
                            if not chunk:
                                break
                            out.write(chunk)
                            received += len(chunk)
                            with lock:
                                done['bytes'] += len(chunk)
                            if received >= end - start + 1:
                                break
                if received != end - start + 1:
                    raise OSError('short_range')
                return
            except RangeUnsupported:
                raise
            except Exception:
                with lock:
                    done['bytes'] -= received
                if attempt == RETRIES - 1:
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
        try:
            partial.unlink()
        except OSError:
            pass
        raise
    if partial.stat().st_size != size or done['bytes'] != size:
        partial.unlink()
        raise OSError('incomplete_parallel_download')
    partial.rename(destination)
    if progress:
        progress(size, size)
    return size
