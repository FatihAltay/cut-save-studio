"""Jigsaw puzzle cut lines over a photo, to print and cut at home (Modern only).

Classic never imports this module and nothing heavy runs at import time.

- The grid is chosen from the requested piece count and the image's aspect
  ratio, so pieces stay close to square (``grid``).
- Every inner edge is a classic tab: three cubic Bézier curves with a little
  random jitter, the tab side chosen at random. Shapes come only from ``seed``
  and the grid position, in coordinates relative to the image, so a small
  preview and the full-size output show the same puzzle.
- Lines are drawn supersampled and scaled down (anti-aliased). Their width
  follows the image size so a print shows a clear cutting line.
- 'light': white line with a soft dark shadow (visible on most photos);
  'dark': near-black line.
- Output keeps the input size and mode family (RGB or RGBA). On transparent
  images the lines themselves are opaque.
- Invalid values raise ``localization.LocalizedError`` (a ValueError).
"""
import math
import random
from localization import LocalizedError

PIECE_CHOICES = (12, 24, 35, 48, 70, 100, 150, 300, 500)
# 'relief' shades the photo itself like the bevelled edge of a real jigsaw piece
# (lit on one side, shaded on the other): no painted colour and no black line, so
# no white or black strip is left on a piece's edge when the cut drifts a little.
STYLES = ('relief', 'light', 'dark')
STYLE_LABELS = {'relief': 'Kabartma', 'light': 'Açık', 'dark': 'Koyu'}
OPTION_KEYS = ('pieces', 'style', 'seed')
MIN_PIECE = 16
MAX_PIXELS = 64_000_000
TAB = 0.1        # tab size relative to the edge length
JITTER = 0.04    # random variation of the curve
STEPS = 18       # polyline points per Bézier curve


def validate(pieces=48, style='relief', seed=1):
    if type(pieces) is not int or pieces not in PIECE_CHOICES:
        raise LocalizedError('Parça sayısı şunlardan biri olmalı: {0}.', ', '.join(map(str, PIECE_CHOICES)))
    if style not in STYLES or type(seed) is not int or not 0 <= seed < 2 ** 31:
        raise LocalizedError('Puzzle ayarları geçersiz.')


EXACT_MAX_RATIO = 1.4   # use the exact piece count when pieces stay at most this far from square


