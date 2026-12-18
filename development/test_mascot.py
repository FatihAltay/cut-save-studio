"""Mascot parts that need no window: art, settings, activity merging, bubble, icon.

The window behaviour itself is checked in the real app by
development/check_mascot_hidden.py (hidden desktop).
"""
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R))

import mascot_sprites  # noqa: E402
import mascot_activity  # noqa: E402
import desktop_mascot  # noqa: E402


class Art(unittest.TestCase):
    def test_six_cats_with_their_animations(self):
        self.assertEqual(mascot_sprites.available(), list(mascot_sprites.COLORS))
        for cat in mascot_sprites.available():
            anims, (w, h) = mascot_sprites.frames(cat, 6)
            for needed in ('sleeping1', 'laying', 'stretching', 'idle', 'licking-1', 'meow', 'walk', 'run', 'sitting'):
                self.assertIn(needed, anims, (cat, needed))
            for frames in anims.values():
                for right, left in frames:
                    self.assertEqual(right.size, (w, h))         # one box: no jumping between animations
                    self.assertEqual(left.tobytes(), right.transpose(0).tobytes())

    def test_pixels_are_never_recoloured(self):
        # Every colour in a scaled frame exists in the original strip (nearest-neighbour only).
        from PIL import Image
        original = Image.open(mascot_sprites.folder() / 'cat-1' / 'idle.png').convert('RGBA')
        colours = {c for _, c in original.getcolors(1 << 16)}
        anims, _ = mascot_sprites.frames('cat-1', 6)
        for right, _ in anims['idle']:
            self.assertTrue({c for _, c in right.getcolors(1 << 16)} <= colours)

    def test_four_real_meows_ship_with_their_licence(self):
        import wave
        sounds = __import__('desktop_mascot').meow_sounds()
        self.assertEqual(len(sounds), 4)
        for path in sounds:
            with wave.open(str(path)) as w:
                self.assertTrue(0.5 < w.getnframes() / w.getframerate() < 4)
        self.assertIn('Kerzoven', (mascot_sprites.folder() / 'README.md').read_text(encoding='utf-8'))

    def test_purr_and_snore_with_their_credits(self):
        import wave
        import desktop_mascot as dm
        for sleepy in (True, False):
            self.assertTrue(dm.purr_sound(sleepy).is_file())
        snores = dm.snore_sounds()
        self.assertEqual(len(snores), 3)
        for path in snores:
            with wave.open(str(path)) as w:
                self.assertEqual((w.getnchannels(), w.getframerate()), (1, 44100))
                self.assertAlmostEqual(w.getnframes() / w.getframerate(), 6.0, delta=0.1)
        readme = (mascot_sprites.folder() / 'README.md').read_text(encoding='utf-8')
        credit = 'Cat Pur Purring Snoring Sleeping Beautiful Real Sounds Of My Kitty by DudeAwesome -- https://freesound.org/s/790281/ -- License: Attribution 4.0'
        self.assertIn(credit, readme)                       # CC BY 4.0: credit and changes are stated
        self.assertIn('Changes:', readme)
        self.assertIn('https://freesound.org/s/790281/', (R / 'README.md').read_text(encoding='utf-8'))
        self.assertIn('https://freesound.org/s/790281/', (R / 'settings_components.py').read_text(encoding='utf-8'))

    def test_sounds_are_quiet(self):
        # Owner: the sounds were far too loud. Every file peaks below -14 dBFS (0.2 of full scale).
        import array, wave
        files = list((mascot_sprites.folder() / 'sounds').rglob('*.wav'))
        self.assertEqual(len(files), 9)
        for path in files:
            with wave.open(str(path)) as w:
                samples = array.array('h', w.readframes(w.getnframes()))
            self.assertLessEqual(max(abs(v) for v in samples), int(32767 * 0.2) + 50, path.name)

    def test_licence_and_credit_ship_with_the_art(self):
        text = (mascot_sprites.folder() / 'LICENSE.txt').read_text(encoding='utf-8')
        self.assertIn('Creative Commons Zero', text)
        self.assertIn('LuizMelo', (mascot_sprites.folder() / 'README.md').read_text(encoding='utf-8'))


class Settings(unittest.TestCase):
    def test_defaults_save_and_bad_values(self):
        folder = Path(tempfile.mkdtemp())
        original = desktop_mascot._settings_file
        desktop_mascot._settings_file = lambda: folder / 'mascot.json'
        try:
            self.assertEqual(desktop_mascot.settings()['cat'], 'cat-1')
            self.assertTrue(desktop_mascot.settings()['enabled'])
            desktop_mascot.save_settings(cat='cat-6', roam=False, home=[10, 20])
            data = desktop_mascot.settings()
            self.assertEqual((data['cat'], data['roam'], data['home']), ('cat-6', False, [10, 20]))
            (folder / 'mascot.json').write_text('{"cat": "unicorn", "extra": 1}', encoding='utf-8')
            self.assertEqual(desktop_mascot.settings()['cat'], 'cat-1')
            self.assertNotIn('extra', desktop_mascot.settings())
            (folder / 'mascot.json').write_text('not json', encoding='utf-8')
            self.assertEqual(desktop_mascot.settings()['cat'], 'cat-1')
        finally:
            desktop_mascot._settings_file = original


