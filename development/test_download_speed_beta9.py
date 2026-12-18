"""beta.9 download speed path: hash once, hard-link publish, 403 fails fast, 8 ranges.

Measured 18 Dec 2026 (10-minute YouTube video, real network): 4K export
40.5 s -> 32.3 s. YouTube throttles ranges above 10 MiB (282 MB: 3.6 s with
10 MiB pieces, 48 s with 20 or 40 MiB), so more connections, not bigger pieces.
"""
import hashlib, http.server, os, random, sys, tempfile, threading, unittest
from pathlib import Path
from types import SimpleNamespace
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))


class HashCache(unittest.TestCase):
    def test_same_file_hashed_once_and_changes_detected(self):
        import file_hash_cache
        folder = Path(tempfile.mkdtemp(prefix='scs-hash-'))
        path = folder / 'a.bin'; path.write_bytes(b'x' * 100_000)
        reads = []
        original = hashlib.file_digest
        def counting(f, d):
            reads.append(1); return original(f, d)
        file_hash_cache.hashlib.file_digest = counting
        try:
            first = file_hash_cache.sha256(path)
            self.assertEqual(first, hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(file_hash_cache.sha256(path), first)
            link = folder / 'b.bin'; file_hash_cache.link(path, link)
            self.assertEqual(file_hash_cache.sha256(link), first)
            self.assertEqual(len(reads), 1)                       # one read for all three
            os.link(path, folder / 'c.bin')                       # someone else's link: change time moves
            self.assertEqual(file_hash_cache.sha256(path), first)
            self.assertEqual(len(reads), 2)
            before = path.stat()                                  # same size AND same mtime, new content
            path.write_bytes(b'y' * 100_000)
            os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
            changed = file_hash_cache.sha256(path)
            self.assertNotEqual(changed, first)
            self.assertEqual(changed, hashlib.sha256(b'y' * 100_000).hexdigest())
            self.assertEqual(len(reads), 3)
        finally:
            file_hash_cache.hashlib.file_digest = original

    def test_download_queue_uses_cache(self):
        from native_download_queue import DownloadQueue
        import file_hash_cache
        folder = Path(tempfile.mkdtemp(prefix='scs-q-'))
        p = folder / 's.bin'; p.write_bytes(b'abc')
        self.assertEqual(DownloadQueue.digest(p), file_hash_cache.sha256(p))


class Publish(unittest.TestCase):
    def owner(self):
        return SimpleNamespace(cancelled=threading.Event())

    def test_same_drive_hard_link_never_overwrites(self):
        from desktop_url_session import publish
        root = Path(tempfile.mkdtemp(prefix='scs-pub-'))
        src = root / 'scratch' / 'result.mkv'; src.parent.mkdir(); src.write_bytes(b'video' * 1000)
        dest = root / 'out'; dest.mkdir()
        (dest / 'Name.mkv').write_bytes(b'existing')
        target = publish(src, dest, 'Name', self.owner())
        self.assertEqual(target.name, 'Name (1).mkv')
        self.assertEqual((dest / 'Name.mkv').read_bytes(), b'existing')
        self.assertEqual(target.read_bytes(), src.read_bytes())
        self.assertTrue(os.path.samefile(src, target))           # linked, not copied
        src.unlink()                                               # scratch cleanup keeps the output
        self.assertEqual(target.read_bytes(), b'video' * 1000)

    def test_copy_when_link_impossible(self):
        import desktop_url_session as s
        root = Path(tempfile.mkdtemp(prefix='scs-pub2-'))
        src = root / 'r.mkv'; src.write_bytes(b'data' * 500)
        dest = root / 'out'
        original = os.link
        def refuse(*a, **k): raise OSError(18, 'cross-device link')
        s_os = __import__('os'); s_os.link = refuse
        try:
            target = s.publish(src, dest, 'X', self.owner())
        finally:
            s_os.link = original
        self.assertEqual(target.read_bytes(), src.read_bytes())
        self.assertFalse(os.path.samefile(src, target))


class DeniedRange(unittest.TestCase):
    def test_403_is_not_retried_on_the_same_url(self):
        import yt_dlp
        from web.parallel_fetch import fetch, denied, workers_for, WORKERS
        blob = random.Random(3).randbytes(600_000)
        hits = {'range': 0}
        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                a, b = self.headers['Range'].split('=')[1].split('-'); a, b = int(a), min(int(b), len(blob) - 1)
                if a == 0 and b == 0:
                    self.send_response(206); self.send_header('Content-Range', f'bytes 0-0/{len(blob)}')
                    self.send_header('Content-Length', '1'); self.end_headers(); self.wfile.write(blob[:1]); return
                hits['range'] += 1
                self.send_response(403); self.send_header('Content-Length', '0'); self.end_headers()
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_address[1]}/m.mp4'
        folder = Path(tempfile.mkdtemp(prefix='scs-403-'))
        with yt_dlp.YoutubeDL({'quiet': True}) as ydl:
            with self.assertRaises(Exception) as caught:
                fetch(ydl.urlopen, url, {}, folder / 'a.mp4', piece=600_000, workers=1)
        server.shutdown()
        self.assertTrue(denied(caught.exception))
        self.assertEqual(hits['range'], 1)                         # was 3 tries before
        self.assertFalse((folder / 'a.mp4').exists() or (folder / 'a.mp4.part').exists())
        self.assertEqual(WORKERS, 8)
        self.assertEqual(workers_for('https://rr3---sn-x.googlevideo.com/videoplayback'), 8)


