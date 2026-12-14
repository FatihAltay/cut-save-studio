"""Unsupported links get a clear message and one site-list refresh before giving up."""
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import site_support
from web.download_errors import CATEGORIES, category


class Categories(unittest.TestCase):
    def test_yt_dlp_texts_map_to_panel_keys(self):
        cases = {
            'ERROR: Unsupported URL: https://example.com/': 'unsupported',
            'ERROR: [generic] Unsupported URL: https://example.com/film': 'unsupported',
            'ERROR: [xyz] abc: This video is DRM protected': 'drm',
            'ERROR: Unable to download webpage: <urlopen error [Errno 11001] getaddrinfo failed>': 'network',
            'ERROR: Read timed out.': 'network',
            'no_downloadable_formats': 'no_media',
            'ERROR: HTTP Error 403: Forbidden': 'blocked',
            'something else entirely': 'error',
        }
        for raw, key in cases.items():
            with self.subTest(raw=raw):
                code = category(raw, 'https://example.com/')
                self.assertIn(code, CATEGORIES)
                self.assertEqual(site_support.message_key(code), key)

    def test_special_states(self):
        self.assertEqual(site_support.message_key('unsupported_url', 'cancelled'), 'cancelled')
        self.assertEqual(site_support.message_key('insufficient_disk_space'), 'disk')
        self.assertEqual(site_support.message_key('youtube_js_runtime_unavailable'), 'runtime')
        self.assertEqual(site_support.message_key(None), 'error')


class Refresh(unittest.TestCase):
    def setUp(self):
        site_support._last['at'] = float('-inf')

    def test_refresh_once_per_gap(self):
        calls = []
        clock = [1000.0]
        updater = lambda: calls.append(1) or ('updated', '2099.01.01')
        self.assertEqual(site_support.refresh(updater, now=lambda: clock[0]), 'updated')
        clock[0] += 60
        self.assertEqual(site_support.refresh(updater, now=lambda: clock[0]), 'skipped')
        clock[0] += site_support.MIN_GAP
        self.assertEqual(site_support.refresh(updater, now=lambda: clock[0]), 'updated')
        self.assertEqual(len(calls), 2)

    def test_failure_is_reported_not_raised(self):
        def boom():
            raise OSError('offline')
        self.assertEqual(site_support.refresh(boom), 'failed')

    def test_background_object(self):
        gate = threading.Event()
        def updater():
            gate.wait(5)
            return 'current', '2026.08.19'
        job = site_support.Refresh('https://example.com/', updater)
        self.assertFalse(job.done.is_set())
        gate.set()
        self.assertTrue(job.done.wait(5))
        self.assertEqual((job.value, job.result), ('https://example.com/', 'current'))

    def test_bundled_choice_is_respected(self):
        import ytdlp_component
        original_state, original_update = ytdlp_component.read_state, ytdlp_component.update_if_due
        try:
            ytdlp_component.read_state = lambda: {'enabled': False}
            ytdlp_component.update_if_due = lambda force=False: self.fail('must not update')
            self.assertEqual(site_support.refresh(), 'skipped')
        finally:
            ytdlp_component.read_state, ytdlp_component.update_if_due = original_state, original_update


class Copy(unittest.TestCase):
    def test_every_catalog_language_has_every_message(self):
        import desktop_download_copy as copy
        import desktop_url_panel as panel
        copy.initialize(panel.TEXT)
        self.assertGreaterEqual(len(copy.CATALOGS), 31)
        for code, catalog in copy.CATALOGS.items():
            for key in site_support.KEYS:
                with self.subTest(code=code, key=key):
                    value = catalog.get(key)
                    self.assertTrue(value and '[EN' not in value)
                    if key == 'unsupported':
                        self.assertIn('1600', value.replace(',', '').replace('.', ''))
        for key in site_support.KEYS:
            self.assertEqual(len(panel.TEXT[key]), 3)

    def test_count_claim_matches_bundled_yt_dlp(self):
        from yt_dlp.extractor import gen_extractor_classes
        working = [e for e in gen_extractor_classes() if e.working() and not e.IE_NAME.startswith('generic')]
        self.assertGreaterEqual(len(working), 1600)


if __name__ == '__main__':
    unittest.main()
