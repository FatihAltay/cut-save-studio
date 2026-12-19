"""The cat's placement and sound rules in the real Modern app; run it through hidden_desktop.py.

    python development/hidden_desktop.py --timeout 900 -- python development/test_mascot_rules.py [OUT_DIR]

Rules (owner's wishes, relayed by the UI session):
  a  the cat only stands on cards that can be seen (Mascot.is_card, mapped, not scrolled away)
  b  it stands on a card's top edge or on the floor inside it, never in the air or on the window edge
  c  a resting cat never covers a button, menu or field
  d  it never runs on the spot (walk/run without moving)
  e  after a tab change it is directly on a card of the new page (no trip over the rail, no fall)
  f  when the window moves the cat moves with it at once
  g  volume 0 plays nothing; at 40 % the samples are scaled by 0.4 squared
  h  dropped in the air it falls onto the card below
  i  while it cannot be seen (window minimised, cat turned off) no sound plays
  j  the Resolve button is shown only while the link field holds text
  (note) where possible it leaves label text readable: counted, not a failure

The rules are checked from outside: the card under the cat and the controls it
covers are found again from the widget tree, not taken from the cat's own
bookkeeping. Every violation is written to OUT_DIR/result.json with the step,
pose, feet and the widget involved. Exit code 0 only if no rule is broken.
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import random
import sys
import tempfile
import time
import traceback
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_pixel_studio_hidden_helpers import pump  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.gettempdir(), 'scs-mascot-rules')
os.makedirs(OUT, exist_ok=True)
os.environ.setdefault('SCS_MASCOT_TEST', '1')
random.seed(7)
user = ctypes.windll.user32
violations = []
counts = {}
result = {'violations': violations, 'samples': counts, 'steps': []}
MOVING = ('jump', 'fall', 'drag')
GRACE = 1.2   # seconds a placement fault may last while the cat corrects it
CONTROL_TYPES = ('CTkButton', 'CTkOptionMenu', 'CTkEntry', 'CTkComboBox', 'CTkCheckBox', 'CTkSegmentedButton',
                 'CTkSwitch', 'CTkSlider', 'CTkTextbox', 'CTkRadioButton')
notes = {'text_covered': []}
result['notes'] = notes


def is_control(widget):
    import customtkinter as ctk
    kinds = (ctk.CTkButton, ctk.CTkOptionMenu, ctk.CTkEntry, ctk.CTkComboBox, ctk.CTkCheckBox,
             ctk.CTkSegmentedButton, ctk.CTkSwitch, ctk.CTkSlider, ctk.CTkTextbox, ctk.CTkRadioButton)
    return type(widget).__name__ in CONTROL_TYPES or isinstance(widget, kinds)


def describe(widget):
    if widget is None:
        return None
    try:
        text = widget.cget('text') if type(widget).__name__ in ('CTkButton', 'CTkLabel') else ''
    except Exception:
        text = ''
    try:
        top = widget.winfo_toplevel()
        ox, oy = top.winfo_rootx(), top.winfo_rooty()
    except Exception:
        ox = oy = 0
    # Window client pixels, the same frame as cat.feet.
    return {'type': type(widget).__name__, 'path': str(widget), 'text': str(text)[:40],
            'rect': [widget.winfo_rootx() - ox, widget.winfo_rooty() - oy, widget.winfo_width(), widget.winfo_height()]}


def violate(rule, step, cat, **extra):
    key = (rule, step, cat.mode)
    if sum(1 for v in violations if (v['rule'], v['step'], v['mode']) == key) >= 3:
        return                                   # three examples per rule, step and pose are enough
    violations.append({'rule': rule, 'step': step, 'mode': cat.mode,
                       'feet': [int(v) for v in cat.feet] if cat.feet else None, **extra})


def widgets(app, cat):
    stack = list(app.winfo_children())
    while stack:
        w = stack.pop()
        if w is cat.top or (cat.popup is not None and w is getattr(cat.popup, 'win', None)):
            continue
        try:
            if not w.winfo_ismapped():
                continue
        except Exception:
            continue
        stack.extend(w.winfo_children())
        yield w


def card_under(app, cat):
    """The visible card the cat stands on (top edge) or in (inner floor), found from the widget tree."""
    ax, ay = app.winfo_rootx(), app.winfo_rooty()
    x, y = cat.feet
    best = None
    for w in widgets(app, cat):
        try:
            if not cat.is_card(w):
                continue
            x0, y0 = w.winfo_rootx() - ax, w.winfo_rooty() - ay
            ww, hh = w.winfo_width(), w.winfo_height()
        except Exception:
            continue
        if not (x0 - 4 <= x <= x0 + ww + 4):
            continue
        top, bottom = cat.band(w)
        on_top = abs(y - y0) <= 6
        inside = y0 + 6 < y <= y0 + hh + 2
        if not (on_top or inside):
            continue
        if not (top - 2 <= y <= bottom + 2):
            continue                              # that part of the card is scrolled out of sight
        where = 'top' if on_top else 'inside'
        if best is None or (where == 'top' and best[1] != 'top'):
            best = (w, where)
    if best is None and hasattr(cat, 'canvas_cards'):
        # Tiles drawn on a canvas (Supported sites) are cards too.
        w_, h_ = app.winfo_width(), app.winfo_height()
        slack = cat.size[0] // 5 + 4
        for c in widgets(app, cat):
            if c.winfo_class() != 'Canvas':
                continue
            for py, a, b, _ in cat.canvas_cards(c, ax, ay, w_, h_):
                if abs(py - y) <= 6 and a - slack <= x <= b + slack:
                    return (c, 'canvas tile')
    return best


def covered(app, cat, anim):
    """Controls the cat's opaque body overlaps (window client pixels), computed afresh."""
    ax, ay = app.winfo_rootx(), app.winfo_rooty()
    fw, fh = cat.size
    l, t, r, b = cat.pose_box(anim)
    if cat.facing < 0:
        l, r = fw - r, fw - l
    x, y = cat.feet
    x0, x1, y0, y1 = x - fw / 2 + l, x - fw / 2 + r, y - fh + t, y - 3
    hits = []
    for w in widgets(app, cat):
        if not is_control(w):
            continue
        try:
            a, c = w.winfo_rootx() - ax, w.winfo_rooty() - ay
            rect = (a, c, a + w.winfo_width(), c + w.winfo_height())
        except Exception:
            continue
        top, bottom = cat.band(w)
        if rect[3] < top or rect[1] > bottom:
            continue                              # scrolled away, cannot be covered
        if rect[0] < x1 and rect[2] > x0 and rect[1] < y1 and rect[3] > y0:
            hits.append(w)
    return hits


