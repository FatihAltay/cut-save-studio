"""Pixel-art cat frames for the mascot (Pet Cats Pack by LuizMelo, CC0).

assets/shared/mascot/cat-N/<animation>.png are the original strips: 50 x 50 px
cells side by side. Every frame of one cat is cropped to the same box (the
union of all its frames) so the cat never jumps between animations, then
scaled up with nearest-neighbour by an integer factor. The art is never
recoloured: the user picks one of the pack's six cats.
"""
import json
from functools import lru_cache

from PIL import Image

from localization import Message
from runtime_paths import asset

CELL = 50
# The pack's six cats, exactly as drawn; the user picks one (no recolouring).
COLORS = {
    'cat-1': Message('Sarı'),
    'cat-2': Message('Siyah'),
    'cat-3': Message('Siyam'),
    'cat-4': Message('Gri'),
    'cat-5': Message('Beyaz'),
    'cat-6': Message('Tekir'),
}
DEFAULT_COLOR = 'cat-1'
ANIMATIONS = ('idle', 'sitting', 'laying', 'sleeping1', 'sleeping2', 'licking-1', 'licking-2',
              'stretching', 'meow', 'itch', 'walk', 'run')


def folder():
    return asset('assets') / 'shared' / 'mascot'


@lru_cache(maxsize=4)
def _cells(color):
    """{animation: [50x50 RGBA cells]} and the union box of the cat (unscaled)."""
    base = folder() / (color if color in COLORS else DEFAULT_COLOR)
    cells, box = {}, None
    for anim in ANIMATIONS:
        path = base / f'{anim}.png'
        if not path.is_file():
            continue  # cat-3 has no itch animation
        strip = Image.open(path).convert('RGBA')
        frames = [strip.crop((i * CELL, 0, i * CELL + CELL, CELL)) for i in range(strip.width // CELL)]
        cells[anim] = frames
        for frame in frames:
            b = frame.getbbox()
            if b:
                box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    return cells, box


@lru_cache(maxsize=8)
def frames(color, scale):
    """{animation: [(facing right, facing left), ...]} scaled by an integer factor, and (w, h)."""
    cells, box = _cells(color)
    out = {}
    for anim, frames_ in cells.items():
        row = []
        for cell in frames_:
            img = cell.crop(box).resize(((box[2] - box[0]) * scale, (box[3] - box[1]) * scale), Image.NEAREST)
            row.append((img, img.transpose(Image.FLIP_LEFT_RIGHT)))
        out[anim] = row
    return out, ((box[2] - box[0]) * scale, (box[3] - box[1]) * scale)


@lru_cache(maxsize=2)
def meow_effect(scale):
    """The pack's three-frame 'meow' sound lines (16 x 16 each), scaled."""
    strip = Image.open(folder() / 'meow-vfx.png').convert('RGBA')
    n = strip.width // strip.height
    s = strip.height
    return [strip.crop((i * s, 0, i * s + s, s)).resize((s * scale // 2, s * scale // 2), Image.NEAREST) for i in range(n)]


def labels():
    return dict(COLORS)


def preview(color, scale=3):
    """First 'sitting' frame, for menus and settings."""
    anims, _ = frames(color, scale)
    return anims['sitting'][0][0]


def available():
    return [key for key in COLORS if (folder() / key).is_dir()]


def credits():
    return json.dumps({'art': 'Pet Cats Pack by LuizMelo', 'url': 'https://luizmelo.itch.io/pet-cat-pack', 'license': 'CC0'})
