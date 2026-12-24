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
    data = {'enabled': True, 'cat': mascot_sprites.DEFAULT_COLOR, 'roam': True, 'home': None, 'sound': True,
            'volume': 70}
    try:
        stored = json.loads(_settings_file().read_text(encoding='utf-8'))
        if isinstance(stored, dict):
            data.update({k: v for k, v in stored.items() if k in data})
    except (OSError, ValueError):
        pass
    if data['cat'] not in mascot_sprites.COLORS:
        data['cat'] = mascot_sprites.DEFAULT_COLOR
    try:
        data['volume'] = max(0, min(100, int(data['volume'])))
    except (TypeError, ValueError):
        data['volume'] = 70
    return data


def save_settings(**values):
    data = settings(); data.update(values)
    path = _settings_file(); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding='utf-8')
    return data


# ---------------------------------------------------------------- window owner
def own(window, app):
    """Make window owned by the app's main window (Windows), so it always stays
    above the app, hides with it and never floats over other programs. Tk's
    transient() does not do this for borderless (overrideredirect) windows:
    without it the cat went behind the main window whenever that was clicked."""
    if not SUPPORTED:
        return False
    try:
        import ctypes
        user = ctypes.windll.user32
        user.GetWindow.restype = ctypes.c_void_p
        child = user.GetAncestor(window.winfo_id(), 2)
        owner = user.GetAncestor(app.winfo_id(), 2)
        if not child or not owner:
            return False
        if user.GetWindow(child, 4) != owner:            # GW_OWNER
            user.SetWindowLongPtrW(child, -8, owner)       # GWLP_HWNDPARENT sets the owner
            # HWND_TOP, no move/size/activation: above the main window at once.
            user.SetWindowPos(child, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
        return user.GetWindow(child, 4) == owner
    except Exception:
        return False


# ---------------------------------------------------------------- diagnostics
def log(message):
    """A small text log (mascot.log next to the settings) to see what the cat did on a real desktop."""
    try:
        from platform_compat import modern_preference_file
        path = Path(modern_preference_file('mascot.log'))
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_file() and path.stat().st_size > 256 * 1024:
            path.write_text('', encoding='utf-8')
        with path.open('a', encoding='utf-8') as fh:
            fh.write(time.strftime('%Y-%m-%d %H:%M:%S ') + message + '\n')
    except OSError:
        pass


# ---------------------------------------------------------------- sound
def meow_sounds():
    return sorted((mascot_sprites.folder() / 'sounds').glob('*.wav'))


def purr_sound(sleepy):
    path = mascot_sprites.folder() / 'sounds' / 'purr' / ('cat-purrsleepy-loop.wav' if sleepy else 'cat-purractive-loop.wav')
    return path if path.is_file() else None


def snore_sounds():
    return sorted((mascot_sprites.folder() / 'sounds' / 'snore').glob('*.wav'))


def at_volume(path, volume):
    """The sound at volume % (0-100): a scaled copy, made once and cached.
    Windows' simple player has no volume control, so the samples are scaled."""
    if path is None or volume >= 100:
        return path
    try:
        import array, wave
        from platform_compat import user_directory
        folder = Path(user_directory('cache')) / 'mascot-sounds' / f'v{volume}'
        out = folder / Path(path).relative_to(mascot_sprites.folder() / 'sounds')
        if out.is_file() and out.stat().st_mtime >= Path(path).stat().st_mtime:
            return out
        with wave.open(str(path)) as src:
            params = src.getparams()
            samples = array.array('h', src.readframes(src.getnframes()))
        factor = (volume / 100.0) ** 2          # loudness follows the square of the slider, as ears do
        samples = array.array('h', (int(v * factor) for v in samples))
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix('.tmp')
        with wave.open(str(tmp), 'wb') as dst:
            dst.setparams(params)
            dst.writeframes(samples.tobytes())
        os.replace(tmp, out)
        return out
    except Exception:
        return path


def play(path):
    """Play a WAV without waiting; returns the path or None."""
    if path is None or not SUPPORTED:
        return None
    try:
        volume = settings().get('volume', 70)
    except Exception:
        volume = 70
    if volume <= 0:
        return None
    path = at_volume(path, volume)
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
    return play(random.choice(sounds))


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
def control_types():
    import customtkinter as ctk
    return (ctk.CTkButton, ctk.CTkOptionMenu, ctk.CTkEntry, ctk.CTkComboBox, ctk.CTkCheckBox,
            ctk.CTkSegmentedButton, ctk.CTkSwitch, ctk.CTkSlider, ctk.CTkTextbox, ctk.CTkRadioButton)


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
        self.anchor = None
        self.jump_target = None
        self.owned = False
        # The window moved or resized: follow at once (also while Windows drags it).
        app.bind('<Configure>', self.app_moved, add='+')
        log(f'start cat={self.prefs.get("cat")} enabled={self.prefs.get("enabled")} home={self.prefs.get("home")}')
        self.top.after(600, self.tick)
        self.top.after(700, self.ride_tick)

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

    def band(self, widget):
        """Vertical range (window client pixels) where widget is really visible:
        scrolled pages clip it to their canvas."""
        ay = self.app.winfo_rooty()
        top, bottom = 0, self.app.winfo_height()
        w = widget
        while w is not None and w is not self.app:
            try:
                if w.winfo_class() == 'Canvas':
                    y = w.winfo_rooty() - ay
                    top, bottom = max(top, y), min(bottom, y + w.winfo_height())
            except tk.TclError:
                break
            w = getattr(w, 'master', None)
        return top, bottom

    def perches(self, fresh=False):
        """Top edges of visible interface elements the cat can stand on: [(y, x0, x1, widget)]."""
        now = time.monotonic()
        if not fresh and now - self.perch_cache[0] < 0.25:
            return self.perch_cache[1]
        ax, ay, w, h = self.client()
        fw, fh = self.size
        result = []
        stack = list(self.app.winfo_children())
        while stack:
            widget = stack.pop()
            if widget is self.top or (self.popup is not None and widget is self.popup.win):
                continue
            try:
                if not widget.winfo_ismapped():
                    continue
                stack.extend(widget.winfo_children())
                if type(widget).__name__ == 'Canvas':
                    result.extend(self.canvas_cards(widget, ax, ay, w, h))
                    continue
                if not self.is_card(widget):
                    continue
                x0 = widget.winfo_rootx() - ax; y = widget.winfo_rooty() - ay; ww = widget.winfo_width()
            except tk.TclError:
                continue
            if ww < fw * 0.6 or y < fh * 0.5 + 6 or y > h - 2:
                continue
            top, bottom = self.band(widget)
            if y < top + 20 or y > bottom:
                continue                                   # scrolled out of sight
            # Feet anywhere the sitting/lying cat's body still rests on the card.
            a = max(fw // 4, x0 + fw // 5); b = min(w - fw // 4, x0 + ww - fw // 5)
            if b < a:
                a = b = x0 + ww // 2
            result.append((y, a, b, widget))
            # Inside the card: its floor, when the sitting cat fits (owner: "on cards and in them").
            try:
                hh = widget.winfo_height()
            except tk.TclError:
                hh = 0
            import customtkinter
            if isinstance(widget, customtkinter.CTkFrame) and hh >= self.sit_height() + 10:
                floor = y + hh - 4
                if floor <= h - 2 and floor >= top + 20 and floor <= bottom:
                    result.append((floor, a, b, widget))
        result.sort(key=lambda p: p[0])
        result = result[-300:] + [(h - 2, fw // 2, w - fw // 2, None)]
        self.perch_cache = (now, result)
        return result

    def controls(self):
        """Rectangles (window client pixels) of visible buttons, menus and entry fields."""
        now = time.monotonic()
        cache = getattr(self, 'controls_cache', (0, []))
        if now - cache[0] < 0.5:
            return cache[1]
        ax, ay = self.app.winfo_rootx(), self.app.winfo_rooty()
        rects = []
        names = ('CTkButton', 'CTkOptionMenu', 'CTkEntry', 'CTkComboBox', 'CTkCheckBox', 'CTkSegmentedButton',
                 'CTkSwitch', 'CTkSlider', 'CTkTextbox')
        stack = list(self.app.winfo_children())
        while stack:
            widget = stack.pop()
            if widget is self.top or (self.popup is not None and widget is self.popup.win):
                continue
            try:
                if not widget.winfo_ismapped():
                    continue
                stack.extend(widget.winfo_children())
                if type(widget).__name__ in names or isinstance(widget, control_types()):
                    x, y = widget.winfo_rootx() - ax, widget.winfo_rooty() - ay
                    rects.append((x, y, x + widget.winfo_width(), y + widget.winfo_height()))
                elif type(widget).__name__ == 'Canvas':
                    rects.extend(self.canvas_marks(widget, ax, ay))
            except tk.TclError:
                continue
        self.controls_cache = (now, rects)
        return rects

    def sit_height(self):
        l, t, r, b = self.pose_box('sitting')
        return b - t

    REST_ANIMS = ('sitting', 'idle', 'sleeping1', 'laying', 'stretching', 'licking-1', 'licking-2', 'itch', 'meow')

    def pose_box(self, anim='sitting'):
        """The cat's opaque pixels in its frame box for a pose: (left, top, right, bottom)."""
        cache = getattr(self, 'pose_cache', {})
        key = (anim, self.scale)
        if key not in cache:
            # 'rest': everything the cat does where it stays (sits, licks, stretches, lies down, sleeps).
            names = self.REST_ANIMS if anim == 'rest' else (anim,)
            boxes = []
            for name in names:
                frames = self.anims.get(name) or ([] if anim == 'rest' else self.anims.get('sitting')) or []
                boxes.extend(b for b in (frame[0].getbbox() for frame in frames) if b)   # every frame
            if boxes:
                box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
            else:
                box = None
            cache[key] = box or (0, 0) + tuple(self.size)
            self.pose_cache = cache
        return cache[key]

    def covers(self, x, y, anim='sitting', text=False):
        """How many controls the cat's body would cover standing at (x, y) in that pose."""
        fw, fh = self.size
        l, t, r, b = self.pose_box(anim)
        if self.facing < 0:
            l, r = fw - r, fw - l
        x0, x1, y0, y1 = x - fw / 2 + l, x - fw / 2 + r, y - fh + t, y - 3
        rects = self.controls() + (self.texts() if text else [])
        return sum(1 for a, b, c, d in rects if a < x1 and c > x0 and b < y1 and d > y0)

    def texts(self):
        """Rectangles of visible label text (the text itself, not the stretched label)."""
        now = time.monotonic()
        cache = getattr(self, 'texts_cache', (0, []))
        if now - cache[0] < 0.5:
            return cache[1]
        ax, ay = self.app.winfo_rootx(), self.app.winfo_rooty()
        rects = []
        stack = list(self.app.winfo_children())
        while stack:
            widget = stack.pop()
            if widget is self.top or (self.popup is not None and widget is self.popup.win):
                continue
            try:
                if not widget.winfo_ismapped():
                    continue
                stack.extend(widget.winfo_children())
                inner = getattr(widget, '_label', None) if type(widget).__name__ == 'CTkLabel' else None
                if inner is not None and str(widget.cget('text')).strip():
                    x, y = inner.winfo_rootx() - ax, inner.winfo_rooty() - ay
                    w = min(inner.winfo_width(), inner.winfo_reqwidth())
                    if inner.cget('anchor') in ('e', 'ne', 'se'):
                        x += inner.winfo_width() - w
                    elif inner.cget('anchor') == 'center':
                        x += (inner.winfo_width() - w) // 2
                    rects.append((x, y, x + w, y + inner.winfo_height()))
            except (tk.TclError, ValueError):
                continue
        self.texts_cache = (now, rects)
        return rects

    def free_spot(self, a, b, y, prefer, anim=None):
        """An x on [a, b] where the cat covers no control, nearest to prefer (or None).
        A spot that also leaves the text readable comes first."""
        step = max(6, self.size[0] // 10)
        xs = sorted(range(int(a), int(b) + 1, step), key=lambda v: abs(v - prefer))
        # By default the spot must suit sitting and lying down: the cat sits, then sleeps there.
        poses = (anim,) if anim else ('rest',)
        fw, fh = self.size
        boxes = []
        for pose in poses:
            l, t, r, _ = self.pose_box(pose)
            if self.facing < 0:
                l, r = fw - r, fw - l
            boxes.append((l - fw / 2, r - fw / 2, y - fh + t, y - 3))
        controls = self.controls()
        # Only rectangles at the cat's height matter.
        top = min(bx[2] for bx in boxes)
        controls = [c for c in controls if c[1] < y - 3 and c[3] > top]
        texts = [c for c in self.texts() if c[1] < y - 3 and c[3] > top]
        def clear(x, rects):
            for l, r, y0, y1 in boxes:
                x0, x1 = x + l, x + r
                for a1, b1, c1, d1 in rects:
                    if a1 < x1 and c1 > x0 and b1 < y1 and d1 > y0:
                        return False
            return True
        for rects in (controls + texts, controls):
            for x in xs:
                if clear(x, rects):
                    return x
        return None

    CARD_TYPES = ('CTkButton', 'CTkOptionMenu', 'CTkEntry', 'CTkComboBox', 'CTkSegmentedButton', 'CTkTextbox')

    def colour(self, widget, key):
        try:
            value = widget.cget(key)
        except (tk.TclError, ValueError, AttributeError):
            return None
        if isinstance(value, (tuple, list)):
            try:
                value = widget._apply_appearance_mode(value)
            except Exception:
                value = value[-1]
        return None if value in (None, '', 'transparent') else str(value).lower()

    def backdrop(self, widget):
        """The colour visible behind widget: the nearest ancestor that paints a background."""
        w = getattr(widget, 'master', None)
        while w is not None:
            colour = self.colour(w, 'fg_color') if type(w).__module__.startswith('customtkinter') or hasattr(w, '_fg_color') else None
            if colour is None:
                try:
                    colour = str(w.cget('bg')).lower() if not hasattr(w, '_fg_color') else None
                except (tk.TclError, ValueError):
                    colour = None
            if colour:
                return colour
            w = getattr(w, 'master', None)
        return None

    def canvas_cards(self, canvas, ax, ay, w, h):
        """Filled shapes drawn on a large plain canvas (the Supported sites tiles) are cards too."""
        fw, fh = self.size
        try:
            cw, ch = canvas.winfo_width(), canvas.winfo_height()
            if cw < 300 or ch < 150:
                return []
            bg = str(canvas.cget('bg')).lower()
            cx0 = canvas.winfo_rootx() - ax - canvas.canvasx(0)
            cy0 = canvas.winfo_rooty() - ay - canvas.canvasy(0)
            top, bottom = self.band(canvas)
            out = []
            for item in canvas.find_all()[:400]:
                if canvas.type(item) not in ('polygon', 'rectangle'):
                    continue
                fill = str(canvas.itemcget(item, 'fill')).lower()
                if not fill or fill == bg:
                    continue
                x1, y1, x2, y2 = canvas.bbox(item)
                if x2 - x1 < fw * 0.5 or y2 - y1 < 24:
                    continue
                y = int(cy0 + y1 + 1)
                if y < top + 20 or y > bottom or y < fh * 0.5 + 6 or y > h - 2:
                    continue
                a = max(fw // 4, int(cx0 + x1 + fw // 5)); b = min(w - fw // 4, int(cx0 + x2 - fw // 5))
                if b < a:
                    a = b = int(cx0 + (x1 + x2) / 2)
                out.append((y, a, b, canvas))
                # Inside the tile too: its floor, when the sitting cat fits (owner: anywhere on or in them).
                floor = int(cy0 + y2 - 4)
                if y2 - y1 >= self.sit_height() + 10 and top + 20 <= floor <= bottom and floor <= h - 2:
                    out.append((floor, a, b, canvas))
            return out[:240]
        except (tk.TclError, TypeError, ValueError):
            return []

    def canvas_marks(self, canvas, ax, ay):
        """Text and pictures drawn on a large canvas (the Supported sites list of names):
        the cat keeps clear of them like of controls. Names and logos inside a tile are
        not counted: the cat may sit anywhere on or in the tiles (owner, 19 Dec 2026)."""
        try:
            cw, ch = canvas.winfo_width(), canvas.winfo_height()
            if cw < 300 or ch < 150:
                return []
            cx0 = canvas.winfo_rootx() - ax - canvas.canvasx(0)
            cy0 = canvas.winfo_rooty() - ay - canvas.canvasy(0)
            vy0, vy1 = canvas.canvasy(0), canvas.canvasy(ch)
            bg = str(canvas.cget('bg')).lower()
            items = canvas.find_all()[:1500]
            tiles = []
            for item in items:
                if canvas.type(item) in ('polygon', 'rectangle'):
                    fill = str(canvas.itemcget(item, 'fill')).lower()
                    box = canvas.bbox(item)
                    if fill and fill != bg and box and box[3] - box[1] >= 24:
                        tiles.append(box)
            out = []
            for item in items:
                if canvas.type(item) not in ('text', 'image') or canvas.itemcget(item, 'state') == 'hidden':
                    continue
                box = canvas.bbox(item)
                if not box or box[3] < vy0 or box[1] > vy1:
                    continue
                mx, my = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                if any(t[0] <= mx <= t[2] and t[1] <= my <= t[3] for t in tiles):
                    continue
                x1, y1, x2, y2 = box
                out.append((int(cx0 + x1), int(cy0 + y1), int(cx0 + x2), int(cy0 + y2)))
            return out
        except (tk.TclError, TypeError, ValueError):
            return []

    def is_card(self, widget):
        """A surface you can see: a button, menu or field, or a filled or outlined frame.
        Invisible layout frames (the page's own colour, no border) are not cards, nor
        are whole pages and the left rail."""
        kind = type(widget).__name__
        if kind in self.CARD_TYPES:
            return True
        import customtkinter
        if isinstance(widget, (customtkinter.CTkButton, customtkinter.CTkOptionMenu, customtkinter.CTkEntry)):
            return True                                   # subclasses of buttons, menus and fields
        if isinstance(widget, customtkinter.CTkLabel):
            # A filled label is a surface too (the Convert tab's drop zone); plain text is not.
            fill = self.colour(widget, 'fg_color')
            try:
                big = widget.winfo_width() >= 120 and widget.winfo_height() >= 40
            except tk.TclError:
                big = False
            return big and fill is not None and fill != self.backdrop(widget)
        if not isinstance(widget, customtkinter.CTkFrame):
            return False                                  # (the app's footers, drop zones and panels subclass CTkFrame)
        try:
            w, h = widget.winfo_width(), widget.winfo_height()
            aw, ah = self.app.winfo_width(), self.app.winfo_height()
            if h > ah * 0.55 or (w < 90 and h > ah * 0.3) or h < 18:
                return False
            if widget is getattr(self.app, 'nav_frame', None):
                return False
            border = int(widget.cget('border_width') or 0)
        except (tk.TclError, ValueError):
            return False
        fill = self.colour(widget, 'fg_color')
        if fill is None:
            return border > 0
        return border > 0 or fill != self.backdrop(widget)

    # -- riding on the element below ---------------------------------------
    def attach(self):
        """Remember the element under the cat's feet, so the cat moves with it when the page scrolls."""
        x, y = self.feet
        best = None
        for py, a, b, widget in self.perches(fresh=True):
            if abs(py - y) <= 5 and a - 4 <= x <= b + 4 and widget is not None:
                # The widest element is the container; small children inside it get
                # re-packed by the layout passes and would make the cat fall.
                if best is None or (b - a) > (best[2] - best[1]):
                    best = (py, a, b, widget)
        if best is None:
            self.anchor = None; return
        wx = best[3].winfo_rootx() - self.app.winfo_rootx()
        wy = best[3].winfo_rooty() - self.app.winfo_rooty()
        self.anchor = (best[3], x - wx, wx, best[0] - wy)

    def ride(self):
        """Follow the anchored element (page scrolled or relaid out); hop to a visible one when it leaves."""
        anchor = getattr(self, 'anchor', None)
        if self.mode in ('jump', 'fall', 'drag') or self.feet is None or time.monotonic() - getattr(self, 'tab_pending', 0) < 4:
            return
        if anchor is None:
            # Not held by anything (a drawn tile that was redrawn, a card that went away):
            # find what is underfoot again, or drop onto the card below.
            now = time.monotonic()
            if self.mode not in ('walk', 'run') and now - getattr(self, 'loose_at', 0) > 0.5:
                self.loose_at = now
                x, y = self.feet
                if y < self.client()[3] - 4:
                    self.attach()
                    if getattr(self, 'anchor', None) is None and self.perch_of(x, y) is None:
                        self.fall_speed = 0
                        self.set_mode('fall', [self.mode] + self.queue)
                elif self.mode in ('sit', 'idle', 'sleep', 'watch', 'laydown') and now - getattr(self, 'floor_at', 0) > 2.0:
                    # On the window floor however it got there (tab with no free card yet,
                    # a page that scrolled away): up onto a card as soon as one has room.
                    self.floor_at = now
                    if not self.up_to_card(x, y, self.mode == 'watch') and self.covers(x, y, 'rest', text=True):
                        # No card has room: at least move along the floor off the text and controls.
                        fw = self.size[0]
                        tx = self.free_spot(fw // 2, self.client()[2] - fw // 2, y, x)
                        if tx is not None and abs(tx - x) > 4:
                            run = abs(tx - x) > 120 * self.dpi()
                            self.target = (tx, run); self.facing = 1 if tx > x else -1
                            self.set_mode('run' if run else 'walk', [self.mode] + self.queue)
            return
        widget, dx, last_wx, dy = anchor if len(anchor) == 4 else (*anchor, 0)
        try:
            if not widget.winfo_ismapped():
                raise tk.TclError
            wx = widget.winfo_rootx() - self.app.winfo_rootx()
            wy = widget.winfo_rooty() - self.app.winfo_rooty()
        except tk.TclError:
            # Layout passes unmap and re-pack elements for a moment: wait a little first.
            lost = getattr(self, 'anchor_lost_at', None)
            now = time.monotonic()
            if lost is None:
                self.anchor_lost_at = now; return
            if now - lost < 0.4:
                return
            self.anchor_lost_at = None
            # Really gone (tab switched, removed): another element at the same spot? Then stay.
            self.attach()
            if self.anchor is None and self.perch_of(*self.feet) is None:
                self.fall_speed = 0; self.queue = [self.mode] + self.queue if self.mode not in ('walk', 'run') else self.queue
                self.set_mode('fall', self.queue)
            return
        self.anchor_lost_at = None
        x, y = self.feet
        if self.mode in ('walk', 'run'):
            x += wx - last_wx                               # keep walking on it
        else:
            x = wx + dx
        self.anchor = (widget, x - wx, wx, dy)
        wy += dy                                            # top edge (0) or the card's inner floor
        if abs(wy - y) > 0.5 or abs(x - self.feet[0]) > 0.5:
            self.feet = (x, wy)
        top, bottom = self.band(widget)
        if wy < top + 12 or wy > bottom - 2:
            self.hop(widget, wy, top, bottom); return
        # Pages reflow (Convert goes from one column to two as it opens; the Supported sites
        # grid redraws on resize): the card under the cat may have shrunk or moved away.
        # Checked twice a second; missing twice in a row, it drops onto the card below.
        now = time.monotonic()
        if self.mode not in ('walk', 'run') and now - getattr(self, 'underfoot_at', 0) > 0.5:
            self.underfoot_at = now
            spot = self.perch_of(x, wy)
            if spot is None:
                self.underfoot_misses = getattr(self, 'underfoot_misses', 0) + 1
                if self.underfoot_misses >= 2:
                    self.underfoot_misses = 0
                    self.anchor = None; self.fall_speed = 0
                    self.queue = [self.mode] + self.queue
                    self.set_mode('fall', self.queue)
            elif self.mode in ('sit', 'idle', 'sleep', 'watch', 'lick', 'licking-1', 'licking-2', 'itch')                     and self.covers(x, wy, 'rest'):
                # The page moved a control in front of the cat: walk to a free spot on this card,
                # or drop to the next one when the card has none.
                self.blocked_checks = getattr(self, 'blocked_checks', 0) + 1
                if self.blocked_checks >= 2:
                    self.blocked_checks = 0; self.underfoot_misses = 0
                    tx = self.free_spot(spot[1], spot[2], wy, x)
                    if tx is not None and abs(tx - x) > 4:
                        self.target = (tx, False); self.facing = 1 if tx > x else -1
                        self.set_mode('walk', [self.mode] + self.queue)
                    elif tx is None:
                        self.anchor = None; self.fall_speed = 0; self.feet = (x, wy + 3)
                        self.set_mode('fall', [self.mode] + self.queue)
            else:
                self.underfoot_misses = 0; self.blocked_checks = 0

    def hop(self, leaving, wy, top, bottom):
        """The element is scrolling out of sight: step onto the next visible one.

        Leaving at the top (page scrolled down) the cat steps down onto the
        nearest element below it; leaving at the bottom it steps up onto the
        nearest one above. Elements hugging the edge it is leaving, and the
        window floor, are only used when nothing else is in reach; so the cat
        goes down or up the page panel by panel instead of flying to the top
        or the bottom of the window."""
        x, y = self.feet
        fh = self.size[1]
        going_up = wy < top + 20
        here = [p for p in self.perches(fresh=True) if p[3] is not leaving and p[3] is not None
                and top + 40 <= p[0] <= bottom - 8]             # clear of both edges: no immediate re-hop
        if going_up:
            steps = [p for p in here if p[0] > y + 4]
        else:
            steps = [p for p in here if p[0] < y - 4]
        def cost(p):
            py, a, b, _ = p
            tx = min(max(x, a), b)
            return abs(py - y) + 0.5 * abs(tx - x)
        pool = steps or here or [p for p in self.perches() if p[3] is None]
        free = [p for p in pool if self.free_spot(p[1], p[2], p[0], x) is not None]
        if free:
            py, a, b, widget = min(free, key=cost)
        else:                                               # nothing free in reach: cover as little as possible
            py, a, b, widget = min(pool, key=lambda p: (self.covers(min(max(x, p[1]), p[2]), p[0], 'rest'), cost(p)))
        tx = self.free_spot(a, b, py, x)
        if tx is None:
            tx = min(max(x, a), b)
        self.queue = [self.mode] + self.queue if self.mode not in ('walk', 'run', 'getup', 'stretch') else self.queue
        self.start_jump(tx, py, widget)

    def up_to_card(self, x, y, busy):
        """On the window floor (no card under it): jump onto the nearest card with room."""
        best = None
        for py, a, b, widget in self.perches():
            if widget is None or py >= y - 4:
                continue
            tx = self.free_spot(a, b, py, x)
            if tx is None:
                continue
            cost = abs(tx - x) + (y - py) * 0.5
            if best is None or cost < best[0]:
                best = (cost, tx, py, widget)
        if best is None:
            return False
        self.queue = [] if busy else ['sit', 'laydown', 'sleep']
        self.start_jump(best[1], best[2], best[3])
        return True

    def perch_below(self, x, y):
        best = None
        for py, a, b, _ in self.perches():
            if a <= x <= b and py >= y - 2 and (best is None or py < best):
                best = py
        return best if best is not None else self.client()[3] - 2

    def perch_of(self, x, y):
        for py, a, b, _ in self.perches():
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
        plan.append('laydown'); plan.append('sleep')     # on whatever card it ended on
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
        others = [p[:3] for p in self.perches() if abs(p[0] - y) > 10]
        if others and random.random() < 0.45:
            # Jump to another element within reach.
            reach = [p for p in others if abs(p[0] - y) < 260 * self.dpi()]
            if reach:
                random.shuffle(reach)
                spot = None
                for py, a, b in reach:                        # only cards with room that covers no button
                    tx = self.free_spot(a, b, py, random.randint(int(a), int(max(a, b))))
                    if tx is not None:
                        spot = (py, tx); break
                if spot is None:
                    self.advance(); return
                py, tx = spot
                take_off = max(here[1], min(here[2], tx - self.facing * int(60 * self.dpi())))
                if abs(take_off - x) > 8:
                    self.target = (take_off, random.random() < 0.5)
                    self.facing = 1 if take_off > x else -1
                    self.set_mode('run' if self.target[1] else 'walk', [lambda: self.start_jump(tx, py)] + self.queue)
                else:
                    self.start_jump(tx, py)
                return
        a, b = here[1], here[2]
        tx = self.free_spot(a, b, y, random.randint(int(a), int(max(a, b))))
        if tx is None or abs(tx - x) < 20:
            self.advance(); return
        run = random.random() < 0.35
        self.target = (tx, run)
        self.facing = 1 if tx > x else -1
        self.set_mode('run' if run else 'walk')

    def start_jump(self, tx, ty, widget=None):
        x, y = self.feet
        if widget is None:
            for py, a, b, wdg in self.perches():
                if abs(py - ty) <= 4 and a - 4 <= tx <= b + 4 and wdg is not None:
                    widget = wdg; break
        try:
            self.jump_target = (widget, tx - (widget.winfo_rootx() - self.app.winfo_rootx())) if widget is not None else None
        except tk.TclError:
            self.jump_target = None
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
            self.hide('turned off'); return
        try:
            shown = self.app.state() not in ('iconic', 'withdrawn') and self.app.winfo_viewable()
        except tk.TclError:
            shown = False
        if not shown:
            self.hide('main window minimised or hidden'); return
        self.ensure_frames()
        if self.feet is None:
            self.feet = self.home(); self.at_home = True; self.attach()
        elif (self.mode == 'sleep' and getattr(self, 'at_home', False) and not self.prefs.get('home')
              and self.tick_count % 5 == 0 and not self.drag and getattr(self, 'anchor', None) is None):
            # Asleep on the footer: follow it when the page layout settles or the window resizes.
            self.feet = self.home(); self.attach()
        self.watch_tab()
        if self.tick_count % 3 == 0:
            self.poll()
        self.behave()
        self.render()

    def app_moved(self, event):
        if event.widget is self.app and self.visible and getattr(self, '_box', None) and self.feet is not None:
            try:
                self.place()
            except tk.TclError:
                pass

    def ride_tick(self):
        """30 fps: keep the cat on its element while a page scrolls (between animation ticks)."""
        try:
            if not self.app.winfo_exists():
                return
            if self.visible and self.feet is not None and self.size[0]:
                before = self.feet
                origin = (self.app.winfo_rootx(), self.app.winfo_rooty())
                self.ride()
                moved = origin != getattr(self, '_origin', None)
                self._origin = origin
                if (self.feet != before or moved) and getattr(self, '_box', None):
                    self.place()
        except tk.TclError:
            return
        except Exception:
            pass
        self.top.after(33, self.ride_tick)

    def place(self):
        width, height = self._box
        ax, ay, _, _ = self.client()
        x, y = self.feet
        geometry = f'{width}x{height}+{int(ax + x - width // 2)}+{int(ay + y - height)}'
        if geometry != getattr(self, '_geometry', None):
            self.top.geometry(geometry); self._geometry = geometry

    # -- tab changes: over the left rail into the new page -------------------
    def current_tab(self):
        return getattr(self.app, 'service_selected', None)

    def rail_button(self, tab):
        nav = getattr(getattr(self.app, 'design_workspace', None), 'nav', {}) or {}
        button = nav.get(tab)
        if button is None and tab == 'pixel':
            button = getattr(getattr(self.app, 'pixel_studio', None), 'button', None)
        if button is None and tab == 'sites':
            button = getattr(getattr(self.app, 'sites_tab', None), 'button', None)
        return button

    def watch_tab(self):
        tab = self.current_tab()
        last = getattr(self, 'last_tab', None)
        self.last_tab = tab
        if last is None or tab == last or self.drag or self.feet is None:
            return
        self.tab_pending = time.monotonic()         # no falling off the old page meanwhile (4 s at most)
        self.tab_checks = 12                        # the new page may still reflow: see tab_recheck
        self.top.after(180, self.into_tab)          # once the new page is laid out

    def tab_recheck(self):
        """The first ~2.5 s on a new page: it may still reflow (Convert goes from one column
        to two as it opens). When the card under the cat moved away, place it again on the
        settled page directly, instead of letting it fall."""
        left = getattr(self, 'tab_checks', 0)
        if left <= 0 or self.feet is None:
            return
        self.tab_checks = left - 1
        if self.mode in ('sit', 'idle', 'sleep', 'watch', 'laydown') and self.perch_of(*self.feet) is None:
            self.tab_pending = time.monotonic(); self.into_tab(recheck=False)
        self.top.after(200, self.tab_recheck)

    def into_tab(self, retries=3, recheck=True):
        """A new tab opened: the cat is simply there, on a card of the new page,
        near where it was, still doing what it did (owner: no detour over the rail)."""
        self.tab_pending = 0
        # The cached control and text rectangles belong to the page that just closed.
        self.controls_cache = (0, []); self.texts_cache = (0, [])
        x, y = self.feet
        rail_edge = 0
        try:
            rail_edge = self.app.nav_frame.winfo_rootx() - self.app.winfo_rootx() + self.app.nav_frame.winfo_width()
        except (AttributeError, tk.TclError):
            pass
        pose = 'rest'
        best = None
        for py, a, b, widget in self.perches(fresh=True):
            if widget is None or b <= rail_edge:
                continue
            tx = self.free_spot(max(a, rail_edge + self.size[0] // 3), b, py, x, pose)
            if tx is None:
                continue
            cost = abs(py - y) + abs(tx - x) * 0.5
            if best is None or cost < best[0]:
                best = (cost, tx, py)
        if best is None and retries > 0:
            # The page may still be drawing (the Sites grid is drawn after the tab opens).
            self.top.after(350, lambda: self.into_tab(retries - 1)); return
        if best is None:
            _, _, w, h = self.client()
            best = (0, min(max(x, rail_edge + self.size[0] // 2), w - self.size[0] // 2), h - 2)
        self.jump = None; self.target = None
        if self.mode in ('jump', 'fall', 'walk', 'run'):
            self.set_mode('sit', self.queue)
        self.feet = (best[1], best[2]); self.attach(); self.at_home = False
        if recheck:
            self.top.after(200, self.tab_recheck)

    def tab_trip(self, tab):
        """A new tab was opened: jump onto its button in the left rail, then into the new page."""
        button = self.rail_button(tab)
        try:
            if button is None or not button.winfo_ismapped():
                raise tk.TclError
            bx = button.winfo_rootx() - self.app.winfo_rootx() + button.winfo_width() // 2
            by = button.winfo_rooty() - self.app.winfo_rooty()
        except tk.TclError:
            self.queue = []; self.land_in_tab(); return
        self.close_popup()
        self.target = None; self.jump = None; self.anchor = None
        self.queue = ['pause', self.land_in_tab]
        self.start_jump(max(self.size[0] // 3, bx), max(self.size[1] + 4, by), button)

    def land_in_tab(self):
        """From the rail onto the new page: its footer, else its lowest visible element."""
        busy = self.busy_kind != 'idle'
        after = ['watch'] if busy else ['sit', 'laydown', 'sleep']
        if self.current_tab() == 'indir' and not self.prefs.get('home'):
            tx, ty = self.home()
            target = None
            for py, a, b, widget in self.perches(fresh=True):
                if abs(py - ty) <= 4 and a - 4 <= tx <= b + 4 and widget is not None:
                    target = widget; break
            self.queue = after; self.start_jump(tx, ty, target); return
        rail_edge = 0
        try:
            rail_edge = self.app.nav_frame.winfo_rootx() - self.app.winfo_rootx() + self.app.nav_frame.winfo_width()
        except (AttributeError, tk.TclError):
            pass
        options = []
        for py, a, b, widget in self.perches(fresh=True):
            if widget is None or a <= rail_edge:
                continue
            x = self.free_spot(a, b, py, b - self.size[0] * 0.6)
            if x is not None:
                options.append((py, a, b, widget, x))
        if not options:
            # Nothing to stand on in this page: the window's bottom edge, inside the page.
            _, _, w, h = self.client()
            self.queue = after
            self.start_jump(int(rail_edge + (w - rail_edge) * 0.7), h - 2, None); return
        py, a, b, widget, x = max(options, key=lambda p: (p[0], p[2] - p[1]))
        self.queue = after
        self.start_jump(int(x), py, widget)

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
        if self.mode in ('walk', 'run') and not self.target:
            # Never run on the spot: a walk/run with nowhere to go moves on at once.
            self.advance() if self.queue else self.set_mode('watch' if busy else 'sit')
        if self.mode in ('walk', 'run') and self.target:
            tx, _ = self.target
            x, y = self.feet
            speed = (7 if self.mode == 'run' else 3) * self.dpi() * 1.6
            if abs(tx - x) <= speed:
                self.feet = (tx, y); self.target = None; self.attach()
                self.advance() if self.queue else self.set_mode('sit' if not busy else 'watch')
            else:
                self.feet = (x + speed * (1 if tx > x else -1), y)
        if self.mode == 'jump' and self.jump:
            t0, dur, (x0, y0), (x1, y1), height = self.jump
            target = getattr(self, 'jump_target', None)
            if target is not None:
                try:
                    if target[0].winfo_ismapped():        # the landing spot moves with the page
                        x1 = target[0].winfo_rootx() - self.app.winfo_rootx() + target[1]
                        y1 = target[0].winfo_rooty() - self.app.winfo_rooty()
                except tk.TclError:
                    pass
            t = min(1.0, (now - t0) / dur)
            x = x0 + (x1 - x0) * t
            y = y0 + (y1 - y0) * t - height * 4 * t * (1 - t)
            self.feet = (x, y)
            if t >= 1:
                self.jump = None; self.feet = (x1, y1); self.attach()
                self.advance() if self.queue else self.set_mode('watch' if busy else 'sit')
        if self.mode == 'fall':
            x, y = self.feet
            ground = self.perch_below(x, y)
            self.fall_speed = getattr(self, 'fall_speed', 0) + 4 * self.dpi()
            y = min(ground, y + self.fall_speed)
            self.feet = (x, y)
            if y >= ground:
                speed = self.fall_speed
                self.fall_speed = 0; self.attach()
                if y >= self.client()[3] - 4 and self.up_to_card(x, y, busy):
                    return                                   # landed on the window floor: up onto a card
                spot = self.perch_of(x, y)
                if spot is not None and self.covers(x, y, 'rest', text=True):
                    # Landed in front of a button: step along the card to the nearest free spot.
                    tx = self.free_spot(spot[1], spot[2], y, x)
                    if tx is not None and abs(tx - x) > 4:
                        run = abs(tx - x) > 120 * self.dpi()         # far: run, so it is not long in front
                        self.target = (tx, run); self.facing = 1 if tx > x else -1
                        self.set_mode('run' if run else 'walk', [] if busy else ['sit', 'laydown', 'sleep']); return
                    if tx is None and y < self.client()[3] - 4:
                        # No free spot on this card at all: keep falling to the next one.
                        self.anchor = None; self.feet = (x, y + 3); self.fall_speed = speed; return
                if self.queue:
                    self.advance()                       # carry on with what it was doing
                else:
                    self.set_mode('watch' if busy else 'sit', [] if busy else ['idle', 'laydown', 'sleep'])
        if self.mode in ('sit', 'idle') and not busy and self.frame > (25 if self.mode == 'sit' else 30):
            self.advance()
        if self.mode == 'pause' and self.frame > 5:     # on the rail: half a second, then on
            self.advance()
        if self.mode in ('meow', 'sad') and self.frame > 40 and not self.result:
            self.go_to_sleep()
        if (self.mode == 'sleep' and not busy and now > self.next_snore and self.prefs.get('sound', True)
                and now > self.pet_until and self.app_active() and self.on_screen()):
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
                 'drag': ('sitting', None), 'pause': ('sitting', None), 'meow': ('meow', None), 'sad': ('sitting', None),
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
        # Room for the sleeping z's is always there: when the window grew for them,
        # its new part was a black box for a frame. (The key colour lets clicks through.)
        width = max(fw, ew, 14 * s) + 2 * s
        height = fh + max(eh, 16 * s)
        if key != self.last_drawn:
            canvas = Image.new('RGBA', (width, height), (0, 0, 0, 0))
            cx = (width - fw) // 2
            canvas.alpha_composite(cat, (cx, height - fh))
            if extra is not None:
                head = cx + (fw * 3 // 4 if self.facing > 0 else fw // 4)
                ex = max(0, min(width - ew, head - ew // 2 if (info or petted) else head - 3 * s))
                canvas.alpha_composite(extra, (ex, height - fh - eh))
            if self.mode in ('meow', 'meow-once'):
                fx = mascot_sprites.meow_effect(s)
                vfx = fx[(self.frame // 2) % len(fx)]
                if self.facing < 0:
                    vfx = vfx.transpose(Image.FLIP_LEFT_RIGHT)
                vx = cx + fw - vfx.width if self.facing > 0 else cx
                canvas.alpha_composite(vfx, (max(0, min(width - vfx.width, vx)), height - fh + s))
            # Pixel art and the bubble are opaque; anything else becomes the key colour.
            flat = Image.new('RGBA', canvas.size, KEY)
            alpha = canvas.getchannel('A').point(lambda v: 255 if v > 127 else 0)
            flat.paste(canvas, (0, 0), alpha)
            self.image = flat                # what the window shows (tests composite it)
            self.photo = ImageTk.PhotoImage(flat.convert('RGB'), master=self.top)
            self.label.configure(image=self.photo)
            self.last_drawn = key
        self._box = (width, height)
        self.place()
        if not self.visible:
            self.top.deiconify(); self.top.lift(); self.visible = True
            self.owned = own(self.top, self.app)
            log(f'shown owned={self.owned} cat={self.top.winfo_geometry()} app={self.app.winfo_geometry()} '
                f'feet={[int(v) for v in self.feet]} mode={self.mode}')
        elif self.tick_count % 20 == 0:
            was = self.owned
            self.owned = own(self.top, self.app)   # Tk may recreate the wrapper on withdraw/deiconify
            if not was:
                log(f'owner re-set: owned={self.owned}')
        if self.tick_count % 600 == 0:
            log(f'alive visible={self.visible} owned={self.owned} on_screen={self.on_screen()} mode={self.mode} '
                f'feet={[int(v) for v in self.feet]}')
        self.frame += 1

    def on_screen(self):
        """The cat can be seen: its window is shown, owned by the main window and inside it."""
        if not (self.visible and self.owned and self.feet is not None):
            return False
        try:
            if not self.top.winfo_viewable():
                return False
            _, _, w, h = self.client()
            x, y = self.feet
            return 0 <= x <= w and 0 <= y <= h + 2
        except tk.TclError:
            return False

    def app_active(self):
        """True when the user is looking at this app (its window, or the cat, has the focus)."""
        try:
            return self.app.focus_displayof() is not None or os.environ.get('SCS_MASCOT_TEST') == '1'
        except (tk.TclError, KeyError):
            return False

    def hide(self, reason=''):
        if self.visible:
            self.top.withdraw(); self.visible = False
            stop_sound()                                   # nothing to hear from a cat you cannot see
            log(f'hidden: {reason}')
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
        self.anchor = None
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
        levels = tk.Menu(m, tearoff=0)
        level = tk.IntVar(value=self.prefs.get('volume', 70))
        for v in (100, 70, 40, 20):
            levels.add_radiobutton(label=f'%{v}' if __import__('localization').language == 'tr' else f'{v}%',
                                   value=v, variable=level, command=lambda v=v: self.set_volume(v))
        m.add_cascade(label=tr(Message('Kedi ses düzeyi')), menu=levels)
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

    def set_volume(self, value):
        self.prefs = save_settings(volume=int(value))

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
        own(self.popup.win, self.app)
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
