"""Offline checks for the free-edition features (no network, synthetic media)."""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from runtime_paths import media_engine


class CutSources(unittest.TestCase):
    def test_chapters_and_keep_cuts(self):
        from cut_sources import chapter_cuts, keep_cuts, merge
        cuts = chapter_cuts([{'start': 0, 'end': 10, 'title': 'Giriş'}, {'start': 10, 'end': 25, 'title': 'Ana'},
                             {'start': 25, 'end': 25.05, 'title': 'boş'}], 20)
        self.assertEqual(cuts, [(0.0, 10.0, 'Giriş'), (10.0, 20.0, 'Ana')])
        self.assertEqual(merge([(5, 8), (7, 9), (1, 2)]), [(1.0, 2.0), (5.0, 9.0)])
        self.assertEqual(keep_cuts([(0, 3), (10, 12), (11, 15)], 20), [(3.0, 10.0), (15.0, 20.0)])
        self.assertEqual(keep_cuts([], 5), [(0.0, 5.0)])

    def test_sponsorblock_parsing_and_404(self):
        import io, urllib.error
        from cut_sources import sponsor_segments
        class Opener:
            def __init__(self, body=None, code=None):
                self.body, self.code = body, code
            def open(self, request, timeout):
                self.url = request.full_url
                if self.code:
                    raise urllib.error.HTTPError(request.full_url, self.code, 'x', {}, io.BytesIO())
                return io.BytesIO(json.dumps(self.body).encode())
        o = Opener([{'segment': [5, 9.5], 'category': 'sponsor'}, {'segment': [1, 2], 'category': 'unknown'}])
        self.assertEqual(sponsor_segments('abc123', opener=o), [(5.0, 9.5, 'sponsor')])
        self.assertIn('videoID=abc123', o.url)
        self.assertEqual(sponsor_segments('abc123', opener=Opener(code=404)), [])
        with self.assertRaises(ValueError):
            sponsor_segments('abc', categories=('bad',))


class Subtitles(unittest.TestCase):
    def test_vtt_rollup_cleanup_srt_and_cuts(self):
        from subtitle_tools import parse, to_srt, for_cuts
        vtt = """WEBVTT
Kind: captions

00:00:01.000 --> 00:00:03.000 align:start
Merhaba<00:00:01.500><c> dünya</c>

00:00:03.000 --> 00:00:03.010
Merhaba dünya

00:00:03.010 --> 00:00:06.000
Merhaba dünya
nasılsın

00:00:10.000 --> 00:00:12.000
son &amp; bitti
"""
        cues = parse(vtt)
        self.assertEqual([c[2] for c in cues], ['Merhaba dünya', 'nasılsın', 'son & bitti'])
        srt = to_srt(cues)
        self.assertIn('1\n00:00:01,000 --> 00:00:03,010\nMerhaba dünya', srt)   # 10 ms roll-up joined
        cut = for_cuts(cues, [(2.0, 4.0), (11.0, 13.0)])
        self.assertEqual([(round(a, 3), round(b, 3), t) for a, b, t in cut],
                         [(0.0, 1.01, 'Merhaba dünya'), (1.01, 2.0, 'nasılsın'), (2.0, 3.0, 'son & bitti')])


class Storyboard(unittest.TestCase):
    def test_tile_lookup(self):
        from storyboard_strip import tile_at
        board = {'rows': 5, 'columns': 5, 'fps': 0.5, 'fragments': [{'url': 'u0', 'duration': 50}, {'url': 'u1', 'duration': 30}]}
        self.assertEqual(tile_at(board, 0), (0, 0))
        self.assertEqual(tile_at(board, 49.9), (0, 24))
        self.assertEqual(tile_at(board, 50), (1, 0))
        self.assertEqual(tile_at(board, 65), (1, 12))
        self.assertEqual(tile_at(board, 999), (1, 24))