class InspectionReuse(unittest.TestCase):
    def save(self, expire_in, **extra):
        import json, time
        folder = Path(tempfile.mkdtemp(prefix='scs-reuse-'))
        url = f'https://rr1---sn-x.googlevideo.com/videoplayback?expire={int(time.time() + expire_in)}&itag=299'
        info = {'id': 'x', '_type': 'video', 'format_id': '18', 'requested_formats': [{'format_id': '18'}],
                'formats': [{'format_id': '299', 'protocol': 'https', 'url': url}], **extra}
        (folder / 'source-info.json').write_text(json.dumps(info), encoding='utf-8')
        return folder

    def test_reuse_only_fresh_youtube_inspection(self):
        from web.url_worker import fresh_inspection
        yt = {'url': 'https://www.youtube.com/watch?v=aqz-KE-bpKQ', 'reuse_info': True}
        reused = fresh_inspection(yt, self.save(6 * 3600))
        self.assertEqual(reused['formats'][0]['format_id'], '299')
        self.assertNotIn('requested_formats', reused)             # old selection never leaks
        self.assertIsNone(fresh_inspection(yt, self.save(10 * 60)))                 # expires within 30 min
        self.assertIsNone(fresh_inspection({**yt, 'reuse_info': False}, self.save(6 * 3600)))
        self.assertIsNone(fresh_inspection({'url': 'https://example.com/v', 'reuse_info': True}, self.save(6 * 3600)))
        self.assertIsNone(fresh_inspection(yt, Path(tempfile.mkdtemp())))           # retry: no saved file

    def test_youtube_retry_gets_no_saved_inspection(self):
        from desktop_url_session import WorkspaceSession
        import web.download_api
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp:
            session = WorkspaceSession('https://www.youtube.com/watch?v=aqz-KE-bpKQ', temp)
            info = session.root / 'inspect' / 'source-info.json'; info.parent.mkdir(); info.write_text('{}')
            session.metadata = {'_extractor_info': str(info)}
            from desktop_url_download import DesktopRenderer
            session.owner = DesktopRenderer()
            seen = []
            def action(job, owner, url, *a, **k):
                seen.append((job['folder'] / 'source-info.json').is_file())
                if len(seen) == 1:
                    (job['folder'] / 'download.stderr.log').write_text('HTTP Error 403: Forbidden')
                    raise ValueError('youtube_public_access_blocked')
                path = job['folder'] / 'source.mkv'; path.write_bytes(b'x')
                job.update(result_path=path, metadata={'selected_format_id': '299'})
            with patch.object(session, 'key', return_value=('299',)), patch.object(web.download_api, 'action', side_effect=action), \
                 patch('transient_retry.time.sleep'):
                session.prepare({'container': 'Auto'})
            session.close()
        self.assertEqual(seen, [True, False])


