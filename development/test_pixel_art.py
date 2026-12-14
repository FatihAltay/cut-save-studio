"""Offline checks for pixel_art.py and its image_convert integration (synthetic images)."""
import json, sys, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from PIL import Image, ImageDraw
import localization
import pixel_art
from image_convert import convert_image


def photo(w=203, h=117, mode='RGB'):
    """Gradient with shapes: many colors, size deliberately not a multiple of blocks."""
    im = Image.new('RGB', (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = (x * 255 // w, y * 255 // h, (x * y) % 256)
    ImageDraw.Draw(im).ellipse((w // 4, h // 4, w * 3 // 4, h * 3 // 4), fill=(240, 40, 90))
    return im.convert(mode) if mode != 'RGB' else im


def colors(im):
    return {c for _, c in im.getcolors(1 << 24)}


def blocks_uniform(im, block):
    w, h = im.size
    for by in range(0, h, block):
        for bx in range(0, w, block):
            # getcolors(1) is None as soon as a block holds a second color.
            if im.crop((bx, by, min(bx + block, w), min(by + block, h))).getcolors(1) is None:
                return False
    return True


class Pixelate(unittest.TestCase):
    def test_size_native_and_upscaled(self):
        im = photo()
        self.assertEqual(pixel_art.pixelate(im, block=8).size, im.size)
        self.assertEqual(pixel_art.pixelate(im, block=8, native=True).size, (26, 15))  # ceil(203/8), ceil(117/8)
        self.assertEqual(pixel_art.pixelate(photo(64, 32), block=16, native=True).size, (4, 2))

    def test_color_count_limit(self):
        for n in pixel_art.COLOR_CHOICES:
            for dither in (False, True):
                out = pixel_art.pixelate(photo(), block=4, colors=n, dither=dither)
                self.assertLessEqual(len(colors(out)), n, (n, dither))

    def test_blocks_single_color_including_cut_edges(self):
        for block in (2, 5, 8, 64):
            self.assertTrue(blocks_uniform(pixel_art.pixelate(photo(), block=block, colors=16), block), block)

    def test_auto_palette_keeps_small_saturated_color(self):
        # Regression for the octree switch: median cut averaged a small red area into grey.
        im = Image.new('RGB', (256, 256))
        px = im.load()
        for y in range(256):
            for x in range(256):
                px[x, y] = (x, x, x)                                   # 256 grey levels
        ImageDraw.Draw(im).rectangle((120, 120, 135, 135), fill=(220, 30, 30))   # 0.4% of the image
        out = pixel_art.pixelate(im, block=4, colors=8)
        reds = [c for c in colors(out) if c[0] - max(c[1], c[2]) > 100]
        self.assertTrue(reds, colors(out))
        self.assertEqual(out.getpixel((128, 128)), reds[0])

    def test_named_palettes_only_use_palette_colors(self):
        for key, hexes in pixel_art.PALETTES.items():
            if hexes is None:
                continue
            allowed = {pixel_art._rgb(c) for c in hexes}
            for dither in (False, True):
                out = pixel_art.pixelate(photo(), block=4, colors=4, dither=dither, palette=key)
                self.assertTrue(colors(out) <= allowed, (key, dither, colors(out) - allowed))
        self.assertEqual(set(pixel_art.PALETTES), set(pixel_art.PALETTE_LABELS))

    def test_alpha_kept_and_thresholded(self):
        im = photo(96, 64).convert('RGBA')
        draw = ImageDraw.Draw(im)
        draw.rectangle((0, 0, 47, 63), fill=(255, 255, 255, 0))      # left half transparent (white RGB)
        draw.rectangle((48, 0, 95, 31), fill=(0, 200, 0, 255))
        out = pixel_art.pixelate(im, block=8, colors=4)
        self.assertEqual(out.mode, 'RGBA')
        self.assertEqual(set(out.getchannel('A').getdata()), {0, 255})
        self.assertEqual(out.getpixel((10, 10))[3], 0)
        self.assertEqual(out.getpixel((60, 10)), (0, 200, 0, 255))
        # Transparent white must not bleed into opaque colors or the palette.
        opaque = {p[:3] for p in out.getdata() if p[3]}
        self.assertNotIn((255, 255, 255), opaque)
        self.assertEqual(pixel_art.pixelate(Image.new('RGBA', (20, 20)), block=4).getchannel('A').getextrema(), (0, 0))

    def test_modes_and_orientation(self):
        for mode in ('L', '1', 'P', 'CMYK', 'LA', 'I', 'F'):
            out = pixel_art.pixelate(photo(mode=mode), block=4)
            self.assertIn(out.mode, ('RGB', 'RGBA'), mode)
        p = photo().convert('P'); p.info['transparency'] = 0
        self.assertEqual(pixel_art.pixelate(p, block=4).mode, 'RGBA')
        rotated = photo(40, 20); exif = rotated.getexif(); exif[0x0112] = 6   # rotate 90° on display
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, 'r.jpg'); rotated.save(path, exif=exif.tobytes())
            with Image.open(path) as src:
                self.assertEqual(pixel_art.pixelate(src, block=4).size, (20, 40))

    def test_invalid_values(self):
        bad = [dict(block=1), dict(block=65), dict(block=8.0), dict(block=True), dict(colors=12),
               dict(palette='nes'), dict(dither='yes'), dict(native=1)]
        for kwargs in bad:
            with self.assertRaises(ValueError, msg=kwargs) as ctx:
                pixel_art.pixelate(photo(20, 20), **kwargs)
            self.assertIsInstance(ctx.exception, localization.LocalizedError)
        pixel_art.pixelate(photo(20, 20), colors=12, palette='gray4')   # colors ignored with a named palette
        old = pixel_art.MAX_PIXELS
        try:
            pixel_art.MAX_PIXELS = 100
            with self.assertRaises(ValueError):
                pixel_art.pixelate(photo(20, 20))
        finally:
            pixel_art.MAX_PIXELS = old

    def test_messages_translated(self):
        catalogs = {p.stem: json.loads(p.read_text(encoding='utf-8')) for p in
                    [*(R / 'locales').glob('*.json'), *(R / 'locales' / 'turkic').glob('*.json')]
                    if p.stem not in ('manifest', 'tr')}
        self.assertEqual(len(catalogs), 31)  # 10 main + ja + 20 Turkic
        sources = ['Piksel boyutu {0}–{1} arasında olmalı.', 'Renk sayısı şunlardan biri olmalı: {0}.',
                   'Bilinmeyen palet: {0}.', 'Pixel art ayarları geçersiz.',
                   'Görsel pixel art için çok büyük ({0} MP); en fazla {1} MP.',
                   'Animasyonlu görselin yalnız ilk karesi işlendi.',
                   'Pixel art için PNG önerilir; JPEG pikselleri bulanıklaştırır.',
                   *pixel_art.PALETTE_LABELS.values(),
                   'Efekt', 'Yok', 'Pixel art', 'Piksel boyutu', 'Renk sayısı', 'Palet', 'Titreme (dither)',
                   'Küçük çıktı (blok başına 1 piksel)', 'Önizleme', 'Önizleme için bir görsel seçin.',
                   'Önizleme hazırlanıyor…']
        for code, catalog in catalogs.items():
            missing = [s for s in sources if not catalog.get(s)]
            self.assertFalse(missing, (code, missing))
        localization.language = 'en'
        try:
            with self.assertRaises(ValueError) as ctx:
                pixel_art.pixelate(photo(20, 20), block=99)
            self.assertEqual(str(ctx.exception), 'Pixel size must be between 2 and 64.')
        finally:
            localization.language = 'tr'


class ConvertIntegration(unittest.TestCase):
    def convert(self, fmt, ext, source=None, **extra):
        d = tempfile.mkdtemp(); src = Path(d, 'in.png'); dst = Path(d, 'out.' + ext)
        (source or photo()).save(src)
        options = dict(pixel_art=dict(block=8, colors=8, dither=False, palette='auto', native=False), **extra)
        warnings = convert_image(str(src), str(dst), fmt, options=options)
        return Image.open(dst), warnings

    def test_png_exact(self):
        out, warnings = self.convert('PNG', 'png')
        self.assertEqual(out.size, (203, 117))
        self.assertLessEqual(len(colors(out.convert('RGB'))), 8)
        self.assertTrue(blocks_uniform(out.convert('RGB'), 8))
        self.assertFalse([w for w in warnings if 'Pixel' in str(w)])

    def test_after_resize(self):
        out, _ = self.convert('PNG', 'png', size=[100, 50])
        self.assertEqual(out.size, (100, 50))
        self.assertTrue(blocks_uniform(out.convert('RGB'), 8))

    def test_jpeg_warning_and_alpha_flatten(self):
        out, warnings = self.convert('JPG / JPEG', 'jpg', source=photo().convert('RGBA'), alpha='Beyaz')
        self.assertEqual(out.format, 'JPEG')
        self.assertIn('Pixel art için PNG önerilir; JPEG pikselleri bulanıklaştırır.', warnings)

    def test_png_keeps_alpha(self):
        im = photo(64, 64).convert('RGBA'); ImageDraw.Draw(im).rectangle((0, 0, 31, 63), fill=(0, 0, 0, 0))
        out, _ = self.convert('PNG', 'png', source=im)
        self.assertEqual(out.mode, 'RGBA')
        self.assertEqual(out.getpixel((5, 5))[3], 0)

    def test_animated_first_frame_warning(self):
        d = tempfile.mkdtemp(); src = Path(d, 'a.gif'); dst = Path(d, 'o.png')
        frames = [Image.new('RGB', (32, 32), c) for c in ('red', 'blue')]
        frames[0].save(src, save_all=True, append_images=frames[1:])
        warnings = convert_image(str(src), str(dst), 'PNG', options=dict(pixel_art=dict(block=4)))
        self.assertIn('Animasyonlu görselin yalnız ilk karesi işlendi.', warnings)
        self.assertEqual(Image.open(dst).convert('RGB').getpixel((0, 0)), (255, 0, 0))

    def test_invalid_option_shapes(self):
        for bad in ('8', dict(block=8, size=3), dict(block=0)):
            with self.assertRaises(ValueError):
                convert_image(str(self._src()), str(Path(tempfile.mkdtemp(), 'x.png')), 'PNG',
                              options=dict(pixel_art=bad))

    def _src(self):
        p = Path(tempfile.mkdtemp(), 's.png'); photo(16, 16).save(p); return p

    def test_without_option_unchanged(self):
        d = tempfile.mkdtemp(); src = Path(d, 'in.png'); dst = Path(d, 'out.png'); photo().save(src)
        self.assertEqual(convert_image(str(src), str(dst), 'PNG'), [])
        self.assertGreater(len(colors(Image.open(dst).convert('RGB'))), 1000)


class PreviewMatchesOutput(unittest.TestCase):
    """The Modern preview renders native=True and scales it with NEAREST; that must be the saved output."""

    def test_native_upscaled_equals_full_output(self):
        for size in ((203, 117), (117, 203), (640, 360), (31, 29)):
            im = photo(*size)
            for level in range(0, 11):
                for palette, dither in (('auto', False), ('auto', True), ('warm16', True)):
                    options = dict(level=level, colors=16, palette=palette, dither=dither)
                    full = pixel_art.pixelate(im, **options)
                    small = pixel_art.pixelate(im, native=True, **options)
                    block = pixel_art.block_for_level(*size, level)
                    grown = small.resize((small.width * block, small.height * block), Image.Resampling.NEAREST)
                    self.assertEqual(full.size, size)
                    self.assertEqual(grown.crop((0, 0, *size)).tobytes(), full.tobytes(), (size, options))

    def test_same_blocks_per_long_edge_at_any_size(self):
        # A level means the same block count on the long edge, so a downscaled
        # source (gallery thumbnails) looks like the full photo within rounding.
        import math
        for full_size, small_size in (((1920, 1080), (480, 270)), ((6000, 4000), (600, 400)), ((1200, 1600), (300, 400))):
            for level in range(1, 11):
                a = math.ceil(max(full_size) / pixel_art.block_for_level(*full_size, level))
                b = math.ceil(max(small_size) / pixel_art.block_for_level(*small_size, level))
                self.assertLessEqual(abs(a - b) / a, 0.3, (full_size, level, a, b))


class Performance(unittest.TestCase):
    def test_full_hd_budget(self):
        import time
        im = photo(1920, 1080)
        start = time.perf_counter()
        pixel_art.pixelate(im, block=8, colors=32, dither=True)
        elapsed = time.perf_counter() - start
        print(f'PIXEL_ART_1080P_SECONDS {elapsed:.3f}')
        self.assertLess(elapsed, 2.0)


if __name__ == '__main__':
    result = unittest.main(exit=False, verbosity=2).result
    print('PIXEL_ART_PASS' if result.wasSuccessful() else 'PIXEL_ART_FAIL')
    sys.exit(0 if result.wasSuccessful() else 1)
