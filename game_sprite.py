"""Photo -> game-ready pixel art at an exact pixel size (Modern only).

The result is a *small* RGBA image of exactly ``width`` x ``height`` pixels,
not a big picture made of coarse squares. Contract:

- Fit: the subject is scaled to fit inside the target; the rest stays fully
  transparent. The subject sits bottom-centred (a character stands on the
  ground line). With an outline, one pixel of room is kept on every side.
- With transparency (own alpha or background removed) the image is first
  cropped to its visible pixels, so the subject fills the frame.
- Level 0-10: 0 means one source block per output pixel; higher levels make
  each art pixel 2-8 output pixels wide (block = round(8 ** (level / 10))),
  still inside the same exact output size.
- Colours: 8-64, palette from the visible pixels only (fast octree).
  Dither (Floyd-Steinberg) is off by default.
- Alpha is binary: every pixel is either fully opaque or fully transparent
  (threshold 128). Transparent pixels are stored as (0, 0, 0, 0).
- Outline: optional 1 px ring on transparent pixels that touch the subject
  (4-neighbourhood), in a dark tone of the subject's own palette.
- Background removal (offline, no model download): colours along the image
  border are learnt as background and colours around the centre as subject
  (k-means on brightness + weighted chroma, refined three times); the subject
  is the part connected to the centre. Small specks inside it are filled;
  larger enclosed background (between the legs) stays transparent. Works on
  plain, blurred or clearly different backgrounds; a subject in the same
  colours as its surroundings, or far from the centre, needs a cut-out made
  beforehand.
- Output: PNG only (``save_png``).
"""
from localization import LocalizedError

PRESETS = (
    ('16×16', 16, 16, ''),
    ('24×24', 24, 24, ''),
    ('32×32', 32, 32, ''),
    ('48×64', 48, 64, 'karakter'),
    ('64×64', 64, 64, ''),
    ('96×96', 96, 96, 'portre'),
    ('96×128', 96, 128, ''),
    ('128×128', 128, 128, ''),
    ('640×360', 640, 360, 'ekran'),
)
SIZE_RANGE = (4, 1024)
COLOR_RANGE = (8, 64)
COLOR_CHOICES = (8, 12, 16, 24, 32, 48, 64)
LEVEL_RANGE = (0, 10)
DEFAULTS = dict(level=0, colors=32, dither=False, outline=False, remove_background=False)
MAX_PIXELS = 64_000_000
ALPHA_THRESHOLD = 128
WORK_EDGE = 768
SEGMENT_EDGE = 192
CLUSTERS = 8
CHROMA_WEIGHT = 3.0
HOLE_MATCH = 6
# The game renders a 640x360 screen at 3x on the display.
GAME_SCREEN = (640, 360)
GAME_SCALE = 3


def block_for_level(level):
    return max(1, round(8 ** (level / 10)))


def validate(width, height, level=0, colors=32, dither=False, outline=False, remove_background=False):
    low, high = SIZE_RANGE
    for value in (width, height):
        if type(value) is not int or not low <= value <= high:
            raise LocalizedError('Ölçü {0}–{1} piksel arasında olmalı.', low, high)
    low, high = LEVEL_RANGE
    if type(level) is not int or not low <= level <= high:
        raise LocalizedError('Pixel art düzeyi {0}–{1} arasında olmalı.', low, high)
    low, high = COLOR_RANGE
    if type(colors) is not int or not low <= colors <= high:
        raise LocalizedError('Renk sayısı {0}–{1} arasında olmalı.', low, high)
    if not all(type(v) is bool for v in (dither, outline, remove_background)):
        raise LocalizedError('Pixel art ayarları geçersiz.')


def _rgba(im):
    from PIL import ImageOps
    if getattr(im, 'is_animated', False):
        im.seek(0)
    im = ImageOps.exif_transpose(im)
    if im.mode in ('I', 'I;16', 'I;16B', 'F'):
        im = im.convert('L')
    return im.convert('RGBA')


def _shrink(im, size):
    """Area-average resize on premultiplied alpha (no colour bleed from clear pixels)."""
    from PIL import Image
    if im.size == size:
        return im
    return im.convert('RGBa').resize(size, Image.Resampling.BOX).convert('RGBA')


def _kmeans(samples, k, seed, iters=8):
    """k-means from a fixed seed, so the same photo always gives the same cut."""
    import numpy as np
    if len(samples) <= k:
        return samples.astype(float)
    rng = np.random.default_rng(seed)
    centres = samples[rng.choice(len(samples), k, replace=False)].astype(float)
    for _ in range(iters):
        label = ((samples[:, None, :] - centres[None]) ** 2).sum(-1).argmin(1)
        for i in range(k):
            members = samples[label == i]
            if len(members):
                centres[i] = members.mean(0)
    return centres


