"""Offline checks for pixel art download outputs: thumbnail plan, PNG copies, gallery transform.

Synthetic images only; no network, no provider. This is not native GUI acceptance.
"""
import sys, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from PIL import Image, ImageDraw
from download_output_plan import build_plan
from pixel_art_files import save_pixel_copy, thumbnail_transform

OPTIONS = {'block': 8, 'colors': 8, 'dither': False, 'palette': 'auto', 'native': False}


def picture(path, size=(203, 117), fmt='JPEG'):
    im = Image.linear_gradient('L').resize(size).convert('RGB')
    ImageDraw.Draw(im).ellipse((40, 20, 140, 100), fill=(240, 40, 90))
    im.save(path, fmt)
    return path


class Plan(unittest.TestCase):
    meta = {'_thumbnail': 'cover.jpg'}

    def plan(self, output):
        return build_plan(self.meta, {}, [], [output])

    def test_plain_thumbnail_unchanged(self):
        self.assertEqual(self.plan({'format': 'PNG'}), [{'name': 'Thumbnail', 'kind': 'thumbnail'}])

    def test_plain_and_pixel(self):
        plan = self.plan({'format': 'PNG', 'plain': True, 'pixel_art': OPTIONS})
        self.assertEqual([p['name'] for p in plan], ['Thumbnail', 'Thumbnail_pixel'])
        self.assertEqual(plan[1]['pixel_art'], OPTIONS)

    def test_pixel_only(self):
        plan = self.plan({'format': 'PNG', 'plain': False, 'pixel_art': OPTIONS})
        self.assertEqual([p['name'] for p in plan], ['Thumbnail_pixel'])

    def test_invalid_options_refused(self):
        for bad in ({'block': 1}, {'colors': 7}, {'palette': 'nope'}, {'shape': 'x'}, 'text'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.plan({'format': 'PNG', 'pixel_art': {**OPTIONS, **bad} if isinstance(bad, dict) else bad})

    def test_needs_thumbnail(self):
        with self.assertRaises(ValueError):
            build_plan({}, {}, [], [{'format': 'PNG', 'pixel_art': OPTIONS}])


class Copies(unittest.TestCase):
    def test_copy_next_to_original_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            src = picture(Path(d) / 'post_01.jpg')
            before = src.read_bytes()
            first = save_pixel_copy(src, OPTIONS)
            second = save_pixel_copy(src, OPTIONS)
            self.assertEqual(first.name, 'post_01_pixel.png')
            self.assertEqual(second.name, 'post_01_pixel_2.png')
            self.assertEqual(src.read_bytes(), before, 'original download must stay untouched')
            with Image.open(first) as im:
                self.assertEqual(im.format, 'PNG')
                self.assertEqual(im.size, (203, 117))
                self.assertLessEqual(len(im.getcolors(1 << 24)), 8)

    def test_copy_into_other_folder_with_stem(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as out:
            src = picture(Path(d) / 'artwork.png', fmt='PNG')
            target = save_pixel_copy(src, {**OPTIONS, 'native': True}, out, 'cover')
            self.assertEqual(target, Path(out) / 'cover_pixel.png')
            with Image.open(target) as im:
                self.assertEqual(im.size, (26, 15))  # ceil(203/8) x ceil(117/8)

    def test_gallery_transform_keeps_size(self):
        im = Image.linear_gradient('L').resize((120, 90)).convert('RGB')
        shown = thumbnail_transform(OPTIONS)(im)
        self.assertEqual(shown.size, im.size)
        self.assertLessEqual(len(shown.getcolors(1 << 24)), 8)


class Levels(unittest.TestCase):
    def test_level_scale_is_relative_and_monotonic(self):
        import pixel_art
        for size in ((1600, 1000), (320, 180), (4000, 3000)):
            blocks = [pixel_art.block_for_level(*size, level) for level in range(11)]
            self.assertEqual(blocks[0], 1)
            self.assertEqual(blocks, sorted(blocks), size)
            self.assertGreater(blocks[10], blocks[1], size)
        # Same level, same look: about the same number of blocks across any size.
        a = 1600 / pixel_art.block_for_level(1600, 1000, 7); b = 320 / pixel_art.block_for_level(320, 180, 7)
        self.assertLess(abs(a - b) / a, 0.25)

    def test_level_zero_only_reduces_colours(self):
        import pixel_art
        im = Image.linear_gradient('L').resize((120, 90)).convert('RGB')
        out = pixel_art.apply(im, level=0, colors=8)
        self.assertEqual(out.size, im.size)
        self.assertLessEqual(len(out.getcolors(1 << 24)), 8)

    def test_level_through_convert_and_plan(self):
        import pixel_art
        from image_convert import convert_image
        level = {'level': 6, 'colors': 16, 'dither': False, 'palette': 'auto', 'native': True}
        with tempfile.TemporaryDirectory() as d:
            src = picture(Path(d) / 'in.png', size=(640, 400), fmt='PNG')
            convert_image(src, Path(d) / 'out.png', 'PNG', options={'pixel_art': level})
            with Image.open(Path(d) / 'out.png') as out:
                block = pixel_art.block_for_level(640, 400, 6)
                self.assertEqual(out.size, (-(-640 // block), -(-400 // block)))
        plan = build_plan({'_thumbnail': 'c.jpg'}, {}, [], [{'format': 'PNG', 'plain': False, 'pixel_art': level}])
        self.assertEqual(plan[0]['pixel_art'], level)
        for bad in (11, -1, 2.5):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pixel_art.validate(**{**level, 'level': bad})


class PhotoLinks(unittest.TestCase):
    def test_photo_links(self):
        from modern_photo_download import is_photo_link
        for url in ('https://www.instagram.com/p/CPd37qWlw2p/', 'https://x.com/a/status/1', 'https://old.reddit.com/r/x/comments/1/y/',
                    'https://upload.wikimedia.org/wikipedia/commons/a/a9/Example.jpg', 'http://example.com/a.PNG'):
            self.assertTrue(is_photo_link(url), url)
        for url in ('https://www.youtube.com/watch?v=jNQXAC9IVRw', 'ftp://example.com/a.jpg', 'not a url', 'https://example.com/page'):
            self.assertFalse(is_photo_link(url), url)


if __name__ == '__main__':
    result = unittest.main(exit=False, verbosity=2).result
    ok = result.wasSuccessful()
    print('PIXEL_ART_OUTPUTS_PASS' if ok else 'PIXEL_ART_OUTPUTS_FAIL', result.testsRun)
    sys.exit(0 if ok else 1)
