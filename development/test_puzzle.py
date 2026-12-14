"""Offline checks for puzzle.py (cut lines on photos) and puzzle_stl.py (3D-printable pieces)."""
import collections, json, math, struct, sys, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from PIL import Image, ImageChops, ImageDraw
import localization
import puzzle, puzzle_stl
from image_convert import convert_image


def photo(w=600, h=400, mode='RGB'):
    im = Image.linear_gradient('L').resize((w, h)).convert('RGB')
    ImageDraw.Draw(im).ellipse((w // 4, h // 4, w * 3 // 4, h * 3 // 4), fill=(40, 120, 200))
    return im.convert(mode)


def read_stl(path):
    data = Path(path).read_bytes(); count = struct.unpack('<I', data[80:84])[0]
    assert len(data) == 84 + 50 * count, 'size mismatch'
    return [struct.unpack('<12f', data[84 + 50 * i:84 + 50 * i + 48]) for i in range(count)]


class Lines(unittest.TestCase):
    def test_grid_close_to_request_and_square(self):
        for w, h in ((600, 400), (400, 600), (1920, 1080), (1000, 1000)):
            for n in puzzle.PIECE_CHOICES:
                cols, rows = puzzle.grid(w, h, n)
                self.assertLessEqual(abs(cols * rows - n) / n, 0.2, (w, h, n, cols, rows))
                self.assertLess(abs(math.log((w / cols) / (h / rows))), 0.45, (w, h, n, cols, rows))

    def test_same_size_mode_and_lines_drawn(self):
        im = photo()
        for style in puzzle.STYLES:
            out = puzzle.apply(im, pieces=24, style=style)
            self.assertEqual((out.size, out.mode), (im.size, 'RGB'))
            # The relief bevel is meant to be subtle (no black or white line): lower threshold.
            limit = 20 if style == 'relief' else 40
            changed = ImageChops.difference(im, out).convert('L').point(lambda v: 255 if v > limit else 0)
            share = sum(changed.histogram()[255:]) / (im.width * im.height)
            self.assertTrue(0.01 < share < 0.25, (style, share))

    def test_lines_follow_the_cut_paths(self):
        im = Image.new('RGB', (600, 400), (90, 90, 90))
        out = puzzle.apply(im, pieces=24, style='light')
        for line in puzzle.paths(600, 400, 24):
            for x, y in line[::9]:
                # The anti-aliased line may sit half a pixel off the exact path point.
                near = max(out.getpixel((min(599, max(0, round(x) + dx)), min(399, max(0, round(y) + dy))))[0]
                           for dx in (-1, 0, 1) for dy in (-1, 0, 1))
                self.assertGreater(near, 200, (x, y))

    def test_deterministic_and_scale_independent(self):
        im = photo()
        self.assertEqual(puzzle.apply(im, seed=7).tobytes(), puzzle.apply(im, seed=7).tobytes())
        self.assertNotEqual(puzzle.apply(im, seed=7).tobytes(), puzzle.apply(im, seed=8).tobytes())
        small, big = puzzle.paths(300, 200, 48, 3), puzzle.paths(1200, 800, 48, 3)
        for a, b in zip(small, big):
            for (x0, y0), (x1, y1) in zip(a, b):
                self.assertAlmostEqual(x0 * 4, x1, places=6); self.assertAlmostEqual(y0 * 4, y1, places=6)

    def test_alpha_kept_and_lines_opaque(self):
        im = photo(mode='RGBA'); im.putalpha(0)
        out = puzzle.apply(im, pieces=12)
        self.assertEqual(out.mode, 'RGBA')
        x, y = puzzle.paths(600, 400, 12)[0][5]
        self.assertGreater(out.getpixel((round(x), round(y)))[3], 200)
        cols, rows = puzzle.grid(600, 400, 12)                     # centre of the first piece stays transparent
        self.assertEqual(out.getpixel((round(600 / cols / 2), round(400 / rows / 2)))[3], 0)

    def test_invalid_values(self):
        for kwargs in (dict(pieces=13), dict(pieces=48.0), dict(style='red'), dict(seed=-1), dict(seed='1')):
            with self.assertRaises(localization.LocalizedError, msg=kwargs):
                puzzle.apply(photo(), **kwargs)
        with self.assertRaises(localization.LocalizedError):
            puzzle.apply(photo(120, 80), pieces=500)                # pieces under 16 px


class Convert(unittest.TestCase):
    def run_convert(self, fmt, ext, **options):
        d = Path(tempfile.mkdtemp()); src = d / 'in.png'; photo().save(src)
        warnings = convert_image(str(src), str(d / ('out.' + ext)), fmt, options=options)
        return Image.open(d / ('out.' + ext)), warnings

    def test_png_and_jpeg(self):
        out, _ = self.run_convert('PNG', 'png', puzzle=dict(pieces=24, style='dark', seed=2))
        self.assertEqual(out.size, (600, 400))
        self.assertEqual(out.convert('RGB').tobytes(), puzzle.apply(photo(), pieces=24, style='dark', seed=2).tobytes())
        out, warnings = self.run_convert('JPG / JPEG', 'jpg', puzzle=dict(pieces=24))
        self.assertEqual(out.format, 'JPEG')

    def test_after_resize_and_with_pixel_art(self):
        out, _ = self.run_convert('PNG', 'png', size=[300, 200], pixel_art=dict(level=3), puzzle=dict(pieces=12))
        self.assertEqual(out.size, (300, 200))

    def test_invalid_shapes(self):
        for bad in ('x', dict(pieces=24, size=3)):
            with self.assertRaises(ValueError):
                self.run_convert('PNG', 'png', puzzle=bad)


class Stl(unittest.TestCase):
    def test_watertight_size_and_volume(self):
        d = Path(tempfile.mkdtemp())
        info = puzzle_stl.save_stl(d / 'p.stl', 1800, 1200, pieces=24, width_mm=150, thickness_mm=3, clearance_mm=0.25)
        tris = read_stl(info['path'])
        self.assertEqual(info['triangles'], len(tris))
        xs = [v for t in tris for v in t[3::3]]; ys = [v for t in tris for v in t[4::3]]; zs = [v for t in tris for v in t[5::3]]
        self.assertAlmostEqual(max(xs) - min(xs), 150, delta=0.3); self.assertAlmostEqual(max(ys) - min(ys), 100, delta=0.3)
        self.assertEqual((min(zs), max(zs)), (0.0, 3.0))
        edges = collections.Counter(); volume = 0.0
        for t in tris:
            a, b, c = t[3:6], t[6:9], t[9:12]
            for p, q in ((a, b), (b, c), (c, a)):
                edges[tuple(round(v, 4) for v in p), tuple(round(v, 4) for v in q)] += 1
            volume += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
        self.assertFalse([e for e, k in edges.items() if edges.get((e[1], e[0]), 0) != k], 'not watertight')
        self.assertTrue(0.9 * 150 * 100 * 3 < volume < 150 * 100 * 3, volume)       # outward winding, gaps removed
        with self.assertRaises(FileExistsError):
            puzzle_stl.save_stl(d / 'p.stl', 1800, 1200)

    def test_neighbours_keep_the_clearance(self):
        rings, _ = puzzle_stl.pieces_mm(1800, 1200, pieces=24, width_mm=150, clearance_mm=0.3)

        def gap(p, ring):
            best = 1e9
            for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
                dx, dy = bx - ax, by - ay; t = max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy or 1)))
                best = min(best, math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy))
            return best
        for (r, c), ring in rings.items():
            for nb in ((r, c + 1), (r + 1, c)):
                if nb in rings:
                    self.assertGreater(min(gap(p, rings[nb]) for p in ring[::3]), 0.27, (r, c, nb))

    def test_small_pieces_and_invalid_options_refused(self):
        with self.assertRaises(localization.LocalizedError):
            puzzle_stl.pieces_mm(1800, 1200, pieces=500, width_mm=100)
        with self.assertRaises(localization.LocalizedError):
            puzzle_stl.save_stl(Path(tempfile.mkdtemp()) / 'x.stl', 1800, 1200, thickness_mm=7)

    def test_copy_next_to_image(self):
        d = Path(tempfile.mkdtemp()); image = d / 'foto.jpg'; photo(900, 600).save(image)
        first = puzzle_stl.save_stl_copy(image, dict(pieces=24, style='light', seed=1), dict(width_mm=150, thickness_mm=3, clearance_mm=0.25))
        second = puzzle_stl.save_stl_copy(image, dict(pieces=24), dict(width_mm=150, thickness_mm=3, clearance_mm=0.25))
        self.assertEqual([Path(first['path']).name, Path(second['path']).name], ['foto_puzzle.stl', 'foto_puzzle_2.stl'])
        self.assertEqual(first['pieces'], 24)


class Translations(unittest.TestCase):
    def test_messages_in_every_catalog(self):
        from development.locale_additions_puzzle import T
        catalogs = {p.stem: json.loads(p.read_text(encoding='utf-8')) for p in
                    [*(R / 'locales').glob('*.json'), *(R / 'locales' / 'turkic').glob('*.json')] if p.stem not in ('manifest', 'tr')}
        self.assertEqual(len(catalogs), 31)  # 10 main + ja + 20 Turkic
        for code, catalog in catalogs.items():
            missing = [s for s in T if not catalog.get(s)]
            self.assertFalse(missing, (code, missing))


if __name__ == '__main__':
    result = unittest.main(exit=False, verbosity=2).result
    print('PUZZLE_PASS' if result.wasSuccessful() else 'PUZZLE_FAIL')
    sys.exit(0 if result.wasSuccessful() else 1)