def _nearest(pixels, centres):
    import numpy as np
    return np.min([((pixels - c) ** 2).sum(-1) for c in centres], axis=0)


def _grow(mask, seeds):
    """Part of ``mask`` connected (4-neighbourhood) to ``seeds``."""
    region = mask & seeds
    while region.any():
        grown = _dilate(region) & mask
        if (grown == region).all():
            break
        region = grown
    return region


def remove_background(im):
    """Make the background transparent (see module notes); returns RGBA."""
    import numpy as np
    from PIL import Image, ImageFilter
    im = im.convert('RGBA')
    w, h = im.size
    scale = min(1.0, SEGMENT_EDGE / max(w, h))
    small = _shrink(im, (max(8, round(w * scale)), max(8, round(h * scale))))
    visible = np.array(small.getchannel('A')) >= ALPHA_THRESHOLD
    # Brightness plus weighted chroma: a pale blue lake and white fur differ in
    # hue rather than in brightness.
    ycc = np.array(small.convert('RGB').convert('YCbCr')).astype(float) * np.array([1.0, CHROMA_WEIGHT, CHROMA_WEIGHT])
    H, W = visible.shape
    band = max(2, round(min(H, W) * 0.04))
    border = np.zeros((H, W), bool)
    border[:band] = border[-band:] = True; border[:, :band] = border[:, -band:] = True
    yy, xx = np.mgrid[0:H, 0:W]
    centre = ((yy - H / 2) / (H * 0.22)) ** 2 + ((xx - W / 2) / (W * 0.22)) ** 2 <= 1
    if not (border & visible).any() or not (centre & visible).any():
        return im
    background = border_colours = _kmeans(ycc[border & visible], CLUSTERS, 0)
    inner = ycc[centre & visible]
    distinct = inner[_nearest(inner, background) > 30 ** 2]
    subject = _kmeans(distinct if len(distinct) >= 10 else inner, CLUSTERS, 0)
    mask = visible
    for _round in range(3):
        guess = (_nearest(ycc, subject) < _nearest(ycc, background)) & visible
        guess = np.array(Image.fromarray(guess.astype(np.uint8) * 255).filter(ImageFilter.ModeFilter(5))) > 127
        found = _grow(guess, centre & guess)
        if not found.any():
            break
        mask = found
        background = _kmeans(ycc[~mask & visible], CLUSTERS, 1)
        subject = _kmeans(ycc[mask], CLUSTERS, 2)
    # Enclosed patches: transparent only when they look like the border's own
    # background colours (the gap between the legs); shading inside the subject
    # and small specks are filled.
    outside = _grow(~mask, border)
    holes = ~mask & ~outside
    if holes.any():
        speck = max(4, round(H * W * 0.003))
        remaining = holes.copy()
        while remaining.any():
            y, x = np.argwhere(remaining)[0]
            seed = np.zeros_like(remaining); seed[y, x] = True
            piece = _grow(remaining, seed)
            remaining &= ~piece
            looks_like_border = np.median(_nearest(ycc[piece], border_colours)) <= HOLE_MATCH ** 2
            if piece.sum() <= speck or not looks_like_border:
                mask |= piece
    full = Image.fromarray(mask.astype(np.uint8) * 255).resize((w, h), Image.Resampling.BILINEAR)
    alpha = np.minimum(np.array(full.point(lambda v: 255 if v >= 128 else 0)), np.array(im.getchannel('A')))
    out = im.copy()
    out.putalpha(Image.fromarray(alpha))
    return out


def _dilate(mask):
    out = mask.copy()
    out[1:] |= mask[:-1]; out[:-1] |= mask[1:]
    out[:, 1:] |= mask[:, :-1]; out[:, :-1] |= mask[:, 1:]
    return out


def _crop_visible(im):
    mask = im.getchannel('A').point(lambda v: 255 if v >= ALPHA_THRESHOLD else 0)
    box = mask.getbbox()
    return im.crop(box) if box else None