class KeepAlive(unittest.TestCase):
    """Pieces reuse one connection per worker; anything but 206 falls back to urlopen."""

    def serve(self, blob, redirect_kept=False):
        peers = set(); counts = {'kept': 0, 'urlopen': 0}
        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'
            def log_message(self, *a): pass
            def do_GET(self):
                peers.add(self.client_address[1])
                a, b = self.headers['Range'].split('=')[1].split('-'); a, b = int(a), min(int(b), len(blob) - 1)
                kept = self.headers.get('Accept-Encoding') == 'identity'
                if kept and redirect_kept and not (a == 0 and b == 0):
                    self.send_response(302); self.send_header('Location', self.path); self.send_header('Content-Length', '0'); self.end_headers(); return
                counts['kept' if kept else 'urlopen'] += 1
                self.send_response(206); self.send_header('Content-Range', f'bytes {a}-{b}/{len(blob)}')
                self.send_header('Content-Length', str(b - a + 1)); self.end_headers(); self.wfile.write(blob[a:b + 1])
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server, f'http://127.0.0.1:{server.server_address[1]}/m.mp4', peers, counts

    def test_connections_reused_and_bytes_identical(self):
        import yt_dlp
        from web.parallel_fetch import fetch
        blob = random.Random(11).randbytes(3_000_000)
        server, url, peers, counts = self.serve(blob)
        folder = Path(tempfile.mkdtemp(prefix='scs-ka-'))
        with yt_dlp.YoutubeDL({'quiet': True}) as ydl:
            fetch(ydl.urlopen, url, {}, folder / 'a.mp4', piece=100_000, workers=4)
        server.shutdown()
        self.assertEqual(hashlib.sha256((folder / 'a.mp4').read_bytes()).hexdigest(), hashlib.sha256(blob).hexdigest())
        self.assertEqual(fetch.last_stats['kept_alive_pieces'], 30)
        self.assertEqual(counts['kept'], 30)
        self.assertLessEqual(fetch.last_stats['connections'], 4)
        self.assertLessEqual(len(peers), 1 + 4)                   # probe + at most one socket per worker, not 30

    def test_non_206_answer_falls_back_to_urlopen(self):
        import yt_dlp
        from web.parallel_fetch import fetch
        blob = random.Random(12).randbytes(1_000_000)
        server, url, peers, counts = self.serve(blob, redirect_kept=True)
        folder = Path(tempfile.mkdtemp(prefix='scs-ka2-'))
        with yt_dlp.YoutubeDL({'quiet': True}) as ydl:
            fetch(ydl.urlopen, url, {}, folder / 'a.mp4', piece=100_000, workers=3)
        server.shutdown()
        self.assertEqual((folder / 'a.mp4').read_bytes(), blob)
        self.assertEqual(fetch.last_stats['kept_alive_pieces'], 0)
        self.assertEqual(fetch.last_stats['urlopen_pieces'], 10)

    def test_denied_message_matches_retry_detection(self):
        from web.parallel_fetch import HTTPDenied, denied
        error = HTTPDenied(403, 'Forbidden')
        self.assertTrue(denied(error))
        self.assertIn('http error 403', str(error).lower())        # transient_retry and download_errors look for this


class EarlyAudio(unittest.TestCase):
    def test_pick_audio_matches_sequential_choice(self):
        from web.url_worker import pick_audio
        info = {'formats': [
            {'format_id': '249', 'vcodec': 'none', 'acodec': 'opus', 'protocol': 'https', 'ext': 'webm'},
            {'format_id': '140', 'vcodec': 'none', 'acodec': 'mp4a.40.2', 'protocol': 'https', 'ext': 'm4a'},
            {'format_id': '251', 'vcodec': 'none', 'acodec': 'opus', 'protocol': 'https', 'ext': 'webm'},
            {'format_id': '299', 'vcodec': 'avc1', 'acodec': 'none', 'protocol': 'https', 'ext': 'mp4'}]}
        self.assertEqual(pick_audio(info, {'preferred_container': 'Auto'})['format_id'], '251')
        self.assertEqual(pick_audio(info, {'preferred_container': 'Auto', 'preview': True})['format_id'], '249')
        self.assertIsNone(pick_audio({'formats': []}, {}))


if __name__ == '__main__':
    unittest.main(verbosity=2)
