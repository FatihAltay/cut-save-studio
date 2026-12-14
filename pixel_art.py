"""Pixel art effect for still images (Modern only; Classic never imports this).

Pipeline: normalize mode -> pad edges to whole blocks -> exact box average per
block (premultiplied alpha) -> threshold alpha -> quantize opaque colors ->
optional nearest-neighbour upscale. Only Pillow is used and nothing heavy runs
at import time.

Behaviour decisions (shared contract with the desktop preview):
- EXIF orientation: ``pixelate`` applies ``ImageOps.exif_transpose`` first.
  ``image_convert`` calls ``apply`` directly because it already honoured the
  user's orientation choice.
- Animated GIF/WebP/APNG: only the current (first) frame is processed; callers
  report this to the user.
- Modes: 1/L/P/CMYK/I/F/... become RGB; anything with alpha (or a ``P``
  transparency entry) becomes RGBA. Output is RGB or RGBA.
- Alpha: block alpha is averaged, then thresholded at 128 to fully opaque or
  fully transparent (pixel art has no soft edges). Transparent pixels never
  influence the palette, and their colors do not bleed into opaque blocks.
- Block alignment: the image is padded to whole blocks by repeating its last
  column/row, so edge blocks average only real colors. With ``native=False``
  the result is cropped back to the input size (edge blocks may be cut, but
  each visible block stays a single color). With ``native=True`` the output is
  ceil(width/block) x ceil(height/block).
- Palette: ``'auto'`` derives up to ``colors`` colors (fast octree: keeps small saturated
  areas such as stars or skin tones that median cut averages into grey). A named
  palette ignores ``colors``; every output color comes from that palette.
- Size limit: inputs above ``MAX_PIXELS`` are refused with ValueError.
- Invalid values raise ``localization.LocalizedError`` (a ValueError) whose
  Turkish source text is translated in locales/*.json.
"""
from itertools import islice
from localization import LocalizedError

BLOCK_RANGE = (2, 64)
COLOR_CHOICES = (4, 8, 16, 32, 64)
MAX_PIXELS = 64_000_000
ALPHA_THRESHOLD = 128
SAMPLE_LIMIT = 1_000_000

# Our own neutral palettes; no names or colors of commercial devices/products.
PALETTES = {
    'auto': None,
    'gray4': ['#1a1a1a', '#5c5c5c', '#a8a8a8', '#f0f0f0'],
    'pastel8': ['#2b2b38', '#f4f1e8', '#f2a7a7', '#f7d08a',
                '#b9e4a8', '#9fd3e6', '#b8a9e8', '#f6c1dd'],
    'warm16': ['#1c1210', '#3b1f18', '#5e2c1e', '#8a3b22', '#b5502a', '#d8703a',
               '#ec9a4c', '#f6c46a', '#fbe39a', '#fff6d8', '#7a5a3c', '#a88358',
               '#cfae7c', '#6b2a3a', '#a8434e', '#e07a6e'],
    'cool16': ['#0d1020', '#18213d', '#24345e', '#2f4b80', '#3a66a3', '#4c86c2',
               '#6aa8da', '#94c8ea', '#c4e3f4', '#f0f8fc', '#1f3d3a', '#2e6158',
               '#43887a', '#69b09c', '#a3d6c2', '#5a5a8a'],
}
PALETTE_LABELS = {
    'auto': 'Otomatik',
    'gray4': 'Gri 4',
    'pastel8': 'Pastel 8',
    'warm16': 'Sıcak 16',
    'cool16': 'Soğuk 16',
}
OPTION_KEYS = ('block', 'colors', 'dither', 'palette', 'native', 'level')
LEVEL_RANGE = (0, 10)
# Level 1 keeps ~256 blocks across the long edge, level 10 ~16 (geometric steps);
# level 0 only reduces colours. Relative, so every image size looks alike.
LEVEL_CELLS = (256, 16)


def block_for_level(width, height, level):
    """Block size for a 0-10 pixel art level on an image of this size."""
    if level == 0:
        return 1
    first, last = LEVEL_CELLS
    cells = first * (last / first) ** ((level - 1) / 9)
    return max(2, min(max(width, height), round(max(width, height) / cells)))


