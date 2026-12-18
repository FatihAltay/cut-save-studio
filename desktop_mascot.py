"""The Modern window's cat: sleeps when idle, wakes for work, wanders around.

A borderless, transparent window owned by the main window, so it floats over
the interface, stays where it is when a page scrolls, follows the main window
and hides with it. Art: Pet Cats Pack by LuizMelo (CC0), see mascot_sprites.

Behaviour
- Idle: lies down and sleeps (Zzz). Now and then it wakes, stretches and
  wanders: walks or runs along the top edge of an interface element, jumps to
  another one, sits, licks itself, then lies down again.
- Work starts (mascot_activity): it gets up, stretches and watches the job with
  a thought bubble ("İndiriliyor… %45", a small progress bar). On long jobs it
  gets bored and licks itself or scratches, still showing the bubble.
- Work ends: meows ("Bitti!") or looks up at an error, then goes back to sleep.
- Drag it anywhere inside the window; it drops onto the element below.
  A click opens the job list; a right click picks one of the six cats,
  turns wandering on or off, or hides it (Settings shows it again).
"""
import json
import os
import random
import sys
import time
import tkinter as tk
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageTk

import mascot_activity
import mascot_sprites
from localization import Message, tr

KEY = '#FF00FE'          # transparent colour of the overlay window
FPS = 10
OUTLINE = (58, 38, 26, 255)
PAPER = (255, 248, 235, 255)
BAR = (232, 140, 42, 255)
TRACK = (226, 212, 190, 255)
SUPPORTED = sys.platform == 'win32'


# ---------------------------------------------------------------- settings
def _settings_file():
    from platform_compat import modern_preference_file
    return Path(modern_preference_file('mascot.json'))


def settings():
    data = {'enabled': True, 'cat': mascot_sprites.DEFAULT_COLOR, 'roam': True, 'home': None, 'sound': True}
    try:
        stored = json.loads(_settings_file().read_text(encoding='utf-8'))
        if isinstance(stored, dict):
            data.update({k: v for k, v in stored.items() if k in data})
    except (OSError, ValueError):
        pass
    if data['cat'] not in mascot_sprites.COLORS:
        data['cat'] = mascot_sprites.DEFAULT_COLOR
    return data


def save_settings(**values):
    data = settings(); data.update(values)
    path = _settings_file(); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding='utf-8')
    return data


# ---------------------------------------------------------------- sound
def meow_sounds():
    return sorted((mascot_sprites.folder() / 'sounds').glob('*.wav'))


def purr_sound(sleepy):
    path = mascot_sprites.folder() / 'sounds' / 'purr' / ('cat-purrsleepy-loop.wav' if sleepy else 'cat-purractive-loop.wav')
    return path if path.is_file() else None


def snore_sounds():
    return sorted((mascot_sprites.folder() / 'sounds' / 'snore').glob('*.wav'))


def play(path):
    """Play a WAV without waiting; returns the path or None."""
    if path is None or not SUPPORTED:
        return None
    try:
        import winsound
        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except Exception:
        return None
    return path


def stop_sound():
    if SUPPORTED:
        try:
            import winsound
            winsound.PlaySound(None, 0)
        except Exception:
            pass


def play_meow():
    """One of the real cat's meows (Kerzoven, CC0), without waiting for it to end."""
    sounds = meow_sounds()
    if not sounds or not SUPPORTED:
        return None
    path = random.choice(sounds)
    try:
        import winsound
        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except Exception:
        return None
    return path


# ---------------------------------------------------------------- drawing
_font_cache = {}


def _font(size):
    if size not in _font_cache:
        from runtime_paths import asset
        path = asset('assets') / 'preview-fonts' / 'SourceSans3-Bold.ttf'
        try:
            _font_cache[size] = ImageFont.truetype(str(path), size)
        except OSError:
            _font_cache[size] = ImageFont.load_default()
    return _font_cache[size]


def _pixel_box(draw, x0, y0, x1, y1, s, fill, outline):
    """A pixel-art rounded box: corners cut by one art pixel, outline one art pixel wide."""
    draw.rectangle((x0 + s, y0, x1 - s, y1), fill=outline)
    draw.rectangle((x0, y0 + s, x1, y1 - s), fill=outline)
    draw.rectangle((x0 + s, y0 + s, x1 - s, y1 - s), fill=fill)


