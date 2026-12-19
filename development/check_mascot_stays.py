"""Does the cat stay on screen? Run through hidden_desktop.py.

    python development/hidden_desktop.py --timeout 300 -- python development/check_mascot_stays.py OUT_DIR

The owner saw the cat keep disappearing. This drives the things a user does -
clicking into the main window (it comes to the front), switching tabs and the
download mode, opening and closing Settings, changing the theme, the job
list, wandering, resizing, and minimise/restore - and after each one checks
that the cat's window is shown, is above the main window in the z-order and
lies inside the main window. Writes OUT_DIR/result.json.
"""
import ctypes
import ctypes.wintypes as w
import json
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_pixel_studio_hidden_helpers import pump  # noqa: E402

OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
os.environ.setdefault('SCS_MASCOT_TEST', '1')     # the hidden desktop never gives the app the user focus
user = ctypes.windll.user32
user.GetWindow.restype = w.HWND
GW_HWNDPREV, GW_OWNER, GA_ROOT = 3, 4, 2
steps = []
result = {'steps': steps}


def root(widget):
    return user.GetAncestor(widget.winfo_id(), GA_ROOT)


def above(cat_hwnd, app_hwnd):
    """True if the cat comes before the main window in the z-order (is on top of it)."""
    h = app_hwnd
    for _ in range(500):
        h = user.GetWindow(h, GW_HWNDPREV)
        if not h:
            return False
        if h == cat_hwnd:
            return True
    return False


def inside(cat, app):
    cx, cy = cat.top.winfo_rootx() + cat.top.winfo_width() // 2, cat.top.winfo_rooty() + cat.top.winfo_height() - 4
    return (app.winfo_rootx() <= cx <= app.winfo_rootx() + app.winfo_width()
            and app.winfo_rooty() <= cy <= app.winfo_rooty() + app.winfo_height())


def check(app, cat, name):
    pump(app, 0.6)
    ch, ah = root(cat.top), root(app)
    row = {'step': name, 'mascot_visible_flag': cat.visible, 'window_visible': bool(user.IsWindowVisible(ch)),
           'above_main_window': above(ch, ah), 'owner_is_main': user.GetWindow(ch, GW_OWNER) == ah,
           'inside_main_window': inside(cat, app), 'mode': cat.mode, 'feet': [int(v) for v in cat.feet]}
    row['ok'] = row['window_visible'] and row['above_main_window'] and row['inside_main_window']
    steps.append(row)
    return row