class Widget:
    def __init__(self, **values): self.values = values
    def cget(self, key): return self.values[key]
    def get(self): return self.values.get('value', 0)
    def winfo_exists(self): return True


def fake_app(**parts):
    app = SimpleNamespace(winfo_children=lambda: [])
    app.__dict__.update(parts)
    return app


class Activity(unittest.TestCase):
    def session(self, stage, progress, **extra):
        done = threading.Event()
        return SimpleNamespace(done=done, progress=dict(stage=stage, progress=progress, **extra), state='running', metadata={'title': 'Video'})

    def panel(self, operation, session, revealed=True):
        return SimpleNamespace(operation=operation, session=session, revealed=revealed, site_update=None,
                               asset_job=None, photo_box=None, extras=None)

    def test_idle(self):
        self.assertEqual(mascot_activity.activity(fake_app())['kind'], 'idle')

    def test_download_stages(self):
        app = fake_app(public_url_panel=self.panel('export', self.session('url-download', 0.4, codec='AV1')))
        a = mascot_activity.activity(app)
        self.assertEqual((a['kind'], a['progress'], a['source']), ('downloading', 0.4, 'download'))
        self.assertEqual(a['jobs'][0]['name'], 'Video')
        app.public_url_panel.session.progress = {'stage': 'render', 'progress': 0.5, 'output_index': 1, 'output_count': 2, 'output_name': 'kesit'}
        a = mascot_activity.activity(app)
        self.assertEqual((a['kind'], a['progress']), ('converting', 0.75))

    def test_hidden_background_resolve_is_not_shown(self):
        app = fake_app(public_url_panel=self.panel('inspect', self.session('inspect', None), revealed=False))
        self.assertEqual(mascot_activity.activity(app)['kind'], 'idle')
        app.public_url_panel.revealed = True
        self.assertEqual(mascot_activity.activity(app)['kind'], 'resolving')

    def test_convert_tab_and_outcome(self):
        label = SimpleNamespace(_source_text={'text': 'Hata Oluştu!'})
        app = fake_app(btn_donustur_baslat=Widget(state='disabled'), c_prog_bar=Widget(value=0.3), lbl_c_durum=label)
        a = mascot_activity.activity(app)
        self.assertEqual((a['kind'], a['progress'], a['source']), ('converting', 0.3, 'convert'))
        self.assertEqual(mascot_activity.outcome(app, 'convert'), 'error')
        label._source_text['text'] = 'Tamamlandı!'
        self.assertEqual(mascot_activity.outcome(app, 'convert'), 'done')

    def test_a_broken_source_is_skipped(self):
        class Broken:
            def __getattr__(self, name): raise RuntimeError('boom')
        app = fake_app(public_url_panel=Broken(), pixel_studio=SimpleNamespace(running=True, progress=Widget(value=0.9), items=[]))
        a = mascot_activity.activity(app)
        self.assertEqual((a['kind'], a['source'], a['progress']), ('converting', 'pixel', 0.9))


class Drawing(unittest.TestCase):
    def test_bubble_and_percent(self):
        import localization
        old = localization.language
        try:
            localization.language = 'tr'; self.assertEqual(desktop_mascot.percent_text(0.45), '%45')
            localization.language = 'en'; self.assertEqual(desktop_mascot.percent_text(0.45), '45%')
        finally:
            localization.language = old
        small = desktop_mascot.bubble('İndiriliyor…', 0.5, 6, 400)
        plain = desktop_mascot.bubble('Bitti!', None, 6, 400)
        self.assertGreater(small.height, plain.height)       # progress bar row
        long = desktop_mascot.bubble('Ç' * 200, None, 6, 300)
        self.assertLessEqual(long.width, 300 + 12)            # long text is shortened, not wider
        # Opaque edges only (the overlay uses a colour key, no half-transparent fringe).
        alphas = {a for a in long.getchannel('A').getdata()}
        self.assertTrue(alphas <= {0, 255})

    def test_hearts_dissolve_inside_their_box(self):
        # The overlay has no half-transparency: hearts dissolve and never touch the box edge.
        shown = []
        for k in range(48):
            img = desktop_mascot.hearts(k / 48, 6)
            a = img.getchannel('A'); w, h = img.size
            edge = [a.getpixel((x, 0)) for x in range(w)] + [a.getpixel((x, h - 1)) for x in range(w)]
            edge += [a.getpixel((0, y)) for y in range(h)] + [a.getpixel((w - 1, y)) for y in range(h)]
            self.assertFalse(any(edge), k)
            shown.append(sum(1 for v in a.getdata() if v))
        self.assertLess(min(shown), max(shown) * 0.8)        # some hearts are part-dissolved

    def test_app_icon_is_the_cat(self):
        from PIL import Image
        icon = Image.open(R / 'app_icon.ico')
        self.assertIn((16, 16), icon.info['sizes'])
        cat = Image.open(mascot_sprites.folder() / 'cat-1' / 'sitting.png').convert('RGBA')
        cat_colours = {c[:3] for _, c in cat.getcolors(1 << 16) if c[3]}
        big = Image.open(R / 'assets' / 'shared' / 'favicon-512.png').convert('RGBA')
        found = {c[:3] for _, c in big.getcolors(1 << 20)}
        self.assertTrue(len(cat_colours & found) >= len(cat_colours) - 1)


if __name__ == '__main__':
    unittest.main()