def percent_text(progress):
    import localization
    n = int(round(progress * 100))
    return f'%{n}' if localization.language == 'tr' else f'{n}%'


def bubble(text, progress, s, max_width):
    """Thought bubble image (RGBA) with text and an optional progress bar; tail at the bottom."""
    font = _font(max(11, int(2.3 * s)))
    pad = 2 * s
    words = text if progress is None else f'{text} {percent_text(progress)}'
    tw = int(font.getlength(words)); th = font.size
    while tw > max_width - 2 * pad and len(words) > 4:
        words = words[:-2].rstrip() + '…'; tw = int(font.getlength(words))
    bar_h = s if progress is not None else 0
    w = tw + 2 * pad + 2 * s
    h = th + 2 * pad + (bar_h + s if bar_h else 0) + s
    tail = 3 * s
    img = Image.new('RGBA', (w, h + tail), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    _pixel_box(d, 0, 0, w - 1, h - 1, s, PAPER, OUTLINE)
    d.text((pad + s, pad - s // 2), words, font=font, fill=OUTLINE)
    if progress is not None:
        y = pad + th + s // 2
        x0, x1 = pad + s, w - pad - s
        d.rectangle((x0, y, x1, y + bar_h), fill=TRACK)
        d.rectangle((x0, y, x0 + int((x1 - x0) * progress), y + bar_h), fill=BAR)
    # Thought dots trailing down to the cat's head.
    cx = w // 2
    for (dx, dy, size) in ((0, s // 2, 2 * s), (s, 2 * s, s)):
        x0, y0 = cx + dx - size // 2, h + dy
        d.rectangle((x0 - s // 2, y0 - s // 2, x0 + size + s // 2 - 1, y0 + size + s // 2 - 1), fill=OUTLINE)
        d.rectangle((x0, y0, x0 + size - 1, y0 + size - 1), fill=PAPER)
    return img


def zzz(phase, s):
    """Three pixel 'z' letters rising from the sleeping cat."""
    glyph = ['11111', '00010', '00100', '01000', '11111']
    img = Image.new('RGBA', (14 * s, 16 * s), (0, 0, 0, 0))
    for i in range(3):
        t = (phase + i / 3) % 1
        size = 1 if t < 0.5 else 2 if t < 0.85 else 1
        x = int((2 + 7 * t + i) * s); y = int((12 - 11 * t) * s)
        if t > 0.92:
            continue
        px = size * s // 2 or 1
        for colour, grow in ((OUTLINE, px // 2 or 1), (PAPER, 0)):
            for r, row in enumerate(glyph):
                for c, bit in enumerate(row):
                    if bit == '1':
                        img.paste(colour, (x + c * px - grow, y + r * px - grow, x + c * px + px + grow, y + r * px + px + grow))
    return img


HEART = ['0110110', '1111111', '1111111', '0111110', '0011100', '0001000']
HEART_RED = (230, 72, 96, 255)


BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def hearts(phase, s):
    """Small pixel hearts floating up while the cat is petted.

    The overlay window only knows opaque and transparent pixels, so a heart
    cannot fade; it dissolves instead (pixel-art style, an ordered pattern
    takes away more and more of its pixels) and is gone before it reaches the
    top of its box, so no heart is ever cut off by an invisible edge.
    """
    W, H = 22, 20
    img = Image.new('RGBA', (W * s, H * s), (0, 0, 0, 0))
    px = max(1, s // 2)
    heart_w, heart_h = 7 * px + 2 * px, 6 * px + 2 * px
    for i in range(3):
        t = (phase + i / 3) % 1
        # Visible share of the heart: whole while low, dissolving from 45 % of its way up.
        keep = 1.0 if t < 0.45 else max(0.0, 1 - (t - 0.45) / 0.4)
        if keep <= 0:
            continue
        drift = (2 * s) * (1 if i % 2 else -1) * t          # a gentle sideways sway
        x = int(min(W * s - heart_w, max(0, (4 + 6 * i) * s + drift)))
        y = int((H - 7) * s - (H - 9) * s * t)
        cells = []
        for r, row in enumerate(HEART):
            for c, bit in enumerate(row):
                if bit == '1' and BAYER[r % 4][c % 4] < keep * 16:
                    cells.append((r, c))
        for colour, grow in ((OUTLINE, px), (HEART_RED, 0)):
            for r, c in cells:
                img.paste(colour, (x + px + c * px - grow, y + px + r * px - grow,
                                   x + px + c * px + px + grow, y + px + r * px + px + grow))
    return img


# ---------------------------------------------------------------- the cat
class Mascot:
    def __init__(self, app):
        self.app = app
        self.prefs = settings()
        self.top = tk.Toplevel(app)
        self.top._background_helper = True      # never blocks closing the app (window_lifecycle)
        self.top.withdraw()
        self.top.overrideredirect(True)
        self.top.configure(bg=KEY)
        try:
            self.top.attributes('-transparentcolor', KEY)
        except tk.TclError:
            pass
        self.top.transient(app)
        self.label = tk.Label(self.top, bd=0, highlightthickness=0, bg=KEY, cursor='hand2')
        self.label.pack()
        self.label.bind('<ButtonPress-1>', self.press)
        self.label.bind('<B1-Motion>', self.motion)
        self.label.bind('<ButtonRelease-1>', self.release)
        self.label.bind('<Button-3>', self.pet)
        self.label.bind('<Enter>', self.hover)
        self.label.bind('<Motion>', self.hover)
        self.label.bind('<Leave>', self.leave)
        self.hover_timer = None
        self.pet_until = 0
        self.next_snore = time.monotonic() + random.uniform(30, 70)
        self.photo = None
        self.scale = None
        self.anims = {}
        self.size = (0, 0)
        self.mode = 'sleep'
        self.frame = 0
        self.queue = []                 # scripted next modes while wandering
        self.facing = 1                 # 1 right, -1 left
        self.feet = None                # (x, y) in window client pixels
        self.target = None
        self.jump = None
        self.drag = None
        self.popup = None
        self.busy_kind = 'idle'
        self.busy_source = None
        self.activity = {'kind': 'idle', 'progress': None, 'jobs': []}
        self.result = None              # ('done'|'error', until)
        self.next_roam = time.monotonic() + random.uniform(25, 60)
        self.next_bored = None
        self.zphase = 0.0
        self.perch_cache = (0, [])
        self.last_drawn = None
        self.visible = False
        self.tick_count = 0
        self.top.after(600, self.tick)

    # -- geometry -------------------------------------------------------
    def dpi(self):
        try:
            return float(self.app._get_window_scaling())
        except Exception:
            return 1.0

    def ensure_frames(self):
        s = max(4, round(6 * self.dpi()))
        key = (s, self.prefs['cat'])
        if key != self.scale:
            self.scale = key
            self.anims, self.size = mascot_sprites.frames(self.prefs['cat'], s)
            self.last_drawn = None
        return s

    def client(self):
        app = self.app
        return app.winfo_rootx(), app.winfo_rooty(), app.winfo_width(), app.winfo_height()

    def clamp(self, x, y):
        _, _, w, h = self.client()
        fw, fh = self.size
        return max(fw // 2, min(w - fw // 2, x)), max(fh + 4, min(h - 2, y))

    def home(self):
        """Saved spot, else on top of the Download footer (above its progress bar and buttons)."""
        d = self.dpi()
        if self.prefs.get('home'):
            x, y = self.prefs['home']
            return self.clamp(int(x * d), int(y * d))
        try:
            footer = self.app.public_url_panel.footer
            if footer.winfo_viewable():
                self.provisional = False
                return self.clamp(footer.winfo_rootx() - self.app.winfo_rootx() + footer.winfo_width() - self.size[0],
                                  footer.winfo_rooty() - self.app.winfo_rooty())
        except Exception:
            pass
        self.provisional = True       # footer not shown yet: move there once it is
        _, _, w, h = self.client()
        return self.clamp(w - int(140 * d), h - int(10 * d))

    def perches(self):
        """Top edges of visible interface elements the cat can stand on: [(y, x0, x1)]."""
        now = time.monotonic()
        if now - self.perch_cache[0] < 1.0:
            return self.perch_cache[1]
        ax, ay, w, h = self.client()
        fw, fh = self.size
        found = {}
        names = ('CTkFrame', 'CTkButton', 'CTkProgressBar', 'CTkEntry', 'CTkOptionMenu',
                 'CTkSegmentedButton', 'CTkTextbox', 'CTkScrollableFrame')
        stack = list(self.app.winfo_children())
        while stack:
            widget = stack.pop()
            if widget is self.top:
                continue
            try:
                if not widget.winfo_ismapped():
                    continue
                stack.extend(widget.winfo_children())
                if type(widget).__name__ not in names:
                    continue
                x0 = widget.winfo_rootx() - ax; y = widget.winfo_rooty() - ay; ww = widget.winfo_width()
            except tk.TclError:
                continue
            if ww < fw * 1.4 or y < fh + 6 or y > h - 2:
                continue
            x0 = max(fw // 2, x0 + fw // 3); x1 = min(w - fw // 2, x0 + ww - fw // 3)
            if x1 - x0 < fw // 2:
                continue
            key = round(y / 4)
            lo, hi = found.get(key, (x0, x1))
            found[key] = (min(lo, x0), max(hi, x1))
        result = sorted(((k * 4, a, b) for k, (a, b) in found.items()), key=lambda p: p[0])
        result.append((h - 2, fw // 2, w - fw // 2))
        self.perch_cache = (now, result[-40:])
        return self.perch_cache[1]

    def perch_below(self, x, y):
        best = None
        for py, a, b in self.perches():
            if a <= x <= b and py >= y - 2 and (best is None or py < best):
                best = py
        return best if best is not None else self.client()[3] - 2

    def perch_of(self, x, y):
        for py, a, b in self.perches():
            if abs(py - y) <= 6 and a <= x <= b:
                return (py, a, b)
        return None

    # -- state ----------------------------------------------------------
    def set_mode(self, mode, queue=None):
        if mode in ('walk', 'run', 'jump', 'fall', 'drag'):
            self.at_home = False
        self.mode = mode; self.frame = 0
        if queue is not None:
            self.queue = list(queue)

    def advance(self):
        """One-shot animation finished: run the next scripted mode."""
        if self.queue:
            nxt = self.queue.pop(0)
            if callable(nxt):
                nxt()
            else:
                self.set_mode(nxt)
        else:
            self.set_mode('watch' if self.busy_kind != 'idle' else 'sleep')

    def wake(self, then):
        if self.mode in ('sleep', 'laydown'):
            self.set_mode('getup', ['stretch'] + list(then))
        else:
            self.queue = list(then)
            self.advance()

    def go_to_sleep(self):
        if self.mode not in ('sleep', 'laydown'):
            self.set_mode('laydown', ['sleep'])

    def roam_plan(self):
        """A short wander: a few moves with pauses, then back to sleep."""
        plan = []
        for _ in range(random.randint(1, 3)):
            plan.append(self.pick_move)
            plan.append(random.choice(['sit', 'sit', 'lick', 'idle']))
        plan.append(self.go_home)
        plan.append('laydown'); plan.append('sleep')
        return plan

    def go_home(self):
        """Back to the resting spot (walk on the same element, else jump), then continue the plan."""
        hx, hy = self.home()
        x, y = self.feet
        if abs(hy - y) <= 6:
            if abs(hx - x) < 8:
                self.at_home = True
                self.advance(); return
            self.target = (hx, False); self.facing = 1 if hx > x else -1
            self.set_mode('walk'); return
        self.start_jump(hx, hy)

    def pick_move(self):
        x, y = self.feet
        fw = self.size[0]
        here = self.perch_of(x, y) or (y, fw // 2, self.client()[2] - fw // 2)
        others = [p for p in self.perches() if abs(p[0] - y) > 10]
        if others and random.random() < 0.45:
            # Jump to another element within reach.
            reach = [p for p in others if abs(p[0] - y) < 260 * self.dpi()]
            if reach:
                py, a, b = random.choice(reach)
                tx = random.randint(int(a), int(max(a, b)))
                take_off = max(here[1], min(here[2], tx - self.facing * int(60 * self.dpi())))
                if abs(take_off - x) > 8:
                    self.target = (take_off, random.random() < 0.5)
                    self.facing = 1 if take_off > x else -1
                    self.set_mode('run' if self.target[1] else 'walk', [lambda: self.start_jump(tx, py)] + self.queue)
                else:
                    self.start_jump(tx, py)
                return
        a, b = here[1], here[2]
        tx = random.randint(int(a), int(max(a, b)))
        if abs(tx - x) < 20:
            self.advance(); return
        run = random.random() < 0.35
        self.target = (tx, run)
        self.facing = 1 if tx > x else -1
        self.set_mode('run' if run else 'walk')

    def start_jump(self, tx, ty):
        x, y = self.feet
        dist = abs(tx - x)
        height = max(36 * self.dpi(), 0.35 * dist) + max(0, y - ty)
        # Keep the whole arc inside the window: lower the jump until its top fits.
        limit = self.size[1] + 2
        def top(h):
            return min(y + (ty - y) * t - h * 4 * t * (1 - t) for t in [i / 50 for i in range(51)])
        while height > 1 and top(height) < limit:
            height *= 0.85
        duration = max(0.45, min(1.0, 0.35 + dist / (900 * self.dpi())))
        self.facing = 1 if tx >= x else -1
        self.jump = (time.monotonic(), duration, (x, y), (tx, ty), height)
        self.set_mode('jump')

    # -- tick -----------------------------------------------------------
    def tick(self):
        try:
            if not self.app.winfo_exists():
                return
        except tk.TclError:
            return
        try:
            self.step()
        except tk.TclError:
            return
        except Exception:
            import traceback; traceback.print_exc()
        self.top.after(1000 // FPS, self.tick)

    def step(self):
        self.tick_count += 1
        if not self.prefs.get('enabled', True) or not SUPPORTED:
            self.hide(); return
        try:
            shown = self.app.state() not in ('iconic', 'withdrawn') and self.app.winfo_viewable()
        except tk.TclError:
            shown = False
        if not shown:
            self.hide(); return
        self.ensure_frames()
        if self.feet is None:
            self.feet = self.home(); self.at_home = True
        elif (self.mode == 'sleep' and getattr(self, 'at_home', False) and not self.prefs.get('home')
              and self.tick_count % 5 == 0 and not self.drag):
            # Asleep on the footer: follow it when the page layout settles or the window resizes.
            self.feet = self.home()
        if self.tick_count % 3 == 0:
            self.poll()
        self.behave()
        self.render()

    def poll(self):
        act = mascot_activity.activity(self.app)
        kind = act['kind']
        if kind != 'idle':
            if self.busy_kind == 'idle':
                self.result = None
                self.next_bored = time.monotonic() + random.uniform(8, 14)
                if self.mode in ('walk', 'run', 'jump', 'fall'):
                    self.queue = ['watch']        # finish the move, then watch
                else:
                    self.wake(['watch'])
            self.busy_source = act.get('source') or self.busy_source
        elif self.busy_kind != 'idle':
            outcome = mascot_activity.outcome(self.app, self.busy_source)
            if outcome in ('done', 'error'):
                self.result = (outcome, time.monotonic() + 5)
                if self.mode not in ('walk', 'run', 'jump', 'fall'):
                    self.set_mode('meow' if outcome == 'done' else 'sad', [])
            else:
                self.set_mode('idle', [])
                self.result = (None, time.monotonic() + 2)
            self.next_roam = time.monotonic() + random.uniform(20, 50)
        self.busy_kind = kind
        self.activity = act

    def behave(self):
        now = time.monotonic()
        busy = self.busy_kind != 'idle'
        if self.mode in ('watch',) and busy and self.next_bored and now > self.next_bored:
            self.set_mode(random.choice(['licking-1', 'licking-2', 'itch']), ['watch'])
            self.next_bored = now + random.uniform(10, 18)
        if self.result and now > self.result[1] and self.mode in ('meow', 'sad', 'idle', 'watch') and not busy:
            self.result = None
            if self.prefs.get('roam', True) and random.random() < 0.6:
                self.queue = self.roam_plan(); self.advance()
            else:
                self.go_to_sleep()
        if self.mode == 'sleep' and not busy and self.prefs.get('roam', True) and now > self.next_roam and not self.drag:
            self.next_roam = now + random.uniform(45, 120)
            self.wake(self.roam_plan())
        if self.mode == 'watch' and not busy and not self.result:
            self.go_to_sleep()
        if self.mode in ('walk', 'run') and self.target:
            tx, _ = self.target
            x, y = self.feet
            speed = (7 if self.mode == 'run' else 3) * self.dpi() * 1.6
            if abs(tx - x) <= speed:
                self.feet = (tx, y); self.target = None
                self.advance() if self.queue else self.set_mode('sit' if not busy else 'watch')
            else:
                self.feet = (x + speed * (1 if tx > x else -1), y)
        if self.mode == 'jump' and self.jump:
            t0, dur, (x0, y0), (x1, y1), height = self.jump
            t = min(1.0, (now - t0) / dur)
            x = x0 + (x1 - x0) * t
            y = y0 + (y1 - y0) * t - height * 4 * t * (1 - t)
            self.feet = (x, y)
            if t >= 1:
                self.jump = None; self.feet = (x1, y1)
                self.advance() if self.queue else self.set_mode('watch' if busy else 'sit')
        if self.mode == 'fall':
            x, y = self.feet
            ground = self.perch_below(x, y)
            self.fall_speed = getattr(self, 'fall_speed', 0) + 4 * self.dpi()
            y = min(ground, y + self.fall_speed)
            self.feet = (x, y)
            if y >= ground:
                self.fall_speed = 0
                self.set_mode('watch' if busy else 'sit', [] if busy else ['idle', 'laydown', 'sleep'])
        if self.mode in ('sit', 'idle') and not busy and self.frame > (25 if self.mode == 'sit' else 30):
            self.advance()
        if self.mode in ('meow', 'sad') and self.frame > 40 and not self.result:
            self.go_to_sleep()
        if (self.mode == 'sleep' and not busy and now > self.next_snore and self.prefs.get('sound', True)
                and now > self.pet_until and self.app_active()):
            sounds = snore_sounds()
            if sounds:
                token = self.last_sound = play(random.choice(sounds))
            self.next_snore = now + random.uniform(60, 150)   # each snore clip is 6 s and plays to its end
        self.zphase = (self.zphase + 0.03) % 1

    # -- frames ---------------------------------------------------------
    def current(self):
        """(animation, frame index) for the current mode."""
        a = self.anims
        mode, f = self.mode, self.frame
        loops = {'sleep': ('sleeping1', None), 'watch': ('idle', None), 'idle': ('idle', None),
                 'walk': ('walk', None), 'run': ('run', None), 'sit': ('sitting', None),
                 'drag': ('sitting', None), 'meow': ('meow', None), 'sad': ('sitting', None),
                 'fall': ('run', 2), 'jump': ('run', None)}
        once = {'meow-once': 'meow', 'laydown': 'laying', 'getup': 'laying', 'stretch': 'stretching',
                'licking-1': 'licking-1', 'licking-2': 'licking-2', 'itch': 'itch', 'lick': 'licking-1'}
        if mode in loops:
            anim, fixed = loops[mode]
            n = len(a.get(anim, [None]))
            if mode == 'jump':
                t = 0 if not self.jump else min(1, (time.monotonic() - self.jump[0]) / self.jump[1])
                return anim, (2 if t < 0.5 else 5) % n
            return anim, fixed if fixed is not None else f % n
        anim = once.get(mode, 'sitting')
        if anim not in a:
            anim = 'licking-1'
        n = len(a[anim])
        repeats = 3 if mode in ('licking-1', 'licking-2', 'lick', 'itch') else 2 if mode == 'meow-once' else 1
        if f >= n * repeats:
            return None
        if mode == 'getup':
            return anim, n - 1 - f
        return anim, f % n

    def bubble_text(self):
        if self.result and self.result[0] == 'done':
            return tr(Message('Bitti!')), None
        if self.result and self.result[0] == 'error':
            return tr(Message('Bir sorun çıktı')), None
        if self.busy_kind == 'idle' or self.mode in ('walk', 'run', 'jump', 'fall', 'getup', 'stretch'):
            return None
        text = {'resolving': Message('Bağlantı çözümleniyor…'), 'downloading': Message('İndiriliyor…'),
                'converting': Message('İşleniyor…')}.get(self.busy_kind)
        return (tr(text), self.activity.get('progress')) if text else None

    def render(self):
        cur = self.current()
        if cur is None:
            self.advance(); cur = self.current() or ('sitting', 0)
        anim, idx = cur
        frames = self.anims.get(anim) or self.anims['sitting']
        cat = frames[idx % len(frames)][0 if self.facing > 0 else 1]
        s = self.scale[0]
        info = self.bubble_text()
        extra = None
        petted = time.monotonic() < self.pet_until
        if petted:
            extra = hearts(self.zphase * 1.6 % 1, s); info = None
        elif info:
            extra = bubble(info[0], info[1], s, max_width=int(230 * self.dpi()))
        elif self.mode == 'sleep':
            extra = zzz(self.zphase, s)
        key = (anim, idx, self.facing, info, (self.mode == 'sleep' or petted) and int(self.zphase * 20), petted, self.scale)
        fw, fh = self.size
        ew, eh = extra.size if extra is not None else (0, 0)
        width = max(fw, ew) + 2 * s
        height = fh + eh
        if key != self.last_drawn:
            canvas = Image.new('RGBA', (width, height), (0, 0, 0, 0))
            cx = (width - fw) // 2
            canvas.alpha_composite(cat, (cx, eh))
            if extra is not None:
                head = cx + (fw * 3 // 4 if self.facing > 0 else fw // 4)
                ex = max(0, min(width - ew, head - ew // 2 if (info or petted) else head - 3 * s))
                canvas.alpha_composite(extra, (ex, 0))
            if self.mode in ('meow', 'meow-once'):
                fx = mascot_sprites.meow_effect(s)
                vfx = fx[(self.frame // 2) % len(fx)]
                if self.facing < 0:
                    vfx = vfx.transpose(Image.FLIP_LEFT_RIGHT)
                vx = cx + fw - vfx.width if self.facing > 0 else cx
                canvas.alpha_composite(vfx, (max(0, min(width - vfx.width, vx)), max(0, eh + s)))
            # Pixel art and the bubble are opaque; anything else becomes the key colour.
            flat = Image.new('RGBA', canvas.size, KEY)
            alpha = canvas.getchannel('A').point(lambda v: 255 if v > 127 else 0)
            flat.paste(canvas, (0, 0), alpha)
            self.image = flat                # what the window shows (tests composite it)
            self.photo = ImageTk.PhotoImage(flat.convert('RGB'), master=self.top)
            self.label.configure(image=self.photo)
            self.last_drawn = key
        ax, ay, _, _ = self.client()
        x, y = self.feet
        gx = int(ax + x - width // 2); gy = int(ay + y - height)
        geometry = f'{width}x{height}+{gx}+{gy}'
        if geometry != getattr(self, '_geometry', None):
            self.top.geometry(geometry); self._geometry = geometry
        if not self.visible:
            self.top.deiconify(); self.top.lift(); self.visible = True
        self.frame += 1

    def app_active(self):
        """True when the user is looking at this app (its window, or the cat, has the focus)."""
        try:
            return self.app.focus_displayof() is not None or os.environ.get('SCS_MASCOT_TEST') == '1'
        except (tk.TclError, KeyError):
            return False

    def hide(self):
        if self.visible:
            self.top.withdraw(); self.visible = False
        self.close_popup()

    # -- mouse ----------------------------------------------------------
    def press(self, event):
        self.drag = (event.x_root, event.y_root, self.feet, False)
        self.cancel_hover()
        self.meow_now()            # pressing the cat makes it meow; holding and moving drags it

    def motion(self, event):
        if not self.drag:
            return
        x0, y0, (fx, fy), moved = self.drag
        dx, dy = event.x_root - x0, event.y_root - y0
        if not moved and abs(dx) + abs(dy) < 6:
            return
        if not moved:
            self.close_popup()
            self.queue = []; self.target = None; self.jump = None
        self.drag = (x0, y0, (fx, fy), True)
        self.mode = 'drag'
        self.feet = self.clamp(fx + dx, fy + dy)

    def release(self, event):
        if not self.drag:
            return
        moved = self.drag[3]; self.drag = None
        if not moved:
            return
        x, y = self.feet
        ground = self.perch_below(x, y)
        d = self.dpi()
        self.prefs = save_settings(home=[round(x / d), round(ground / d)])
        self.fall_speed = 0
        self.set_mode('fall', [])

    def meow_now(self):
        """Clicked: meow (animation and, unless muted, a real meow sound)."""
        if self.prefs.get('sound', True):
            self.last_sound = play_meow()
        after = ['watch'] if self.busy_kind != 'idle' else ['sit', 'laydown', 'sleep']
        self.target = None; self.jump = None
        self.pet_until = 0
        self.set_mode('meow-once', after)

    def pet(self, event=None):
        """Right click: the cat is petted, purrs and hearts float up (asleep it stays asleep)."""
        self.cancel_hover()
        asleep = self.mode in ('sleep', 'laydown')
        self.pet_until = time.monotonic() + 3.5
        if self.prefs.get('sound', True):
            self.last_sound = play(purr_sound(asleep))
            token = self.last_sound
            self.top.after(3600, lambda: stop_sound() if getattr(self, 'last_sound', None) == token else None)
        if asleep:
            if self.mode == 'laydown':
                self.set_mode('sleep', [])
            return
        self.target = None; self.jump = None
        then = ['watch'] if self.busy_kind != 'idle' else ['idle', 'laydown', 'sleep']
        self.set_mode('sit', then)

    def pointer_over(self, *windows):
        x, y = self.top.winfo_pointerxy()
        for w in windows:
            try:
                if w is not None and w.winfo_viewable():
                    wx, wy = w.winfo_rootx(), w.winfo_rooty()
                    if wx <= x < wx + w.winfo_width() and wy <= y < wy + w.winfo_height():
                        return True
            except tk.TclError:
                pass
        return False

    def hover(self, event):
        """Mouse resting on the cat for half a second opens the job list."""
        if self.drag or self.popup is not None:
            return
        here = (event.x_root, event.y_root)
        if getattr(self, 'hover_at', None) and abs(here[0] - self.hover_at[0]) + abs(here[1] - self.hover_at[1]) < 4 and self.hover_timer:
            return
        self.cancel_hover()
        self.hover_at = here
        self.hover_timer = self.top.after(500, self.hover_done)

    def hover_done(self):
        self.hover_timer = None
        # Moving the mouse restarts the timer (hover), so reaching here means it rested.
        if self.drag or self.popup is not None or not self.pointer_over(self.top):
            return
        self.open_popup()

    def cancel_hover(self):
        if self.hover_timer:
            try:
                self.top.after_cancel(self.hover_timer)
            except tk.TclError:
                pass
        self.hover_timer = None

    def leave(self, event=None):
        self.cancel_hover()
        self.top.after(350, self.maybe_close_popup)

    def maybe_close_popup(self):
        if self.popup is None or self.drag:
            return
        if getattr(self.popup, 'menu_open', False):
            return
        if not self.pointer_over(self.top, self.popup.win):
            self.close_popup()
        else:
            self.top.after(350, self.maybe_close_popup)

    def menu(self, event=None, at=None):
        """Cat options (opened from the job list's button)."""
        m = tk.Menu(self.top, tearoff=0)
        choice = tk.StringVar(value=self.prefs['cat'])
        for key, label in mascot_sprites.labels().items():
            m.add_radiobutton(label=tr(label), value=key, variable=choice, command=lambda k=key: self.set_cat(k))
        m.add_separator()
        roam = tk.BooleanVar(value=self.prefs.get('roam', True))
        m.add_checkbutton(label=tr(Message('Kendi kendine gezinsin')), variable=roam,
                          command=lambda: self.set_roam(roam.get()))
        sound = tk.BooleanVar(value=self.prefs.get('sound', True))
        m.add_checkbutton(label=tr(Message('Kedi sesleri')), variable=sound,
                          command=lambda: self.set_sound(sound.get()))
        m.add_command(label=tr(Message('Yerine dön')), command=self.reset_home)
        m.add_command(label=tr(Message('Kediyi gizle')), command=lambda: self.set_enabled(False))
        x, y = at or (event.x_root, event.y_root)
        try:
            m.tk_popup(x, y)
        finally:
            m.grab_release()

    def set_cat(self, key):
        self.prefs = save_settings(cat=key); self.last_drawn = None

    def set_roam(self, value):
        self.prefs = save_settings(roam=bool(value))

    def set_sound(self, value):
        self.prefs = save_settings(sound=bool(value))

    def set_enabled(self, value):
        self.prefs = save_settings(enabled=bool(value))
        if value:
            self.feet = None

    def reset_home(self):
        self.prefs = save_settings(home=None)
        self.feet = self.home(); self.set_mode('sit', ['laydown', 'sleep']); self.at_home = True

    # -- job list ---------------------------------------------------------
    def close_popup(self):
        if self.popup is not None:
            try:
                self.popup.destroy()
            except tk.TclError:
                pass
            self.popup = None

    def open_popup(self):
        if self.popup is not None:
            return
        from mascot_jobs import JobList
        self.popup = JobList(self, self.activity)
        self.top.after(350, self.maybe_close_popup)

    def toggle_popup(self):
        if self.popup is not None:
            self.close_popup()
        else:
            self.open_popup()


def install(app):
    """Start the cat on the Modern window (Windows: needs a transparent overlay window)."""
    if not SUPPORTED or getattr(app, 'mascot', None) is not None:
        return getattr(app, 'mascot', None)
    app.mascot = Mascot(app)
    return app.mascot
