"""Supported sites catalog: order, logos, filtering, contrast fallback."""
import json, sys, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))


class Catalog(unittest.TestCase):
    def setUp(self):
        from supported_sites import catalog, POPULAR
        self.data = catalog(); self.popular = POPULAR

    def test_popular_order_and_logos(self):
        names = [s['name'] for s in self.data['popular']]
        self.assertEqual(names, [n for n, _s, _k in self.popular])
        self.assertEqual(names[:4], ['YouTube', 'TikTok', 'Instagram', 'Facebook'])
        from supported_sites import logo_path
        for site in self.data['popular']:
            if site['slug']:
                self.assertTrue(logo_path(site['slug']).is_file(), site['slug'])
                self.assertRegex(site['hex'], r'^[0-9A-F]{6}$')

    def test_popular_sites_have_working_extractors(self):
        from yt_dlp.extractor import gen_extractor_classes
        working = {c.IE_NAME.split(':')[0].lower() for c in gen_extractor_classes() if c.working()}
        for name, _slug, key in self.popular:
            self.assertTrue(any(w == key or w.startswith(key) for w in working), name)

    def test_others_clean_sorted_unique(self):
        others = self.data['others']
        self.assertGreater(len(others), 500)
        self.assertEqual(others, sorted(others, key=str.casefold))
        self.assertEqual(len({o.lower() for o in others}), len(others))
        lowered = {o.lower() for o in others}
        for bad in ('generic', 'piracy', 'drm', 'testurl', 'pornhub', 'xvideos', 'youtube', 'tiktok'):
            self.assertNotIn(bad, lowered)
        self.assertFalse([o for o in others if 'porn' in o.lower() or 'xxx' in o.lower()])

    def test_initials(self):
        from supported_sites import initials
        self.assertEqual(initials('BBC'), 'BBC')
        self.assertEqual(initials('Internet Archive'), 'IA')
        self.assertEqual(initials('puhutv'), 'PU')

    def test_contrast_fallback(self):
        from modern_supported_sites import logo_color
        dark_tile, light_tile = '#202020', '#FFFFFF'
        self.assertEqual(logo_color('000000', dark_tile, '#EEEEEE'), '#EEEEEE')   # X, TikTok on dark
        self.assertEqual(logo_color('FFFC00', light_tile, '#202020'), '#202020')  # Snapchat on white
        self.assertEqual(logo_color('FF0000', dark_tile, '#EEEEEE'), '#FF0000')   # YouTube keeps its red
        self.assertEqual(logo_color(None, dark_tile, '#EEEEEE'), '#EEEEEE')


if __name__ == '__main__':
    unittest.main(verbosity=2)
