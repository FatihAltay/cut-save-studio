"""Animated GIF of the cat for the README and release notes (real frames only).

    python development/make_mascot_demo.py OUT.gif [tr|en]

Uses the same pieces as the app (mascot_sprites frames, desktop_mascot bubble,
Zzz and hearts) on a dark panel: asleep, wakes and stretches, watches a
download with its bubble, gets bored and licks itself, meows "done", is
petted, walks off.
"""
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R))

from PIL import Image, ImageDraw  # noqa: E402

import localization  # noqa: E402
import mascot_sprites  # noqa: E402
import desktop_mascot as dm  # noqa: E402
from localization import Message, tr  # noqa: E402

out = Path(sys.argv[1]); lang = sys.argv[2] if len(sys.argv) > 2 else 'tr'
localization.set_language(lang)
S = 5
anims, (fw, fh) = mascot_sprites.frames('cat-1', S)
W, H = 420, 230
BG, PANEL, LINE = (22, 22, 22), (32, 32, 32), (61, 61, 61)
floor = H - 46


def scene(cat, extra=None, x=150, facing=1, bar=None):
    img = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle((16, floor, W - 16, H - 14), fill=PANEL)            # the footer the cat sits on
    if bar is not None:
        d.rectangle((32, H - 26, W - 32, H - 23), fill=LINE)
        d.rectangle((32, H - 26, 32 + int((W - 64) * bar), H - 23), fill=(238, 238, 238))
    frame = cat[0 if facing > 0 else 1]
    img.paste(frame, (int(x), floor - fh), frame)
    if extra is not None:
        head = int(x) + (fw * 3 // 4 if facing > 0 else fw // 4)
        ex = max(4, min(W - extra.width - 4, head - extra.width // 2))
        img.paste(extra, (ex, max(4, floor - fh - extra.height)), extra)
    return img


frames, durations = [], []


def add(img, ms=100):
    frames.append(img); durations.append(ms)


for k in range(30):                                                  # asleep
    add(scene(anims['sleeping1'][0], dm.zzz(k / 30, S)))
lay = anims['laying']
for f in reversed(lay):                                              # wakes up
    add(scene(f))
for f in anims['stretching']:
    add(scene(f))
downloading = tr(Message('İndiriliyor…'))
for k in range(30):                                                  # watches the download
    p = k / 40
    add(scene(anims['idle'][k % len(anims['idle'])], dm.bubble(downloading, p, S, 260), bar=p))
for rep in range(3):                                                 # gets bored, licks itself
    for i, f in enumerate(anims['licking-1']):
        p = 0.75 + (rep * 5 + i) / 120
        add(scene(f, dm.bubble(downloading, p, S, 260), bar=p), 120)
done = tr(Message('Bitti!'))
fx = mascot_sprites.meow_effect(S)
for k in range(16):                                                  # meows: done
    img = scene(anims['meow'][k % len(anims['meow'])], dm.bubble(done, None, S, 260), bar=1.0)
    v = fx[(k // 2) % len(fx)]
    img.paste(v, (150 + fw - v.width, floor - fh + S), v)
    add(img)
for k in range(24):                                                  # petted: hearts
    add(scene(anims['sitting'][0], dm.hearts(k / 24 * 1.6 % 1, S)))
x = 150
for k in range(26):                                                  # walks off
    x += 6
    add(scene(anims['walk'][k % len(anims['walk'])], x=x))
for f in lay:                                                        # lies down again
    add(scene(f, x=x))
frames[0].save(out, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True, disposal=1)
print(out, len(frames), 'frames', round(out.stat().st_size / 1024), 'KB')
