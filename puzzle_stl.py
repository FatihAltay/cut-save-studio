"""3D-printable jigsaw puzzle (binary STL) matching ``puzzle.apply``'s cut lines.

The whole puzzle is written as one STL with every piece as its own closed
solid, laid out assembled with a small gap, so a printer makes all pieces in
one go ("print in place"). The photo itself is not printed: print it on
paper with the same cut lines and glue it on top, or just print the shape.

Sizes are in millimetres. Each piece outline is pulled inward by half the
chosen clearance, so neighbours never touch. Pure Python (struct + math);
nothing heavy at import time; Classic never imports this module.
"""
import math
import struct
from localization import LocalizedError

WIDTH_CHOICES = (100, 150, 200, 250, 300)          # long-edge size of the finished puzzle, mm
THICKNESS_CHOICES = (2, 3, 4, 5)                   # mm
CLEARANCE_CHOICES = (0.15, 0.2, 0.25, 0.3, 0.4)    # total gap between neighbours, mm
OPTION_KEYS = ('width_mm', 'thickness_mm', 'clearance_mm')
MIN_PIECE_MM = 10


def validate(width_mm=150, thickness_mm=3, clearance_mm=0.25):
    if width_mm not in WIDTH_CHOICES or thickness_mm not in THICKNESS_CHOICES or clearance_mm not in CLEARANCE_CHOICES:
        raise LocalizedError('3D baskı ayarları geçersiz.')


def _area(ring):
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1])) / 2


def _clean(ring, eps=1e-6):
    out = []
    for p in ring:
        if not out or math.dist(p, out[-1]) > eps:
            out.append(p)
    if len(out) > 1 and math.dist(out[0], out[-1]) <= eps:
        out.pop()
    return out


def _inset(ring, d):
    """Move every vertex inward by d along the averaged edge normal (small d, smooth outlines)."""
    if d <= 0:
        return list(ring)
    sign = 1 if _area(ring) > 0 else -1   # interior is on the left of each edge when the area is positive
    n = len(ring); out = []
    for i in range(n):
        (px, py), (x, y), (nx_, ny_) = ring[i - 1], ring[i], ring[(i + 1) % n]
        normals = []
        for ax, ay, bx, by in ((px, py, x, y), (x, y, nx_, ny_)):
            dx, dy = bx - ax, by - ay; length = math.hypot(dx, dy) or 1
            normals.append((-dy / length * sign, dx / length * sign))
        mx, my = normals[0][0] + normals[1][0], normals[0][1] + normals[1][1]
        m = math.hypot(mx, my)
        if m < 1e-9:
            mx, my, m = normals[1][0], normals[1][1], 1
        mx, my = mx / m, my / m
        cos_half = max(0.5, mx * normals[1][0] + my * normals[1][1])   # miter, limited to 2x
        out.append((x + mx * d / cos_half, y + my * d / cos_half))
    return out


def _triangulate(ring):
    """Ear clipping for a simple polygon; returns index triples in counter-clockwise order."""
    idx = list(range(len(ring)))
    if _area(ring) < 0:
        idx.reverse()

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def inside(p, a, b, c):
        return cross(a, b, p) >= 0 and cross(b, c, p) >= 0 and cross(c, a, p) >= 0

    triangles = []
    guard = 0
    while len(idx) > 3 and guard < 10 * len(ring) ** 2:
        guard += 1
        n = len(idx)
        for k in range(n):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % n]
            a, b, c = ring[i0], ring[i1], ring[i2]
            if cross(a, b, c) <= 1e-12:
                continue
            if any(inside(ring[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            triangles.append((i0, i1, i2)); del idx[k]
            break
        else:
            raise ValueError('puzzle_triangulation_failed')
    triangles.append(tuple(idx))
    return triangles


def _solid(ring, height):
    """Closed triangle list (each as three (x, y, z) points, outward winding) of an extruded outline."""
    if _area(ring) < 0:
        ring = ring[::-1]
    tris = []
    for i0, i1, i2 in _triangulate(ring):
        a, b, c = ring[i0], ring[i1], ring[i2]
        tris.append(((a[0], a[1], height), (b[0], b[1], height), (c[0], c[1], height)))   # top, up
        tris.append(((a[0], a[1], 0.0), (c[0], c[1], 0.0), (b[0], b[1], 0.0)))            # bottom, down
    n = len(ring)
    for i in range(n):
        (x0, y0), (x1, y1) = ring[i], ring[(i + 1) % n]
        tris.append(((x0, y0, 0.0), (x1, y1, 0.0), (x1, y1, height)))
        tris.append(((x0, y0, 0.0), (x1, y1, height), (x0, y0, height)))
    return tris


def pieces_mm(width_px, height_px, pieces=48, seed=1, width_mm=150, clearance_mm=0.25):
    """Inset outlines in millimetres (y up), keyed (row, col), and the puzzle size in mm."""
    import puzzle
    puzzle.validate(pieces, 'light', seed)
    scale = width_mm / max(width_px, height_px)
    cols, rows = puzzle.grid(width_px, height_px, pieces)
    smallest = min(width_px / cols, height_px / rows) * scale
    if smallest < MIN_PIECE_MM:
        raise LocalizedError('Parçalar 3D baskı için çok küçük ({0} mm); daha az parça ya da daha büyük boyut seçin.',
                             round(smallest, 1))
    result = {}
    for key, ring in puzzle.outlines(width_px, height_px, pieces, seed).items():
        mm = _clean([(x * scale, (height_px - y) * scale) for x, y in ring])
        result[key] = _inset(mm, clearance_mm / 2)
    return result, (width_px * scale, height_px * scale)


def save_stl(path, width_px, height_px, pieces=48, seed=1, width_mm=150, thickness_mm=3, clearance_mm=0.25):
    """Write the puzzle as a binary STL; never overwrites. Returns a summary dict."""
    validate(width_mm, thickness_mm, clearance_mm)
    outlines, (w_mm, h_mm) = pieces_mm(width_px, height_px, pieces, seed, width_mm, clearance_mm)
    triangles = []
    for ring in outlines.values():
        triangles.extend(_solid(ring, float(thickness_mm)))
    with open(path, 'xb') as out:
        out.write(b'Cut Save Studio jigsaw puzzle'.ljust(80, b' '))
        out.write(struct.pack('<I', len(triangles)))
        for a, b, c in triangles:
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            out.write(struct.pack('<12fH', nx / length, ny / length, nz / length, *a, *b, *c, 0))
    return {'path': str(path), 'pieces': len(outlines), 'triangles': len(triangles),
            'width_mm': round(w_mm, 1), 'height_mm': round(h_mm, 1), 'thickness_mm': thickness_mm}


def save_stl_copy(image_path, puzzle_options, stl_options, folder=None):
    """'<stem>_puzzle.stl' next to an image (or in folder) for the same puzzle; never overwrites."""
    from pathlib import Path
    from PIL import Image, ImageOps
    source = Path(image_path)
    with Image.open(source) as image:
        width, height = ImageOps.exif_transpose(image).size
    folder = Path(folder) if folder else source.parent
    target = folder / f'{source.stem}_puzzle.stl'; n = 1
    while target.exists():
        n += 1; target = folder / f'{source.stem}_puzzle_{n}.stl'
    options = {k: puzzle_options[k] for k in ('pieces', 'seed') if k in puzzle_options}
    return save_stl(target, width, height, **options, **stl_options)
