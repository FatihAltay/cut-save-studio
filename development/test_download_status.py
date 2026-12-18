"""Download tab status line: codec, percent and time left; 4K prefers AV1."""
import json, sys, unittest
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))


class StatusLine(unittest.TestCase):
    def setUp(self):
        import localization
        self.saved = localization.language; localization.language = 'tr'

    def tearDown(self):
        import localization
        localization.language = self.saved

    def test_download_and_conversion_text(self):
        from download_status import line
        self.assertEqual(line('url-download', .59, 'AV1', 12), 'AV1 indiriliyor… (%59) · ~12 sn kaldı')
        self.assertEqual(line('render', .41, None, 65), 'Dönüştürme yapılıyor… (%41) · ~1 dk 5 sn kaldı')
        self.assertEqual(line('url-download', None, None), 'İndiriliyor…')
        self.assertIsNone(line('render', None))          # plain copy: no conversion text
        self.assertIsNone(line('url-inspect', .5))

    def test_eta_from_average_speed(self):
        from download_status import StageClock
        now = [0.0]
        clock = StageClock(clock=lambda: now[0])
        self.assertIsNone(clock.update('d', 0.0))
        now[0] = 0.5; self.assertIsNone(clock.update('d', 0.10))   # too early
        now[0] = 2.0; self.assertAlmostEqual(clock.update('d', 0.20), 8.0)  # 10 %/s -> 8 s left
        now[0] = 3.0; eta = clock.update('d', 0.30)
        self.assertTrue(6.0 < eta < 8.0)
        self.assertIsNone(clock.update('render', 0.0))              # new stage restarts the estimate

    def test_codec_labels(self):
        from download_status import codec_label
        self.assertEqual(codec_label('av01.0.13M.08'), 'AV1')
        self.assertEqual(codec_label('vp09.00.51.08'), 'VP9')
        self.assertEqual(codec_label('avc1.64002A'), 'H.264')
        self.assertIsNone(codec_label(None))


class FourKPrefersAV1(unittest.TestCase):
    META = {'formats': [
        {'id': '315', 'width': 3840, 'height': 2160, 'fps': 24, 'vcodec': 'vp9', 'acodec': 'none', 'separate_audio': True, 'bytes': 1468852876},
        {'id': '401', 'width': 3840, 'height': 2160, 'fps': 24, 'vcodec': 'av01.0.13M.08', 'acodec': 'none', 'separate_audio': True, 'bytes': 701544095},
        {'id': '299', 'width': 1920, 'height': 1080, 'fps': 24, 'vcodec': 'avc1.64002A', 'acodec': 'none', 'separate_audio': True, 'bytes': 282209171},
        {'id': '399', 'width': 1920, 'height': 1080, 'fps': 24, 'vcodec': 'av01.0.09M.08', 'acodec': 'none', 'separate_audio': True, 'bytes': 135906768}]}

    def ids(self, playable, **values):
        from web.download_api import selection
        with patch('web.download_api.av1_playable', return_value=playable):
            return selection(self.META, **{'container': 'Auto', 'fps': None, **values})[1]

    def test_choices(self):
        self.assertEqual(self.ids(True, resolution=2160)[0], '401')
        self.assertEqual(self.ids(False, resolution=2160)[0], '315')                       # cannot play AV1: VP9 directly
        self.assertEqual(self.ids(False, resolution=2160, container='MKV', video_codec='H.264', audio_codec='AAC')[0], '401')
        self.assertEqual(self.ids(True, resolution=1080)[0], '299')                       # below 4K unchanged

    def test_vp9_outputs_download_vp9(self):
        from download_output_plan import source_preference
        vp9 = source_preference({'resolution': 2160, 'container': 'Auto', 'fps': None},
                                [{'format': 'WebM', 'video_codec': 'VP9', 'audio_codec': 'Auto'}])
        self.assertTrue(vp9['avoid_av1'])
        self.assertEqual(self.ids(True, **vp9)[0], '315')                                # no 28-minute AV1 -> VP9 encode
        mixed = source_preference({'resolution': 2160, 'container': 'Auto', 'fps': None},
                                  [{'format': 'WebM', 'video_codec': 'VP9'}, {'format': 'MP4', 'video_codec': 'H.264'}])
        self.assertNotIn('avoid_av1', mixed)
        self.assertEqual(self.ids(True, **mixed)[0], '401')


if __name__ == '__main__':
    unittest.main(verbosity=2)