def _rgb(hex_color):
    value = hex_color.lstrip('#')
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def validate(block=8, colors=16, dither=False, palette='auto', native=False, level=None):
    """Raise LocalizedError for any value the UI could not have produced.

    With ``level`` (0-10) the block size follows the image size and ``block`` is ignored."""
    if level is not None:
        low, high = LEVEL_RANGE
        if type(level) is not int or not low <= level <= high:
            raise LocalizedError('Pixel art düzeyi {0}–{1} arasında olmalı.', low, high)
    else:
        low, high = BLOCK_RANGE
        if type(block) is not int or not low <= block <= high:
            raise LocalizedError('Piksel boyutu {0}–{1} arasında olmalı.', low, high)
    if palette not in PALETTES:
        raise LocalizedError('Bilinmeyen palet: {0}.', str(palette))
    if PALETTES[palette] is None and (type(colors) is not int or colors not in COLOR_CHOICES):
        raise LocalizedError('Renk sayısı şunlardan biri olmalı: {0}.',
                             ', '.join(map(str, COLOR_CHOICES)))
    if type(dither) is not bool or type(native) is not bool:
        raise LocalizedError('Pixel art ayarları geçersiz.')


def _normalize(im):
    has_alpha = 'A' in im.getbands() or 'transparency' in im.info
    target = 'RGBA' if has_alpha else 'RGB'
    if im.mode == target:
        return im.copy()
    if im.mode in ('I', 'I;16', 'I;16B', 'F'):
        im = im.convert('L')
    return im.convert(target)


def _pad(im, block):
    from PIL import Image
    w, h = im.size
    pw, ph = -(-w // block) * block, -(-h // block) * block
    if (pw, ph) == (w, h):
        return im
    canvas = Image.new(im.mode, (pw, ph))
    canvas.paste(im, (0, 0))
    if pw > w:
        canvas.paste(im.crop((w - 1, 0, w, h)).resize((pw - w, h)), (w, 0))
    if ph > h:
        canvas.paste(canvas.crop((0, h - 1, pw, h)).resize((pw, ph - h)), (0, h))
    return canvas


def _palette_image(colors_rgb):
    from PIL import Image
    flat = [c for rgb in colors_rgb for c in rgb]
    # Pad with the last real color: zero padding would add black as an option.
    flat += list(colors_rgb[-1]) * (256 - len(colors_rgb))
    pal = Image.new('P', (1, 1))
    pal.putpalette(flat)
    return pal


def apply(im, block=8, colors=16, dither=False, palette='auto', native=False, level=None):
    """Pixelate an already oriented image; see the module docstring."""
    from PIL import Image
    validate(block, colors, dither, palette, native, level)
    w, h = im.size
    if level is not None:
        block = block_for_level(w, h, level)
    if w * h > MAX_PIXELS:
        raise LocalizedError('Görsel pixel art için çok büyük ({0} MP); en fazla {1} MP.',
                             round(w * h / 1e6, 1), MAX_PIXELS // 1_000_000)
    im = _normalize(im)
    alpha = im.mode == 'RGBA'
    padded = _pad(im, block)
    if alpha:
        small = padded.convert('RGBa').reduce(block).convert('RGBA')
        mask = small.getchannel('A').point(lambda v: 255 if v >= ALPHA_THRESHOLD else 0)
        rgb = small.convert('RGB')
    else:
        small = padded.reduce(block)
        mask, rgb = None, small
    mode = Image.Dither.FLOYDSTEINBERG if dither else Image.Dither.NONE
    if PALETTES[palette] is None:
        if mask is None:
            sample = rgb
        else:
            # Palette from opaque pixels only; huge images use an even sample.
            step = max(1, rgb.width * rgb.height // SAMPLE_LIMIT)
            pairs = islice(zip(rgb.getdata(), mask.getdata()), 0, None, step)
            opaque = [px for px, a in pairs if a]
            if not opaque:
                result = Image.new('RGBA', rgb.size, (0, 0, 0, 0))
                return result if native else result.resize((w, h), Image.Resampling.NEAREST)
            sample = Image.new('RGB', (len(opaque), 1))
            sample.putdata(opaque)
        pal = sample.quantize(colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    else:
        pal = _palette_image([_rgb(c) for c in PALETTES[palette]])
    out = rgb.quantize(palette=pal, dither=mode).convert('RGB')
    if mask is not None:
        out = out.convert('RGBA')
        out.putalpha(mask)
    if native:
        return out
    big = out.resize((out.width * block, out.height * block), Image.Resampling.NEAREST)
    return big.crop((0, 0, w, h)) if big.size != (w, h) else big


def pixelate(im, block=8, colors=16, dither=False, palette='auto', native=False, level=None):
    """Public entry for the preview: orient by EXIF, take the first frame, apply."""
    from PIL import ImageOps
    if getattr(im, 'is_animated', False):
        im.seek(0)
    return apply(ImageOps.exif_transpose(im), block, colors, dither, palette, native, level)