class Updates(unittest.TestCase):
    def test_version_order_and_release_choice(self):
        import io, app_update
        self.assertTrue(app_update.newer('0.3.0', '0.3.0-beta.9'))
        self.assertTrue(app_update.newer('0.3.0-beta.2', '0.3.0-beta.1'))
        self.assertFalse(app_update.newer('0.2.9', '0.3.0-beta.1'))
        self.assertFalse(app_update.newer('garbage', '0.3.0'))
        releases = [{'tag_name': 'v0.3.0-beta.2', 'html_url': 'https://github.com/o/r/releases/tag/v0.3.0-beta.2', 'prerelease': True},
                    {'tag_name': 'v0.2.9', 'html_url': 'https://github.com/o/r/releases/tag/v0.2.9'},
                    {'tag_name': 'v9.9.9', 'html_url': 'https://evil.example/x', 'draft': False}]
        class Opener:
            def open(self, request, timeout):
                return io.BytesIO(json.dumps(releases).encode())
        best = app_update.latest('o/r', opener=Opener())
        self.assertEqual(best['version'], '0.3.0-beta.2')   # foreign URL ignored
        self.assertIsNone(app_update.latest('bad repo name', opener=Opener()))


class Hardware(unittest.TestCase):
    def test_encoder_swap_keeps_everything_else(self):
        import hardware_encoding as hw
        command = ['ffmpeg', '-i', 'x', '-c:v', 'libx264', '-threads', '2', '-b:v', '4000k', '-preset', 'fast',
                   '-x264-params', 'fps=30/1:force-cfr=0', '-c:a', 'aac', 'out.mp4']
        with patch.object(hw, 'enabled', return_value=True), patch.object(hw, 'available', return_value={'H.264': 'h264_nvenc'}):
            out = hw.apply(command, 'H.264')
        self.assertEqual(out, ['ffmpeg', '-i', 'x', '-c:v', 'h264_nvenc', '-threads', '2', '-b:v', '4000k', '-preset', 'p2',
                               '-c:a', 'aac', 'out.mp4'])
        with patch.object(hw, 'enabled', return_value=False):
            self.assertEqual(hw.apply(command, 'H.264'), command)
        with patch.object(hw, 'enabled', return_value=True), patch.object(hw, 'available', return_value={}):
            self.assertEqual(hw.apply(command, 'H.264'), command)
        self.assertEqual(hw.apply(command, 'VP9'), command)


class Clipboard(unittest.TestCase):
    def test_candidate(self):
        from clipboard_link import candidate
        self.assertEqual(candidate(' https://youtu.be/abc '), 'https://youtu.be/abc')
        self.assertIsNone(candidate('https://a.com/x\nhttps://b.com/y'))
        self.assertIsNone(candidate('merhaba dünya'))
        self.assertIsNone(candidate('file:///C:/x'))


