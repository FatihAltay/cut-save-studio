"""App icon from the mascot: the sitting cat (Pet Cats Pack, CC0) on a rounded tile.

    python development/make_mascot_icon.py [--preview OUT.png]

The cat's pixels are not edited, only scaled by whole numbers (nearest
neighbour) so every art pixel stays square. Small sizes drop the tile margin
so the cat stays readable. Writes app_icon.ico, assets/shared/favicon.ico,
assets/shared/favicon-512.png and assets/shared/apple-touch-icon.png.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

R = Path(__file__).resolve().parents[1]
CAT = R / 'assets' / 'shared' / 'mascot' / 'cat-1' / 'sitting.png'
TILE = '#FFF3DC'      # cream: the yellow cat reads on light and dark taskbars alike


def cat():
    im = Image.open(CAT).convert('RGBA')
    return im.crop(im.getbbox())


def icon(size, tile=TILE):
    art = cat()
    margin = 0.16 if size >= 48 else 0.06
    room = int(size * (1 - 2 * margin))
    scale = max(1, room // max(art.width, art.height))
    big = art.resize((art.width * scale, art.height * scale), Image.NEAREST)
    out = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    if tile:
        mask = Image.new('L', (size * 4, size * 4), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, size * 4 - 1, size * 4 - 1), radius=int(size * 4 * 0.22), fill=255)
        mask = mask.resize((size, size), Image.LANCZOS)
        out.paste(Image.new('RGBA', (size, size), tile), (0, 0), mask)
    out.alpha_composite(big, ((size - big.width) // 2, (size - big.height) // 2 + (size - big.height) // 10))
    return out


def main():
    if '--preview' in sys.argv:
        target = Path(sys.argv[sys.argv.index('--preview') + 1])
        sheet = Image.new('RGBA', (3 * 300, 2 * 300), '#FFFFFF')
        for row, bg in enumerate(('#F3F3F3', '#202020')):
            for col, tile in enumerate((TILE, '#FFF3DC', None)):
                cell = Image.new('RGBA', (300, 300), bg)
                cell.alpha_composite(icon(256, tile), (22, 22))
                sheet.paste(cell, (col * 300, row * 300))
        for k, s in enumerate((16, 24, 32, 48)):
            sheet.alpha_composite(icon(s), (10 + k * 60, 560 - s))
        sheet.save(target); return
    sizes = (16, 24, 32, 48, 64, 128, 256)
    icon(256).save(R / 'app_icon.ico', sizes=[(s, s) for s in sizes], append_images=[icon(s) for s in sizes[:-1]])
    icon(256).save(R / 'assets' / 'shared' / 'favicon.ico', sizes=[(s, s) for s in (16, 32, 48, 256)],
                   append_images=[icon(s) for s in (16, 32, 48)])
    icon(512).save(R / 'assets' / 'shared' / 'favicon-512.png')
    icon(180).save(R / 'assets' / 'shared' / 'apple-touch-icon.png')
    print('written')


if __name__ == '__main__':
    main()
