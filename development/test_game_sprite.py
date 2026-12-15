"""Headless checks for game_sprite (no window is opened)."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image, ImageDraw
import game_sprite as gs
from localization import LocalizedError


def photo(size=(400, 300), background=(40, 160, 220)):
    im = Image.new('RGB', size, background)
    d = ImageDraw.Draw(im)
    d.ellipse((150, 60, 250, 280), fill=(220, 60, 40))
    d.rectangle((180, 20, 220, 70), fill=(250, 220, 120))
    return im


def colors_of(im):
    import numpy as np
    a = np.array(im)
    return {tuple(c) for c in a[..., :3][a[..., 3] > 0].tolist()}


class GameSpriteTest(unittest.TestCase):
    def test_exact_size_for_every_preset(self):
        for label, w, h, _ in gs.PRESETS:
            out = gs.make_sprite(photo(), w, h)
            self.assertEqual(out.size, (w, h), label)
            self.assertEqual(out.mode, 'RGBA')

    def test_binary_alpha(self):
        im = photo().convert('RGBA')
        im.putalpha(Image.linear_gradient('L').resize(im.size))
        for kw in ({}, {'dither': True}, {'outline': True}, {'remove_background': True}, {'level': 7}):
            out = gs.make_sprite(im, 48, 64, **kw)
            self.assertTrue(set(out.getchannel('A').histogram()[1:255]) == {0}, kw)

    def test_fit_bottom_centre_transparent(self):
        wide = Image.new('RGB', (300, 100), (200, 30, 30))
        out = gs.make_sprite(wide, 48, 64)
        box = out.getchannel('A').getbbox()
        self.assertEqual(box[3], 64)                      # bottom aligned
        self.assertEqual(box[0], 0); self.assertEqual(box[2], 48)
        self.assertGreater(box[1], 0)                     # empty space above stays clear
        self.assertEqual(out.getpixel((0, 0)), (0, 0, 0, 0))
        tall = Image.new('RGB', (50, 300), (30, 200, 30))
        box = gs.make_sprite(tall, 64, 64).getchannel('A').getbbox()
        self.assertEqual(box[1], 0); self.assertEqual(box[3], 64)
        self.assertLessEqual(abs((box[0] + box[2]) - 64), 1)  # horizontally centred

    def test_colour_limit(self):
        noisy = Image.effect_noise((256, 256), 80)
        noisy = Image.merge('RGB', (noisy, noisy.rotate(90), noisy.transpose(Image.Transpose.FLIP_LEFT_RIGHT)))
        for n in (8, 16, 64):
            self.assertLessEqual(len(colors_of(gs.make_sprite(noisy, 128, 128, colors=n))), n)
        self.assertLessEqual(len(colors_of(gs.make_sprite(noisy, 128, 128, colors=8, outline=True))), 9)

    def test_remove_background_and_outline(self):
        out = gs.make_sprite(photo(), 64, 64, remove_background=True)
        self.assertEqual(out.getpixel((0, 0))[3], 0)
        self.assertNotIn((40, 160, 220), colors_of(out))
        box = out.getchannel('A').getbbox()
        self.assertEqual(box[3], 64)
        lined = gs.make_sprite(photo(), 64, 64, remove_background=True, outline=True)
        box = lined.getchannel('A').getbbox()
        self.assertEqual(box[3], 64)          # outline occupies the reserved bottom row
        self.assertGreater(box[1], -1)
        bottom = [lined.getpixel((x, 63)) for x in range(64) if lined.getpixel((x, 63))[3]]
        self.assertTrue(bottom)
        dark = min(sum(c[:3]) for c in bottom)
        self.assertLess(dark, 200)

    def test_enclosed_background_gap_is_cleared(self):
        im = Image.new('RGB', (300, 300), (240, 240, 240))
        d = ImageDraw.Draw(im)
        d.rectangle((60, 40, 240, 280), fill=(30, 60, 160))      # ring around a background hole
        d.rectangle((110, 100, 190, 220), fill=(240, 240, 240))
        d.rectangle((140, 60, 143, 90), fill=(240, 240, 240))    # thin same-colour detail stays
        out = gs.remove_background(im)
        self.assertEqual(out.getpixel((150, 160))[3], 0)
        self.assertEqual(out.getpixel((141, 75))[3], 255)
        self.assertEqual(out.getpixel((5, 5))[3], 0)
        self.assertEqual(out.getpixel((80, 150))[3], 255)

    def test_level_makes_bigger_art_pixels(self):
        out = gs.make_sprite(photo(), 128, 128, level=10)
        self.assertEqual(out.size, (128, 128))
        a = out.load()
        # 8x8 blocks: horizontally adjacent pixels inside a block are equal.
        box = out.getchannel('A').getbbox()
        same = sum(a[x, y] == a[x + 1, y] for y in range(box[1], box[3]) for x in range(box[0], box[2] - 1))
        total = (box[3] - box[1]) * (box[2] - box[0] - 1)
        self.assertGreater(same / total, 0.8)
        self.assertEqual([gs.block_for_level(v) for v in (0, 5, 10)], [1, 3, 8])

    def test_validation(self):
        for kw in ({'width': 3}, {'width': 2000}, {'colors': 7}, {'colors': 65}, {'level': 11}, {'dither': 1}):
            args = dict(width=32, height=32); args.update(kw)
            with self.assertRaises(LocalizedError):
                gs.make_sprite(photo(), **args)

    def test_png_and_preview(self):
        out = gs.make_sprite(photo(), 32, 32, remove_background=True)
        with tempfile.TemporaryDirectory() as tmp:
            path = gs.save_png(out, os.path.join(tmp, 'x.png'))
            with Image.open(path) as back:
                self.assertEqual(back.format, 'PNG')
                self.assertEqual(back.size, (32, 32))
                self.assertEqual(back.convert('RGBA').tobytes(), out.tobytes())
        view = gs.game_preview(out)
        self.assertEqual(view.size, (96, 96))
        # Nearest neighbour: every 3x3 group is one colour where the sprite is opaque.
        for y in range(32):
            for x in range(32):
                if out.getpixel((x, y))[3]:
                    group = {view.getpixel((x * 3 + i, y * 3 + j)) for i in range(3) for j in range(3)}
                    self.assertEqual(len(group), 1)

    def test_fully_transparent_and_exif(self):
        empty = Image.new('RGBA', (50, 50), (0, 0, 0, 0))
        self.assertEqual(gs.make_sprite(empty, 16, 16).getbbox(), None)
        rotated = Image.new('RGB', (100, 40), (10, 200, 10))
        exif = Image.Exif(); exif[0x0112] = 6
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'r.jpg'); rotated.save(path, exif=exif)
            with Image.open(path) as im:
                box = gs.make_sprite(im, 64, 64).getchannel('A').getbbox()
        self.assertGreater(box[3] - box[1], box[2] - box[0])  # portrait after EXIF


if __name__ == '__main__':
    unittest.main()