try:
    import desktop_mascot as dm
    dm.save_settings(enabled=True, cat='cat-1', roam=True, home=None, sound=False, volume=70)
    from desktop_app import create_app
    app = create_app(); app.geometry('1500x950+40+40'); pump(app, 4)
    cat = app.mascot
    ah = root(app)
    check(app, cat, 'start')
    # The user clicks into the main window: Windows brings it to the front.
    user.SetForegroundWindow(ah); user.BringWindowToTop(ah); app.lift(); app.focus_force()
    check(app, cat, 'main window to front')
    user.SetWindowPos(ah, 0, 0, 0, 0, 0, 0x0001 | 0x0002)   # HWND_TOP, no move/size
    check(app, cat, 'main window SetWindowPos top')
    for tab in ('convert', 'pixel', 'sites', 'indir'):
        app.sekme_degistir(tab); check(app, cat, f'tab {tab}')
        try:
            app.ui_polish.curtained(tab)
        except Exception:
            pass
        check(app, cat, f'tab {tab} (curtained)')
    p = app.public_url_panel
    p.switch_mode(True); check(app, cat, 'cuts mode')
    p.switch_mode(False); check(app, cat, 'whole mode')
    app.toggle_settings(); check(app, cat, 'settings open')
    app.toggle_settings(); check(app, cat, 'settings closed')
    app.apply_theme('light'); pump(app, 2); check(app, cat, 'light theme')
    app.apply_theme('dark'); pump(app, 2); check(app, cat, 'dark theme')
    cat.pointer_over = lambda *a: True; cat.open_popup(); check(app, cat, 'job list open')
    cat.close_popup(); check(app, cat, 'job list closed')
    # Scrolling: the cat sits on an element of the page and moves with it; when that
    # element leaves the visible part, it jumps onto one that is still visible.
    canvas = None
    stack = [app.public_url_panel]
    while stack:
        wdg = stack.pop(); stack.extend(wdg.winfo_children())
        c = getattr(wdg, '_parent_canvas', None)
        if c is not None and wdg.winfo_ismapped():
            canvas = c
    result['scroll_canvas_found'] = canvas is not None
    if canvas is not None:
        canvas.yview_moveto(0.0); pump(app, 0.5)
        band_top = canvas.winfo_rooty() - app.winfo_rooty()
        band_bottom = band_top + canvas.winfo_height()
        inner = [p for p in cat.perches(fresh=True) if p[3] is not None and band_top + 25 < p[0] < band_bottom - 60]
        inner.sort(key=lambda p: p[0])
        py, a, b, wdg = inner[0]                 # near the top: scrolling down takes it out of sight
        dm.save_settings(roam=False); cat.prefs = dm.settings()
        cat.queue = []; cat.feet = ((a + b) // 2, py); cat.set_mode('sit', []); cat.attach(); pump(app, 0.5)
        result['scroll_start_perch_y'] = py
        trace = []
        hops = []
        real_jump = cat.start_jump
        def recorded(tx, ty, widget=None):
            hops.append({'from_y': int(cat.feet[1]), 'to_y': int(ty), 'to_floor': widget is None,
                         'band': [band_top, band_bottom]})
            return real_jump(tx, ty, widget)
        cat.start_jump = recorded
        for k in range(60):                                     # scroll down slowly (by fraction: wheel step sizes vary)
            canvas.yview_moveto(min(1.0, (k + 1) * 0.006)); pump(app, 0.12)
            trace.append((round(canvas.yview()[0], 3), int(cat.feet[1]), cat.mode, cat.visible and inside(cat, app)))
        for k in range(60):                                     # and back up
            canvas.yview_moveto(max(0.0, 0.36 - (k + 1) * 0.006)); pump(app, 0.12)
            trace.append((round(canvas.yview()[0], 3), int(cat.feet[1]), cat.mode, cat.visible and inside(cat, app)))
        pump(app, 1.0)
        cat.start_jump = real_jump
        result['hops'] = hops
        fh = cat.size[1]
        result['hops_step_to_next_panel'] = bool(hops) and all(
            not h['to_floor'] and band_top + 40 <= h['to_y'] <= band_bottom - 4
            and abs(h['to_y'] - h['from_y']) < (band_bottom - band_top) * 0.6 for h in hops)
        result['scroll_trace'] = trace
        result['scroll_moved_with_page'] = len({t[1] for t in trace}) > 5
        result['scroll_jumped'] = any(t[2] == 'jump' for t in trace)
        result['scroll_always_on_screen'] = all(t[3] for t in trace)
        steps.append({'step': 'scroll down and up', 'ok': result['scroll_moved_with_page'] and result['scroll_jumped'] and result['scroll_always_on_screen'] and result['hops_step_to_next_panel'],
                      'mode': cat.mode, 'feet': [int(v) for v in cat.feet], 'window_visible': True, 'above_main_window': True,
                      'owner_is_main': True, 'inside_main_window': inside(cat, app), 'mascot_visible_flag': cat.visible})
    dm.save_settings(roam=True); cat.prefs = dm.settings()
    cat.wake(cat.roam_plan())
    t0 = time.time()
    while time.time() - t0 < 20:
        pump(app, 0.5)
        if not (cat.visible and inside(cat, app)):
            break
    check(app, cat, 'after 20 s wandering')
    app.geometry('1100x760+60+60'); check(app, cat, 'window made smaller')
    app.geometry('1500x950+40+40'); check(app, cat, 'window made larger')
    app.state('zoomed'); pump(app, 1); check(app, cat, 'maximised')
    app.state('normal'); pump(app, 1); check(app, cat, 'restored from maximised')
    played = []
    real_play = dm.play
    dm.play = lambda path: played.append(str(path)) or path
    dm.snore_sounds = lambda: [__import__('pathlib').Path('snore-test.wav')]
    dm.save_settings(sound=True); cat.prefs = dm.settings()
    cat.queue = []; cat.set_mode('sleep', []); cat.next_snore = time.monotonic() - 1
    t0 = time.time()
    while time.time() - t0 < 2 and not any('snore' in x for x in played):
        if cat.mode != 'sleep':
            cat.queue = []; cat.set_mode('sleep', [])
        pump(app, 0.1)
    result['snore_state'] = {'mode': cat.mode, 'on_screen': cat.on_screen(), 'owned': cat.owned, 'visible': cat.visible,
                             'active': cat.app_active(), 'busy': cat.busy_kind, 'sound': cat.prefs.get('sound')}
    result['snores_when_on_screen'] = any('snore' in x for x in played)
    app.iconify(); pump(app, 1); hidden = not cat.visible
    played.clear(); cat.next_snore = time.monotonic() - 1; pump(app, 1.0)
    result['silent_when_hidden'] = not played
    dm.play = real_play
    app.deiconify(); pump(app, 1.5); check(app, cat, 'minimise and restore')
    steps[-1]['hidden_while_minimised'] = hidden
    # Another app's window in front, then back to ours.
    import tkinter as tk
    other = tk.Toplevel(app); other.title('baska'); other.geometry('400x300+300+300'); pump(app, 0.5)
    oh = root(other)
    user.SetWindowLongPtrW(oh, -8, 0)          # not owned by the app, like another program's window
    user.SetForegroundWindow(oh); pump(app, 0.5)
    user.SetForegroundWindow(ah); app.lift(); check(app, cat, 'back from another window')
    other.destroy()
    app.destroy()
except Exception:
    result['error'] = traceback.format_exc()
dm.save_settings(sound=True)                       # leave the shared test settings as found
result['failed_steps'] = [s['step'] for s in steps if not s['ok']]
for key in ('snores_when_on_screen', 'silent_when_hidden'):
    if not result.get(key):
        result['failed_steps'].append(key)
result['passed'] = bool(steps) and not result['failed_steps'] and 'error' not in result
with open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8') as fh:
    json.dump(result, fh, ensure_ascii=False, indent=1)
print(json.dumps(result, ensure_ascii=False, indent=1))
sys.exit(0 if result['passed'] else 1)