def sample(app, cat, step, last):
    """Check rules a-d once; last holds the previous sample of this step."""
    if not cat.visible or cat.feet is None or not cat.size[0]:
        return
    counts[step] = counts.get(step, 0) + 1
    mode = cat.mode
    if mode in ('walk', 'run'):
        if last.get('mode') == mode and abs(cat.feet[0] - last['x']) < 0.5:
            last['still'] = last.get('still', 0) + 1
            if last['still'] >= 3:
                violate('d', step, cat, target=cat.target, queue=[q if isinstance(q, str) else getattr(q, '__name__', 'fn') for q in cat.queue])
        else:
            last['still'] = 0
    last['mode'], last['x'] = mode, cat.feet[0]
    if mode in MOVING or mode in ('walk', 'run'):
        last.pop('cover_key', None); last.pop('no_card_since', None)   # passing by is allowed
    if mode in MOVING:
        return
    found = card_under(app, cat)
    now = time.monotonic()
    # The cat may need up to ~1 s to notice that the page moved under it and walk or fall to a
    # free card; only a state that lasts longer than GRACE counts as a violation.
    if found is None:
        last.setdefault('no_card_since', now)
    else:
        last.pop('no_card_since', None)
    if found is None and now - last['no_card_since'] >= GRACE:
        h = app.winfo_height()
        floor = abs(cat.feet[1] - (h - 2)) <= 3
        violate('a' if not floor else 'b', step, cat, why='window edge' if floor else 'no visible card under the feet',
                perch=cat.perch_of(*cat.feet), anchor=describe(cat.anchor[0]) if cat.anchor else None,
                near_perches=[{'y': int(p[0]), 'a': int(p[1]), 'b': int(p[2]), 'widget': describe(p[3])}
                              for p in cat.perches() if abs(p[0] - cat.feet[1]) <= 8][:4])
    anim = cat.current()[0] if cat.current() else 'sitting'
    if mode not in ('walk', 'run'):
        hits = covered(app, cat, anim)
        key = tuple(sorted(str(w) for w in hits))
        if hits and last.get('cover_key') == key:
            pass
        else:
            last['cover_key'], last['cover_since'] = key, now
        if hits and now - last['cover_since'] >= GRACE:
            violate('c', step, cat, anim=anim, covers=[describe(w) for w in hits[:3]],
                    card=describe(found[0]) if found else None)
        if hasattr(cat, 'texts') and mode in ('sleep', 'sit') and len(notes['text_covered']) < 20:
            try:
                if cat.covers(cat.feet[0], cat.feet[1], anim, text=True) and not cat.covers(cat.feet[0], cat.feet[1], anim):
                    notes['text_covered'].append({'step': step, 'mode': mode, 'feet': [int(v) for v in cat.feet]})
            except TypeError:
                pass