class Effects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='scs-effects-'))
        cls.src = cls.tmp / 'wide.mp4'
        subprocess.run([media_engine('ffmpeg'), '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=1280x720:r=25:d=2', '-f', 'lavfi',
                        '-i', 'sine=r=48000:d=2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(cls.src)], check=True)
        from desktop_url_download import DesktopRenderer
        cls.owner = DesktopRenderer()

    def probe(self, path):
        out = subprocess.run([media_engine('ffprobe'), '-v', 'error', '-show_streams', '-of', 'json', str(path)], capture_output=True, check=True).stdout
        return json.loads(out)['streams']

    def test_vertical_filter_math(self):
        from output_effects import vertical_filter
        self.assertTrue(vertical_filter(1920, 1080).startswith('crop=606:1080:'))
        self.assertIn('scale=606:1080', vertical_filter(1920, 1080))      # never upscales
        self.assertIn('scale=1080:1920', vertical_filter(3840, 2160))
        self.assertTrue(vertical_filter(720, 1600).startswith('crop=720:1280:'))

    def test_vertical_and_animated_outputs(self):
        from output_effects import vertical, animated
        folder = self.tmp / 'out'; folder.mkdir(exist_ok=True)
        v = vertical(self.src, folder, self.owner)
        video = next(s for s in self.probe(v) if s['codec_type'] == 'video')
        self.assertEqual((video['width'], video['height']), (404, 720))
        self.assertTrue(any(s['codec_type'] == 'audio' for s in self.probe(v)))
        gif = animated(self.src, folder, 'GIF', self.owner)
        self.assertEqual(gif.read_bytes()[:6], b'GIF89a')
        self.assertEqual(self.probe(gif)[0]['width'], 480)
        webp = animated(self.src, folder, 'WEBP', self.owner, vertical_crop=True)
        self.assertEqual(webp.read_bytes()[8:12], b'WEBP')


class ParallelFetch(unittest.TestCase):
    def test_parallel_ranges_identical_and_range_refusal(self):
        import http.server, threading, hashlib, random
        import yt_dlp
        from web.parallel_fetch import fetch, RangeUnsupported, workers_for
        blob = random.Random(7).randbytes(1_234_567)
        class Handler(http.server.BaseHTTPRequestHandler):
            ranges = True
            def log_message(self, *a): pass
            def do_GET(self):
                header = self.headers.get('Range')
                if header and Handler.ranges:
                    a, b = header.split('=')[1].split('-'); a, b = int(a), min(int(b), len(blob) - 1)
                    self.send_response(206); self.send_header('Content-Range', f'bytes {a}-{b}/{len(blob)}')
                    self.send_header('Content-Length', str(b - a + 1)); self.end_headers(); self.wfile.write(blob[a:b + 1])
                else:
                    self.send_response(200); self.send_header('Content-Length', str(len(blob))); self.end_headers(); self.wfile.write(blob)
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_address[1]}/media.mp4'
        folder = Path(tempfile.mkdtemp(prefix='scs-fetch-'))
        seen = []
        with yt_dlp.YoutubeDL({'quiet': True}) as ydl:
            size = fetch(ydl.urlopen, url, {}, folder / 'a.mp4', piece=100_000, workers=4, progress=lambda d, t: seen.append(d))
            self.assertEqual(size, len(blob))
            self.assertEqual(hashlib.sha256((folder / 'a.mp4').read_bytes()).hexdigest(), hashlib.sha256(blob).hexdigest())
            self.assertEqual(seen[-1], len(blob))
            Handler.ranges = False
            with self.assertRaises(RangeUnsupported):
                fetch(ydl.urlopen, url, {}, folder / 'b.mp4')
            self.assertFalse((folder / 'b.mp4').exists() or (folder / 'b.mp4.part').exists())
        server.shutdown()
        # YouTube uses 8 parallel ranges (4K fetch 19.5 s with 8, 24.9 s with 4; 18 Dec 2026).
        self.assertEqual(workers_for('https://rr1---sn-abc.googlevideo.com/videoplayback?x'), 8)
        self.assertEqual(workers_for('https://cdn.example.com/v.mp4'), 8)


class QueueVariants(unittest.TestCase):
    def test_plan_and_queue_render_gif_webp_and_vertical(self):
        from download_output_plan import build_plan
        from native_download_queue import DownloadQueue
        from desktop_url_download import DesktopRenderer
        tmp = Path(tempfile.mkdtemp(prefix='scs-queue-'))
        src = tmp / 'source.mp4'
        subprocess.run([media_engine('ffmpeg'), '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=1280x720:r=25:d=6', '-f', 'lavfi',
                        '-i', 'sine=r=48000:d=6', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(src)], check=True)
        metadata = {'duration': 6, 'has_audio': True, 'formats': [{'id': '1', 'width': 1280, 'height': 720, 'fps': 25, 'vcodec': 'h264',
                    'acodec': 'aac', 'bytes': src.stat().st_size, 'extension': 'mp4'}]}
        groups = [{'name': 'Klip', 'time_cuts': [{'start_seconds': 1.0, 'end_seconds': 3.0}]}]
        outputs = [{'format': 'MP4', 'video_codec': 'Auto', 'audio_codec': 'Auto', 'vertical': True},
                   {'format': 'GIF', 'vertical': False}, {'format': 'WEBP', 'vertical': True}]
        plan = build_plan(metadata, {'resolution': 720, 'container': 'Auto'}, groups, outputs)
        self.assertEqual([p['kind'] for p in plan], ['video', 'animated', 'animated'])
        self.assertTrue(plan[0]['vertical'] and plan[0]['name'].endswith('_9x16'))
        out = tmp / 'out'; out.mkdir()
        queue = DownloadQueue(tmp / 'queue')
        jid = queue.add(src, plan, out)
        done = queue.run(jid, DesktopRenderer(), lambda job: None)
        names = sorted(Path(d['path']).suffix for d in done)
        self.assertEqual(names, ['.gif', '.mp4', '.webp'])
        mp4 = next(Path(d['path']) for d in done if d['path'].endswith('.mp4'))
        stream = json.loads(subprocess.run([media_engine('ffprobe'), '-v', 'error', '-select_streams', 'v:0', '-count_frames', '-show_entries',
                                            'stream=width,height,nb_read_frames', '-of', 'json', str(mp4)], capture_output=True, check=True).stdout)['streams'][0]
        self.assertEqual((stream['width'], stream['height'], int(stream['nb_read_frames'])), (404, 720, 50))


class TranslationGrouping(unittest.TestCase):
    def test_sentences_follow_punctuation_and_pauses(self):
        from subtitle_translate import sentences, distribute, code, route
        cues = [(0.0, 1.0, "the rabbit wakes up"), (1.0, 2.0, "and walks out of"), (2.0, 3.0, "his burrow."),
                (3.0, 4.0, "Then he"), (6.0, 7.0, "sees a butterfly")]
        self.assertEqual(sentences(cues), [(0, 3, 'the rabbit wakes up and walks out of his burrow. Then he'),
                                           (4, 4, 'sees a butterfly')])
        from subtitle_translate import translate_cues
        import subtitle_translate as st
        with patch.object(st, 'translate', side_effect=lambda texts, a, b, p=None: [t.upper() for t in texts]):
            out = translate_cues(cues, 'en', 'tr')
        self.assertEqual([t for _, _, t in out], ['THE RABBIT WAKES UP AND WALKS OUT OF HIS\nBURROW.', 'THEN HE', 'SEES A BUTTERFLY'])
        self.assertAlmostEqual(out[0][0], 0.0); self.assertGreater(out[1][0], 2.5); self.assertEqual(out[2][:2], (6.0, 7.0))
        spread = distribute('Tavşan uyanır ve yuvasından dışarı çıkar ve etrafa bakar.', cues[:3])
        self.assertEqual((spread[0][0], spread[-1][1]), (0.0, 3.0))
        self.assertTrue(all(len(line) <= 42 for _, _, t in spread for line in t.split('\n')))
        self.assertEqual((code('en-orig'), code('pt-BR'), code('zh-Hant'), code('de-DE')), ('en', 'pb', 'zt', 'de'))
        packages = [{'from_code': 'tr', 'to_code': 'en'}, {'from_code': 'en', 'to_code': 'de'}]
        self.assertEqual(route('tr', 'de', packages), [('tr', 'en'), ('en', 'de')])
        self.assertEqual(route('de', 'tr', packages), [('m2m', 'de', 'tr')])   # second engine covers it
        self.assertEqual(route('en', 'en-orig', packages), [])


class SeekStep(unittest.TestCase):
    def test_parse_label_and_persist(self):
        import seek_preferences as sp
        for text, value in (('5', 5.0), ('2,5', 2.5), ('1.5 sn', 1.5), ('1:30', 90.0), ('00:00:10', 10.0), (' 3 saniye', 3.0)):
            self.assertEqual(sp.parse(text), value)
        for bad in ('0', '-2', 'abc', '5000', '1::2', ''):
            with self.assertRaises(ValueError):
                sp.parse(bad)
        self.assertEqual((sp.label(1.0), sp.label(2.5), sp.label(90), sp.label(0.04)), ('1', '2,5', '1:30', '0,04'))
        folder = Path(tempfile.mkdtemp(prefix='scs-seek-'))
        with patch('platform_compat.modern_preference_file', lambda name: folder / name):
            self.assertEqual(sp.get(), 1.0)
            self.assertEqual(sp.set('7'), 7.0); self.assertEqual(sp.get(), 7.0)
            (folder / 'seek-step.json').write_text('{"seconds": "broken"}', encoding='utf-8'); self.assertEqual(sp.get(), 1.0)


class Transient403(unittest.TestCase):
    def run_with(self, logs, url='https://www.youtube.com/watch?v=abc', error='youtube_public_access_blocked'):
        import threading, transient_retry as tr
        root = Path(tempfile.mkdtemp(prefix='scs-retry-')); calls = []; retries = []
        class Owner: cancelled = threading.Event()
        def fake_action(job, owner, u, *a, **k):
            calls.append(job['folder'].name)
            text = logs[len(calls) - 1] if len(calls) <= len(logs) else None
            if text is None:
                job['result_path'] = job['folder'] / 'ok.mp4'; return
            (job['folder'] / 'download.stderr.log').write_text(text, encoding='utf-8'); raise ValueError(error)
        def make_job():
            folder = root / f'try{len(calls)}'; folder.mkdir(); return {'folder': folder}
        with patch('web.download_api.action', fake_action):
            try:
                job = tr.action_with_retry(make_job, Owner(), url, 'download', sleep=lambda s: None, on_retry=lambda n, d: retries.append((n, d)))
                return 'ok', len(calls), retries, job
            except ValueError as exc:
                return str(exc), len(calls), retries, None

    def test_temporary_403_is_retried_with_fresh_folders(self):
        result, calls, retries, job = self.run_with(['ERROR: unable to download video data: HTTP Error 403: Forbidden'])
        self.assertEqual((result, calls, retries), ('ok', 2, [(1, 2.0)]))   # first retry after 2 s
        self.assertEqual(job['retries'], 1)
        result, calls, _, _ = self.run_with(['HTTP Error 403'] * 5)
        self.assertEqual((result, calls), ('youtube_public_access_blocked', 3))   # gives up after 3 attempts

    def test_real_denials_and_other_sites_are_not_retried(self):
        for text in ('Sign in to confirm you\'re not a bot. HTTP Error 403', 'Private video', 'This video is age-restricted; HTTP Error 403',
                     'Video unavailable. This content is not available in your country'):
            self.assertEqual(self.run_with([text])[1], 1, text)
        self.assertEqual(self.run_with(['HTTP Error 403'], url='https://vimeo.com/1')[1], 1)
        self.assertEqual(self.run_with(['HTTP Error 403'], error='extractor_failed')[1], 1)


class LocalesAndEngines(unittest.TestCase):
    def test_new_strings_translated_in_every_main_language(self):
        import re, localization
        from development.locale_additions_free_edition import LANGS, T
        ph = re.compile(r'\{\d+\}')
        for code in LANGS:
            catalog = json.loads((R / 'locales' / f'{code}.json').read_text(encoding='utf-8'))
            for source in T:
                self.assertIn(source, catalog, (code, source))
                self.assertEqual(sorted(ph.findall(catalog[source])), sorted(ph.findall(source)), (code, source))
        import download_extras_ui
        old = localization.language
        try:
            localization.language = 'de'
            self.assertEqual(str(download_extras_ui.t('subs_download')), 'Ausgewählte Untertitel herunterladen')
            self.assertEqual(str(download_extras_ui.t('sponsor_done', 3)), '3 Sponsorabschnitte entfernt; der Rest wird zu einem Video zusammengefügt.')
        finally:
            localization.language = old

    def test_channel_copy_complete(self):
        copy = json.loads((R / 'assets/shared/channel_copy.json').read_text(encoding='utf-8'))
        for code, values in copy.items():
            self.assertEqual([k for k in copy['en'] if k not in values], [], code)

    def test_second_engine_routing(self):
        import subtitle_translate as st
        packages = [{'from_code': 'en', 'to_code': 'tr'}, {'from_code': 'tr', 'to_code': 'en'}, {'from_code': 'en', 'to_code': 'de'}]
        self.assertEqual(st.route('tr', 'de', packages), [('tr', 'en'), ('en', 'de')])          # Argos first
        self.assertEqual(st.route('en', 'hy', packages), [('m2m', 'en', 'hy')])                 # M2M-100 fallback
        self.assertEqual(st.route('pt-BR', 'ka', packages), [('m2m', 'pt', 'ka')])
        self.assertIsNone(st.route('en', 'mi', packages))                                        # neither engine
        self.assertIsNone(st.route('en', 'tt', packages))

    def test_verify_streams_hashes(self):
        import hashlib, subtitle_translate as st, tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'x.bin'; data = b'abc' * 5_000_000; path.write_bytes(data)
            self.assertTrue(st._verify(path, 'sha256', hashlib.sha256(data).hexdigest()))
            self.assertTrue(st._verify(path, 'git', hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()))
            self.assertFalse(st._verify(path, 'sha256', '0' * 64))
        self.assertEqual(st.m2m_code('zh-Hant'), 'zh'); self.assertEqual(st.m2m_code('fil'), 'tl')


class ConvertFirstOpen(unittest.TestCase):
    def test_first_open_matches_video_category(self):
        source = (R / 'StudioPro.py').read_text(encoding='utf-8')
        build = source[source.index('self.combo_c_hedef_fmt = ctk.CTkOptionMenu'):source.index('self.combo_c_hedef_fmt.pack(')]
        self.assertIn('self.combo_c_hedef_fmt.set("MP4 (Evrensel)")', build)
        self.assertIn("*extra_formats('Video Dönüştür')", build)


class TurkicCatalogs(unittest.TestCase):
    def test_every_turkic_language_has_full_catalog(self):
        import re
        from turkic_locales import LANGUAGES, catalog, status
        ph = re.compile(r'\{\d+\}')
        en = json.loads((R / 'locales/en.json').read_text(encoding='utf-8'))
        for code in LANGUAGES:
            full = json.loads((R / 'locales/turkic' / f'{code}.json').read_text(encoding='utf-8'))
            self.assertEqual(set(en) - set(full), set(), code)
            for source, value in full.items():
                self.assertTrue(value.strip(), (code, source))
                self.assertEqual(sorted(ph.findall(value)), sorted(ph.findall(source)), (code, source))
            self.assertEqual(status(code), 'complete / native review needed')
            self.assertGreaterEqual(len(catalog(code)), len(en))


class SoundTags(unittest.TestCase):
    def test_tags_stay_out_of_sentences(self):
        import subtitle_translate as st
        original = st.translate
        st.translate = lambda texts, s, t, p=None: ['<' + x + '>' for x in texts]
        try:
            cues = [(0.0, 3.0, '[Music] We had this idea [music] for having'), (3.0, 6.0, 'an art installation. [Applause]'),
                    (6.0, 8.0, '♪♪'), (8.0, 10.0, 'So this is it.')]
            texts = [t for _, _, t in st.translate_cues(cues, 'en', 'de')]
        finally:
            st.translate = original
        self.assertEqual(texts, ['[<Music>]', '<We had this idea for having an art\ninstallation.>', '[<Applause>]', '♪♪', '<So this is it.>'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