def _quantize(small, colors, dither):
    """Binary alpha + palette from visible pixels only."""
    import numpy as np
    from PIL import Image
    a = np.array(small)
    mask = a[..., 3] >= ALPHA_THRESHOLD
    if not mask.any():
        return Image.new('RGBA', small.size, (0, 0, 0, 0)), []
    opaque = a[..., :3][mask]
    sample = Image.fromarray(opaque.reshape(1, -1, 3), 'RGB')
    pal = sample.quantize(colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    # Fill clear pixels with the average visible colour so dithering does not
    # carry the old background into the subject's edge.
    rgb = a[..., :3].copy()
    rgb[~mask] = opaque.mean(axis=0).astype(np.uint8)
    if dither:
        out = np.array(Image.fromarray(rgb, 'RGB').quantize(palette=pal, dither=Image.Dither.FLOYDSTEINBERG).convert('RGBA'))
    else:
        # Exact nearest palette colour: Pillow's fast lookup picks a farther
        # colour for about 1 in 6 pixels of a soft photo. Only palette entries
        # the octree really produced are candidates (the rest are padding).
        entries = np.unique(np.array(pal))
        flat = np.array(pal.getpalette(), dtype=np.int32).reshape(-1, 3)
        colours = flat[entries]
        index = np.argmin(((rgb[..., None, :].astype(np.int32) - colours[None, None]) ** 2).sum(-1), axis=-1)
        out = np.dstack([colours[index].astype(np.uint8), np.full(index.shape, 255, np.uint8)])
    out[~mask] = 0
    used = [tuple(int(v) for v in c) for c in np.unique(out[..., :3][mask], axis=0)]
    return Image.fromarray(out, 'RGBA'), used


def _outline(canvas, used):
    if not used:
        return canvas
    import numpy as np
    from PIL import Image
    a = np.array(canvas)
    on = a[..., 3] == 255
    near = np.zeros_like(on)
    near[1:] |= on[:-1]; near[:-1] |= on[1:]
    near[:, 1:] |= on[:, :-1]; near[:, :-1] |= on[:, 1:]
    ring = near & ~on
    darkest = min(used, key=lambda c: 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2])
    a[ring] = [round(v * 0.35) for v in darkest] + [255]
    return Image.fromarray(a, 'RGBA')


def make_sprite(im, width, height, level=0, colors=32, dither=False, outline=False, remove_background=False):
    """Return an RGBA image of exactly width x height; see the module docstring."""
    from PIL import Image
    validate(width, height, level, colors, dither, outline, remove_background)
    w, h = im.size
    if w * h > MAX_PIXELS:
        raise LocalizedError('Görsel pixel art için çok büyük ({0} MP); en fazla {1} MP.',
                             round(w * h / 1e6, 1), MAX_PIXELS // 1_000_000)
    source = _rgba(im)
    work = max(WORK_EDGE, 4 * max(width, height))
    if max(source.size) > work:
        ratio = work / max(source.size)
        source = _shrink(source, (max(1, round(source.width * ratio)), max(1, round(source.height * ratio))))
    if remove_background:
        source = remove_background_fn(source)
    canvas = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    has_clear = source.getchannel('A').getextrema()[0] < 255
    if has_clear:
        source = _crop_visible(source)
        if source is None:
            return canvas
    margin = 1 if outline else 0
    inner_w, inner_h = width - 2 * margin, height - 2 * margin
    if inner_w < 1 or inner_h < 1:
        raise LocalizedError('Ölçü {0}–{1} piksel arasında olmalı.', *SIZE_RANGE)
    scale = min(inner_w / source.width, inner_h / source.height)
    fit_w = min(inner_w, max(1, round(source.width * scale)))
    fit_h = min(inner_h, max(1, round(source.height * scale)))
    block = min(block_for_level(level), max(1, min(fit_w, fit_h) // 2))
    cells = (max(1, -(-fit_w // block)), max(1, -(-fit_h // block)))
    art, used = _quantize(_shrink(source, cells), colors, dither)
    if block > 1:
        art = art.resize((cells[0] * block, cells[1] * block), Image.Resampling.NEAREST)
        left = (art.width - fit_w) // 2
        top = art.height - fit_h
        art = art.crop((left, top, left + fit_w, top + fit_h))
    x = (width - fit_w) // 2
    y = height - margin - fit_h
    canvas.paste(art, (x, y))
    if outline:
        canvas = _outline(canvas, used)
    return canvas


remove_background_fn = remove_background


def save_png(sprite, path):
    if sprite.mode != 'RGBA':
        sprite = sprite.convert('RGBA')
    sprite.save(path, 'PNG', optimize=True)
    return path


def game_preview(sprite, scale=GAME_SCALE, cell=None, colors=('#3a3a3a', '#2a2a2a')):
    """Nearest-neighbour enlargement on a checkerboard, as it looks in game."""
    from PIL import Image
    big = sprite.resize((sprite.width * scale, sprite.height * scale), Image.Resampling.NEAREST)
    cell = cell or max(4, scale * 4)
    board = Image.new('RGBA', big.size, colors[0])
    from PIL import ImageDraw
    draw = ImageDraw.Draw(board)
    for yy in range(0, big.height, cell):
        for xx in range((yy // cell) % 2 * cell, big.width, cell * 2):
            draw.rectangle((xx, yy, xx + cell - 1, yy + cell - 1), fill=colors[1])
    board.alpha_composite(big)
    return board.convert('RGB')
