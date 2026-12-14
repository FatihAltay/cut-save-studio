"""Japanese (ja) is a Modern-only full catalog; Classic's language list is untouched."""
import json, re, sys, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R))


class Japanese(unittest.TestCase):
    def test_catalog_complete_and_placeholders_kept(self):
        en = json.loads((R / 'locales/en.json').read_text(encoding='utf-8'))
        ja = json.loads((R / 'locales/ja.json').read_text(encoding='utf-8'))
        self.assertEqual(set(en) - set(ja), set())
        ph = re.compile(r'\{\d*\}')
        for key, value in ja.items():
            self.assertTrue(value.strip(), key)
            source = en.get(key, key)
            self.assertEqual(sorted(ph.findall(value)), sorted(ph.findall(source)), key)

    def test_modern_only_registration(self):
        import localization as loc
        self.assertNotIn('ja', loc.LANGUAGES)          # Classic sees the original list
        loc.enable_modern_languages()
        self.assertEqual(loc.LANGUAGES['ja'], 'JA')
        self.assertEqual(loc.fallbacks['ja'], 'en')
        loc.set_language('ja')
        try:
            self.assertEqual(loc.tr('Ayarlar'), '設定')
            self.assertEqual(loc.tr('Kabartma'), loc.catalogs['ja']['Kabartma'])
        finally:
            loc.set_language('tr')

    def test_copy_tables_have_japanese(self):
        import desktop_design_copy, desktop_download_copy, download_scope_copy, download_thumbnail_copy
        self.assertEqual(len(desktop_design_copy.ROWS['ja'].split('|')), len(desktop_design_copy.KEYS))
        self.assertEqual(len(desktop_download_copy.ROWS['ja'].split('|')), len(desktop_download_copy.KEYS))
        self.assertEqual(len(desktop_download_copy.STATUS_ROWS['ja'].split('|')), len(desktop_download_copy.STATUS_KEYS))
        self.assertEqual(len(download_scope_copy.copy('ja')), 4)
        self.assertTrue(download_thumbnail_copy.hint('ja') and download_thumbnail_copy.label('ja'))
        from language_picker import NAMES
        self.assertTrue(NAMES['ja'].startswith('日本語'))

    def test_language_name_in_every_catalog(self):
        for p in [*(R / 'locales').glob('*.json'), *(R / 'locales/turkic').glob('*.json')]:
            if p.stem == 'manifest': continue
            self.assertTrue(json.loads(p.read_text(encoding='utf-8')).get('language.ja'), p.stem)


if __name__ == '__main__':
    unittest.main()