def watch(app, cat, step, seconds, every=0.1):
    last = {}
    end = time.time() + seconds
    while time.time() < end:
        pump(app, every)
        sample(app, cat, step, last)


def window_rect(widget):
    r = wt.RECT()
    user.GetWindowRect(user.GetAncestor(widget.winfo_id(), 2), ctypes.byref(r))
    return r.left, r.top


def step_done(name, **info):
    result['steps'].append({'step': name, **info})


try:
    import desktop_mascot as dm
    dm.save_settings(enabled=True, cat='cat-1', roam=True, home=None, sound=False, volume=70)
    from desktop_app import create_app
    app = create_app(); app.geometry('1500x950+40+40'); pump(app, 4)
    cat = app.mascot
    rail = app.nav_frame

    # a-d while wandering on every tab, in both themes and two window sizes.
    for theme in ('dark', 'light'):
        app.apply_theme(theme); pump(app, 1)
        for size in ('1500x950+40+40', '1100x760+60+60'):
            app.geometry(size); pump(app, 1)
            for tab in ('indir', 'convert', 'pixel', 'sites'):
                app.sekme_degistir(tab); pump(app, 1)
                name = f'{theme} {size.split("+")[0]} {tab}'
                for _ in range(3):
                    cat.next_roam = 0
                    if cat.mode in ('sleep', 'sit', 'idle', 'watch'):
                        cat.wake(cat.roam_plan())
                    watch(app, cat, name, 6)
                step_done(f'wander {name}')
    # The Download page's cuts mode and Settings change the layout under the cat.
    app.geometry('1500x950+40+40'); app.sekme_degistir('indir'); pump(app, 1)
    p = app.public_url_panel
    p.switch_mode(True); watch(app, cat, 'cuts mode', 4)
    p.switch_mode(False); watch(app, cat, 'whole mode', 4)
    app.toggle_settings(); watch(app, cat, 'settings open', 3)
    app.toggle_settings(); watch(app, cat, 'settings closed', 3)

    # e: a tab change puts the cat straight onto a card of the new page.
    rail_edge = rail.winfo_rootx() - app.winfo_rootx() + rail.winfo_width()
    tabs = ['convert', 'pixel', 'sites', 'indir', 'pixel', 'convert', 'indir', 'sites']
    for mode in ('sleep', 'walk'):
        for tab in tabs:
            if mode == 'walk':
                cat.next_roam = 0; cat.wake(cat.roam_plan()); pump(app, 1.2)
            else:
                cat.queue = []; cat.set_mode('sleep', []); pump(app, 0.3)
            before = cat.mode
            app.sekme_degistir(tab)
            trail = []
            t0 = time.time()
            while time.time() - t0 < 1.0:
                pump(app, 0.03)
                trail.append((round(time.time() - t0, 2), cat.mode, [int(v) for v in cat.feet]))
            settled = [t for t in trail if t[0] >= 0.4]
            over_rail = [t for t in trail if t[2][0] < rail_edge]
            moving = [t for t in settled if t[1] in ('jump', 'fall')]
            found = card_under(app, cat) if cat.mode not in MOVING else None
            ok = not over_rail and not moving and found is not None
            step_done(f'tab change to {tab} from {before}', ok=ok, card=describe(found[0]) if found else None,
                      mode_after=cat.mode)
            if not ok:
                violate('e', f'tab {tab} from {before}', cat, over_rail=over_rail[:3], moving=moving[:3],
                        on_card=found is not None)

    # f: the window moves and the cat comes along in the same moment.
    ah = user.GetAncestor(app.winfo_id(), 2)
    cat.queue = []; cat.set_mode('sit', []); pump(app, 0.5)
    for dx, dy in ((120, 0), (0, 90), (-200, -60), (60, 40)):
        ax0, ay0 = window_rect(app); cx0, cy0 = window_rect(cat.top)
        user.SetWindowPos(ah, 0, ax0 + dx, ay0 + dy, 0, 0, 0x0001 | 0x0004 | 0x0010)  # move only
        app.update()                               # one event round, no animation tick in between
        ax1, ay1 = window_rect(app); cx1, cy1 = window_rect(cat.top)
        lag = [(cx1 - ax1) - (cx0 - ax0), (cy1 - ay1) - (cy0 - ay0)]
        pump(app, 0.3)
        cx2, cy2 = window_rect(cat.top); ax2, ay2 = window_rect(app)
        later = [(cx2 - ax2) - (cx0 - ax0), (cy2 - ay2) - (cy0 - ay0)]
        ok = max(abs(v) for v in lag) <= 1
        step_done(f'window moved {dx},{dy}', ok=ok, offset_change_at_once=lag, offset_change_after_300ms=later)
        if not ok:
            violate('f', f'window moved {dx},{dy}', cat, offset_change_at_once=lag, after_300ms=later)

    # h: dropped in the air, the cat falls onto the card below.
    cat.queue = []; cat.set_mode('sit', []); app.sekme_degistir('indir'); pump(app, 1)
    W, H = app.winfo_width(), app.winfo_height()
    rail_edge = rail.winfo_rootx() - app.winfo_rootx() + rail.winfo_width()
    Ev = type('Ev', (), {})
    for tab in ('indir', 'convert', 'sites'):
        app.sekme_degistir(tab); pump(app, 1.2)
        for fx in (0.35, 0.55, 0.8):
            for fy in (0.3, 0.55):
                x0, y0 = int(cat.feet[0]), int(cat.feet[1])
                tx, ty = int(rail_edge + (W - rail_edge) * fx), int(H * fy)
                e = Ev(); e.x_root, e.y_root = 1000, 1000
                cat.press(e)
                e.x_root, e.y_root = 1000 + tx - x0, 1000 + ty - y0
                cat.motion(e); pump(app, 0.15); cat.release(e)
                t0 = time.time()
                while time.time() - t0 < 3 and cat.mode in ('fall', 'drag', 'meow-once'):
                    pump(app, 0.05)
                landed = [int(v) for v in cat.feet]
                # Landing in front of a button, the cat steps along the same card to a free spot: allowed.
                # No card below with room (the Supported sites tiles are full of names and logos):
                # it falls to the window floor and jumps up onto the nearest card with room.
                via_floor = landed[1] >= app.winfo_height() - 6
                t0 = time.time()
                while time.time() - t0 < 6 and cat.mode in ('walk', 'run', 'jump'):
                    pump(app, 0.05)
                pump(app, 0.2)
                found = card_under(app, cat) if cat.mode not in MOVING else None
                stepped = abs(cat.feet[0] - landed[0]) > 2
                drop = {'tab': tab, 'dropped_at': [tx, ty], 'landed': landed, 'final': [int(v) for v in cat.feet],
                        'mode': cat.mode, 'card': describe(found[0]) if found else None,
                        'below': landed[1] >= ty - 2,
                        # A cat that runs aside on landing is a step or two further when measured.
                        'same_column': abs(landed[0] - cat.clamp(tx, ty)[0]) <= (24 if stepped else 2),
                        'stayed_on_card': abs(cat.feet[1] - landed[1]) <= 2,
                        'stepped_aside': stepped,
                        'covers_after': [describe(w) for w in covered(app, cat, cat.current()[0] if cat.current() else 'sitting')]}
                drop['via_floor'] = via_floor
                ok = (found is not None and drop['below'] and drop['same_column'] and (drop['stayed_on_card'] or via_floor)
                      and cat.mode not in ('walk', 'run') and not drop['covers_after'])
                step_done('drop', ok=ok, **drop)
                if not ok:
                    violate('h', f'drop {tab} {fx},{fy}', cat, **drop)
    dm.save_settings(home=None); cat.prefs = dm.settings()

    # j: the Resolve button only with a link in the field.
    app.sekme_degistir('indir'); pump(app, 0.8)
    panel = app.public_url_panel; button = getattr(app.ui_polish, 'resolve_button', None)
    if button is None:
        violate('j', 'resolve button', cat, why='no resolve_button on app.ui_polish')
    else:
        seen = {}
        for label, value in (('empty', ''), ('spaces', '   '), ('link', 'https://example.invalid/watch?v=1'), ('cleared', '')):
            panel.url.set(value); pump(app, 0.6)
            seen[label] = bool(button.winfo_ismapped())
        ok = seen == {'empty': False, 'spaces': False, 'link': True, 'cleared': False}
        step_done('resolve button', ok=ok, shown=seen)
        if not ok:
            violate('j', 'resolve button', cat, shown=seen)
        panel.url.set(''); pump(app, 0.5)

    # g: volume.
    import array, wave
    played = []
    import winsound
    real = winsound.PlaySound
    winsound.PlaySound = lambda sound, flags: played.append(sound)
    try:
        sounds = dm.meow_sounds()
        step_done('sound files', count=len(sounds))
        if not sounds:
            violate('g', 'sound files', cat, why='no meow sounds found')
        else:
            src = sounds[0]
            dm.save_settings(volume=0); cat.prefs = dm.settings()
            r0 = [dm.play(src), dm.play_meow()]
            snore = dm.snore_sounds()
            if snore:
                r0.append(dm.play(snore[0]))
            if played or any(r0):
                violate('g', 'volume 0', cat, played=[str(x) for x in played], returned=[str(x) for x in r0])
            step_done('volume 0', ok=not played and not any(r0))
            played.clear()
            dm.save_settings(volume=40); cat.prefs = dm.settings()
            out = dm.play(src)
            with wave.open(str(src)) as a:
                orig = array.array('h', a.readframes(a.getnframes()))
            with wave.open(str(out)) as b:
                scaled = array.array('h', b.readframes(b.getnframes()))
            worst = max((abs(s - int(o * 0.16)) for o, s in zip(orig, scaled)), default=0)
            ok = (len(orig) == len(scaled) and worst <= 1 and played and str(played[-1]) == str(out)
                  and Path(out) != Path(src))
            step_done('volume 40', ok=ok, samples=len(orig), worst_difference=worst, played=str(played[-1]) if played else None)
            if not ok:
                violate('g', 'volume 40', cat, samples=[len(orig), len(scaled)], worst_difference=worst,
                        played=[str(x) for x in played])
            played.clear()
            dm.save_settings(volume=100); cat.prefs = dm.settings()
            full = dm.play(src)
            step_done('volume 100', ok=Path(full) == Path(src))
            if Path(full) != Path(src):
                violate('g', 'volume 100', cat, returned=str(full))
            # The clicked meow and the snore go through the same volume.
            dm.save_settings(volume=0, sound=True); cat.prefs = dm.settings(); played.clear()
            cat.meow_now(); cat.pet(); cat.queue = []; cat.set_mode('sleep', []); cat.next_snore = 0
            cat.pet_until = 0; pump(app, 0.6)
            step_done('click meow, purr and snore at volume 0', ok=not played, played=[str(x) for x in played])
            if played:
                violate('g', 'click meow, purr and snore at volume 0', cat, played=[str(x) for x in played])
        # i: nothing plays while the cat cannot be seen.
        dm.save_settings(volume=70, sound=True); cat.prefs = dm.settings()
        for how in ('minimised', 'turned off'):
            if how == 'minimised':
                app.iconify()
            else:
                cat.set_enabled(False)
            pump(app, 1.0); played.clear()
            cat.queue = []; cat.mode = 'sleep'; cat.next_snore = 0; cat.pet_until = 0
            pump(app, 1.5)
            heard = [str(x) for x in played]
            step_done(f'silent while {how}', ok=not heard, visible=cat.visible, played=heard)
            if heard:
                violate('i', f'silent while {how}', cat, played=heard, visible=cat.visible)
            if how == 'minimised':
                app.deiconify(); pump(app, 1.5)
            else:
                cat.set_enabled(True); pump(app, 1.0)
    finally:
        winsound.PlaySound = real
        dm.save_settings(volume=70, sound=False)
    app.destroy()
except Exception:
    result['error'] = traceback.format_exc()

result['rules_broken'] = sorted({v['rule'] for v in violations})
result['passed'] = 'error' not in result and not violations and sum(counts.values()) > 200
with open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8') as fh:
    json.dump(result, fh, ensure_ascii=False, indent=1, default=str)
print(json.dumps({'passed': result['passed'], 'rules_broken': result['rules_broken'], 'violations': len(violations),
                  'samples': sum(counts.values()), 'error': result.get('error')}, ensure_ascii=False, indent=1))
sys.exit(0 if result['passed'] else 1)
