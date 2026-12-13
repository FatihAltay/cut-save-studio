"""FPS menu labels are rounded for people but map back to the exact source rate."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from desktop_url_panel import fps_label
from web.download_quality import choose


class FpsLabel(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(fps_label(30000 / 1001), '29.97')
        self.assertEqual(fps_label(30.0), '30')
        self.assertEqual(fps_label(23.976023976), '23.976')
        self.assertEqual(fps_label(25), '25')

    def test_exact_rate_still_selects_format(self):
        rate = 30000 / 1001
        metadata = {'formats': [
            {'id': 'a', 'width': 1920, 'height': 1080, 'fps': rate, 'ext': 'mp4', 'vcodec': 'avc1', 'acodec': 'mp4a', 'bytes': 10},
            {'id': 'b', 'width': 1920, 'height': 1080, 'fps': 60.0, 'ext': 'mp4', 'vcodec': 'avc1', 'acodec': 'mp4a', 'bytes': 20},
        ]}
        mapping = {fps_label(x): x for x in (rate, 60.0)}
        self.assertEqual(choose(metadata, 1080, mapping['29.97'])['id'], 'a')


if __name__ == '__main__':
    unittest.main(verbosity=2)