def grid(width, height, pieces):
    """(columns, rows) for ``pieces``: the exact count when pieces can stay near-square, else the closest count."""
    def squareness(cols, rows):
        return abs(math.log((width / cols) / (height / rows)))
    exact = [(squareness(c, pieces // c), c, pieces // c) for c in range(1, pieces + 1) if pieces % c == 0]
    best = min(exact)
    if best[0] <= math.log(EXACT_MAX_RATIO):
        return best[1], best[2]
    near = None
    for cols in range(1, pieces + 1):
        rows = max(1, round(pieces / cols))
        score = abs(cols * rows - pieces) / pieces + squareness(cols, rows)
        if near is None or score < near[0]:
            near = (score, cols, rows)
    return near[1], near[2]


def _cubic(p0, p1, p2, p3):
    out = []
    for i in range(1, STEPS + 1):
        t = i / STEPS; u = 1 - t
        out.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                    u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return out


def _edge(start, end, rnd, previous):
    """Polyline of one tabbed edge; returns (points, e) so the next edge continues smoothly."""
    (x0, y0), (x1, y1) = start, end
    length = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    nx, ny = -uy, ux
    flip = 1 if rnd.random() < 0.5 else -1
    j = JITTER
    a = previous if previous is not None else rnd.uniform(-j, j)
    b, c, d, e = (rnd.uniform(-j, j) for _ in range(4))
    t = TAB

    def p(along, across):
        return (x0 + ux * length * along + nx * length * across * flip,
                y0 + uy * length * along + ny * length * across * flip)

    pts = [p(0, 0), p(0.2, a), p(0.5 + b + d, -t + c), p(0.5 - t + b, t + c),
           p(0.5 - 2 * t + b - d, 3 * t + c), p(0.5 + 2 * t + b - d, 3 * t + c), p(0.5 + t + b, t + c),
           p(0.5 + b + d, -t + c), p(0.8, e), p(1, 0)]
    line = [pts[0]] + _cubic(*pts[0:4]) + _cubic(*pts[3:7]) + _cubic(*pts[6:10])
    return line, e


def _edges(width, height, pieces, seed):
    """Tabbed inner edges keyed by position; the same random sequence as before."""
    cols, rows = grid(width, height, pieces)
    pw, ph = width / cols, height / rows
    rnd = random.Random(seed)
    horizontal, vertical = {}, {}
    for r in range(1, rows):            # horizontal inner edges, left to right
        previous = None; y = r * ph
        for c in range(cols):
            horizontal[r, c], previous = _edge((c * pw, y), ((c + 1) * pw, y), rnd, previous)
    for c in range(1, cols):            # vertical inner edges, top to bottom
        previous = None; x = c * pw
        for r in range(rows):
            vertical[c, r], previous = _edge((x, r * ph), (x, (r + 1) * ph), rnd, previous)
    return cols, rows, pw, ph, horizontal, vertical


def paths(width, height, pieces=48, seed=1):
    """Every cut line as a polyline in pixel coordinates of a width x height image."""
    cols, rows, _, _, horizontal, vertical = _edges(width, height, pieces, seed)
    lines = []
    for r in range(1, rows):
        row = []
        for c in range(cols):
            row.extend(horizontal[r, c] if not row else horizontal[r, c][1:])
        lines.append(row)
    for c in range(1, cols):
        col = []
        for r in range(rows):
            col.extend(vertical[c, r] if not col else vertical[c, r][1:])
        lines.append(col)
    return lines


def outlines(width, height, pieces=48, seed=1):
    """Closed outline of every piece, clockwise in image coordinates (y down), keyed (row, col)."""
    cols, rows, pw, ph, horizontal, vertical = _edges(width, height, pieces, seed)
    result = {}
    for r in range(rows):
        for c in range(cols):
            x0, y0, x1, y1 = c * pw, r * ph, (c + 1) * pw, (r + 1) * ph
            top = horizontal[r, c] if r else [(x0, y0), (x1, y0)]
            right = vertical[c + 1, r] if c + 1 < cols else [(x1, y0), (x1, y1)]
            bottom = horizontal[r + 1, c][::-1] if r + 1 < rows else [(x1, y1), (x0, y1)]
            left = vertical[c, r][::-1] if c else [(x0, y1), (x0, y0)]
            ring = top + right[1:] + bottom[1:] + left[1:-1]
            result[r, c] = ring
    return result


def line_width(width, height):
    return max(2, round(min(width, height) / 350))


def apply(im, pieces=48, style='relief', seed=1):
    """Draw the puzzle over an (already oriented) image; same size out."""
    from PIL import Image, ImageDraw, ImageFilter
    validate(pieces, style, seed)
    w, h = im.size
    if w * h > MAX_PIXELS:
        raise LocalizedError('Görsel puzzle için çok büyük ({0} MP); en fazla {1} MP.',
                             round(w * h / 1e6, 1), MAX_PIXELS // 1_000_000)
    cols, rows = grid(w, h, pieces)
    if w / cols < MIN_PIECE or h / rows < MIN_PIECE:
        raise LocalizedError('Görsel puzzle için çok küçük; her parça en az {0} piksel olmalı.', MIN_PIECE)
    alpha = 'A' in im.getbands() or 'transparency' in im.info
    base = im.convert('RGBA' if alpha else 'RGB')
    k = 2 if w * h <= 16_000_000 else 1          # supersampling for smooth curves
    lw = line_width(w, h)
    mask = Image.new('L', (w * k, h * k), 0)
    draw = ImageDraw.Draw(mask)
    for line in paths(w, h, pieces, seed):
        draw.line([(x * k, y * k) for x, y in line], fill=255, width=lw * k, joint='curve')
    edge = max(1, lw * k // 2)                      # outer border, also a cutting guide
    draw.rectangle((0, 0, w * k - 1, h * k - 1), outline=255, width=edge)
    if k != 1:
        mask = mask.resize((w, h), Image.Resampling.LANCZOS)
    rgb = base.convert('RGB')
    if style == 'relief':
        from PIL import ImageChops, ImageEnhance
        # Highlight up-left of the cut, shade down-right: a bevel in the photo's own colours.
        o = max(1, lw // 2)
        hi = ImageChops.offset(mask, -o, -o).filter(ImageFilter.GaussianBlur(0.8)).point(lambda v: int(v * 0.85))
        sh = ImageChops.offset(mask, o, o).filter(ImageFilter.GaussianBlur(0.8)).point(lambda v: int(v * 0.85))
        rgb = Image.composite(ImageEnhance.Brightness(rgb).enhance(1.5), rgb, hi)
        rgb = Image.composite(ImageEnhance.Brightness(rgb).enhance(0.66), rgb, sh)
    elif style == 'light':
        shadow = mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(max(1, lw)))
        rgb = Image.composite(Image.new('RGB', (w, h), (0, 0, 0)), rgb, shadow.point(lambda v: v * 0.55))
        rgb = Image.composite(Image.new('RGB', (w, h), (255, 255, 255)), rgb, mask)
    else:
        rgb = Image.composite(Image.new('RGB', (w, h), (20, 20, 20)), rgb, mask)
    if not alpha:
        return rgb
    from PIL import ImageChops
    out = rgb.convert('RGBA')
    out.putalpha(ImageChops.lighter(base.getchannel('A'), mask))
    return out


def puzzle(im, pieces=48, style='relief', seed=1):
    """Preview entry: orient by EXIF, take the first frame, apply."""
    from PIL import ImageOps
    if getattr(im, 'is_animated', False):
        im.seek(0)
    return apply(ImageOps.exif_transpose(im), pieces, style, seed)
