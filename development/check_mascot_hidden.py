"""The cat mascot inside the real Modern app; run it through hidden_desktop.py.

    python development/hidden_desktop.py --timeout 300 -- python development/check_mascot_hidden.py OUT_DIR

Drives the cat through its states with a scripted activity source (sleep,
work starts, download, conversion, boredom, done, error), wandering and a
jump, a drag and drop, a click (job list), another cat, page scrolling,
window moves and minimising. Screenshots are PrintWindow captures of the main
window with the cat's overlay window composited on top (its key colour is
transparent). Writes OUT_DIR/result.json; exit code 0 only if all checks pass.
"""
import json
import os
import sys
import time
import traceback
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_pixel_studio_hidden_helpers import grab, pump  # noqa: E402

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
os.environ.setdefault('SCS_MASCOT_TEST', '1')
checks, notes = {}, {}
result = {'checks': checks, 'notes': notes}


def window_image(hwnd):
    import ctypes
    import ctypes.wintypes as w
    from PIL import Image
    user, gdi = ctypes.windll.user32, ctypes.windll.gdi32
    rect = w.RECT(); user.GetWindowRect(hwnd, ctypes.byref(rect))
    width, height = rect.right - rect.left, rect.bottom - rect.top
    dc = user.GetWindowDC(hwnd); mem = gdi.CreateCompatibleDC(dc)
    bmp = gdi.CreateCompatibleBitmap(dc, width, height); gdi.SelectObject(mem, bmp)
    user.PrintWindow(hwnd, mem, 2)
    buf = ctypes.create_string_buffer(width * height * 4)

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [('biSize', w.DWORD), ('biWidth', w.LONG), ('biHeight', w.LONG), ('biPlanes', w.WORD),
                    ('biBitCount', w.WORD), ('biCompression', w.DWORD), ('biSizeImage', w.DWORD),
                    ('biXPelsPerMeter', w.LONG), ('biYPelsPerMeter', w.LONG), ('biClrUsed', w.DWORD),
                    ('biClrImportant', w.DWORD)]
    h = BITMAPINFOHEADER(); h.biSize = ctypes.sizeof(h)
    h.biWidth, h.biHeight, h.biPlanes, h.biBitCount = width, -height, 1, 32
    gdi.GetDIBits(mem, bmp, 0, height, buf, ctypes.byref(h), 0)
    gdi.DeleteObject(bmp); gdi.DeleteDC(mem); user.ReleaseDC(hwnd, dc)
    return Image.frombuffer('RGB', (width, height), buf, 'raw', 'BGRX', 0, 1), (rect.left, rect.top)


def shot(app, name, extra=()):
    """Main window, the cat's own image (key colour transparent) and other windows on top."""
    from PIL import Image
    base, (left, top) = grab(app, OUT, '_base.png')
    base = base.convert('RGBA')
    cat = getattr(app, 'mascot', None)
    if cat is not None and cat.visible and getattr(cat, 'image', None) is not None:
        img = cat.image.convert('RGBA'); px = img.load()
        for yy in range(img.height):
            for xx in range(img.width):
                if px[xx, yy][:3] == (255, 0, 254):
                    px[xx, yy] = (0, 0, 0, 0)
        base.alpha_composite(img, (cat.top.winfo_rootx() - left, cat.top.winfo_rooty() - top))
    import ctypes
    for widget in extra:
        if cat is not None and widget is cat.top:
            continue
        try:
            if not widget.winfo_viewable():
                continue
            hwnd = ctypes.windll.user32.GetAncestor(widget.winfo_id(), 2)
            img, (x, y) = window_image(hwnd)
        except Exception:
            continue
        base.alpha_composite(img.convert('RGBA'), (x - left, y - top))
    base.convert('RGB').save(os.path.join(OUT, name))
    return base


def texts(widget):
    out = []
    for child in widget.winfo_children():
        try:
            out.append(str(child.cget('text')))
        except Exception:
            pass
        out.extend(texts(child))
    return out


class Script:
    """A fake activity source the test can switch."""
    def __init__(self):
        self.value = {'kind': 'idle', 'progress': None, 'label': None, 'source': None, 'jobs': []}
        self.outcome = 'done'

    def activity(self, app):
        return dict(self.value, jobs=list(self.value.get('jobs', [])))


try:
    from desktop_app import create_app
    import desktop_mascot as dm
    import mascot_activity
    script = Script()
    real_activity = mascot_activity.activity
    mascot_activity.activity = script.activity
    mascot_activity.outcome = lambda app, source: script.outcome
    played, sounds = [], []
    dm.play_meow = lambda: played.append(time.time()) or 'test.wav'   # no sound on the owner's speakers
    dm.play = lambda path: sounds.append(str(path)) or path
    dm.stop_sound = lambda: None
    # Start from defaults: no saved home, yellow cat, wandering off until the wander test.
    dm.save_settings(enabled=True, cat='cat-1', roam=False, home=None, sound=True, volume=70)
    app = create_app(); app.geometry('1500x950+40+40')
    # The modes are sampled every 0.1 s: no idle page preparation (up to 1 s) in between.
    app.ui_polish.WARM_IDLE_S = app.ui_polish.WARM_DRAWER_IDLE_S = float('inf')
    pump(app, 4)
    # The cat starts once the window is shown, and that now waits for a settled
    # layout: on a loaded machine 4 s were not enough.
    waited = time.time() + 20
    while time.time() < waited and not getattr(getattr(app, 'mascot', None), 'visible', False):
        pump(app, 0.2)
    cat = app.mascot
    checks['mascot_installed_and_visible'] = cat is not None and cat.visible and cat.top.winfo_viewable()
    bar = app.public_url_panel.progress
    fx, fy = cat.feet
    footer = app.public_url_panel.footer
    notes['start'] = [fx, fy, footer.winfo_rooty() - app.winfo_rooty(), footer.winfo_viewable()]
    checks['starts_asleep'] = cat.mode == 'sleep'
    pump(app, 1.5); shot(app, '01_uyuyor.png', [cat.top])
    fx, fy = cat.feet
    notes['start_settled'] = [fx, fy, footer.winfo_rooty() - app.winfo_rooty()]
    checks['settles_on_download_footer'] = abs((footer.winfo_rooty() - app.winfo_rooty()) - fy) < 4
    checks['overlay_has_no_window_frame'] = bool(cat.top.overrideredirect())

    # Work starts: wakes up, stretches, watches with a bubble.
    script.value = {'kind': 'downloading', 'progress': 0.45, 'source': 'download', 'jobs': [{'name': 'Big Buck Bunny 4K', 'state': 'downloading', 'progress': 0.45}]}
    modes = []
    t0 = time.time()
    while time.time() - t0 < 4.5:
        pump(app, 0.1)
        if not modes or modes[-1] != cat.mode:
            modes.append(cat.mode)
    notes['wake_modes'] = modes
    checks['wakes_with_getup_and_stretch'] = modes[:3] == ['sleep', 'getup', 'stretch'] or ('getup' in modes and 'stretch' in modes)
    checks['watches_while_busy'] = cat.mode == 'watch'
    checks['bubble_says_downloading'] = (cat.bubble_text() or ('',))[0].startswith('İndiriliyor')
    shot(app, '02_indiriliyor.png', [cat.top])
    script.value = dict(script.value, kind='converting', progress=0.71)
    pump(app, 1); shot(app, '03_isleniyor.png', [cat.top])
    checks['bubble_says_processing'] = (cat.bubble_text() or ('',))[0].startswith('İşleniyor')
    # Bored on a long job: licks itself, bubble stays.
    cat.next_bored = time.monotonic() - 1; pump(app, 0.6)
    checks['gets_bored_on_long_jobs'] = cat.mode in ('licking-1', 'licking-2', 'itch')
    notes['bored_mode'] = cat.mode
    shot(app, '04_sikildi_yalaniyor.png', [cat.top])
    checks['bubble_kept_while_bored'] = cat.bubble_text() is not None

    # Press: meows at once (sound faked); a plain click opens nothing.
    cat.press(SimpleNamespace(x_root=100, y_root=100)); pump(app, 0.2)
    notes['after_press'] = [cat.mode, len(played), cat.queue[:3] if isinstance(cat.queue, list) else None]
    checks['press_meows_with_sound'] = cat.mode == 'meow-once' and len(played) == 1
    shot(app, '05a_basinca_miyav.png', [cat.top])
    cat.release(SimpleNamespace(x_root=100, y_root=100)); pump(app, 0.3)
    checks['click_opens_no_list'] = cat.popup is None
    pump(app, 1.0)
    checks['back_to_watching_after_meow'] = cat.mode in ('watch', 'licking-1', 'licking-2', 'itch')
    # Hover half a second: job list; pointer away: closes. (Pointer position is faked on the hidden desktop.)
    over = {'v': True}
    cat.pointer_over = lambda *w: over['v']
    cat.hover(SimpleNamespace(x_root=200, y_root=200)); pump(app, 0.3)
    checks['no_list_before_half_a_second'] = cat.popup is None
    pump(app, 0.5)
    popup = cat.popup
    checks['hover_opens_job_list'] = popup is not None and popup.win.winfo_viewable()
    if popup is not None:
        shot(app, '05_is_listesi.png', [cat.top, popup.win])
        checks['job_list_shows_running_job'] = any('Big Buck Bunny' in t for t in texts(popup.rows))
        checks['job_list_has_cat_options'] = popup.options.winfo_ismapped()
        notes['job_list_texts'] = texts(popup.win)[:14]
    over['v'] = False; cat.leave(); pump(app, 0.8)
    checks['list_closes_when_pointer_leaves'] = cat.popup is None
    # Muted: no sound.
    dm.save_settings(sound=False); cat.prefs = dm.settings()
    cat.press(SimpleNamespace(x_root=100, y_root=100)); cat.release(SimpleNamespace(x_root=100, y_root=100)); pump(app, 0.3)
    checks['muted_meow_has_no_sound'] = len(played) == 1 and cat.mode == 'meow-once'
    dm.save_settings(sound=True); cat.prefs = dm.settings(); pump(app, 1.0)
    # Right click: petted, purrs, hearts.
    cat.pet(); pump(app, 0.4)
    checks['right_click_pets_with_purr'] = time.monotonic() < cat.pet_until and 'purr' in str(sounds[-1])
    shot(app, '05b_sevme_mirlama.png', [cat.top])
    pump(app, 3.5)

    # Done: meows with "Bitti!", then goes back to sleep.
    script.value = {'kind': 'idle', 'progress': None, 'source': None, 'jobs': []}
    script.outcome = 'done'
    pump(app, 0.8)
    checks['meows_when_done'] = cat.mode == 'meow' and (cat.bubble_text() or ('',))[0] == 'Bitti!'
    shot(app, '06_bitti_miyav.png', [cat.top])
    t0 = time.time()
    while time.time() - t0 < 9 and cat.mode != 'sleep':
        pump(app, 0.1)
    checks['falls_asleep_after_done'] = cat.mode == 'sleep'
    # Snores now and then while asleep.
    from pathlib import Path as _P
    dm.snore_sounds = lambda: [_P('snore-test.wav')]
    cat.next_snore = time.monotonic() - 1; pump(app, 0.4)
    checks['snores_while_asleep'] = any('snore' in x for x in sounds)
    cat.pet(); pump(app, 0.3)
    checks['petting_while_asleep_keeps_it_asleep'] = cat.mode == 'sleep' and 'purrsleepy' in sounds[-1]
    shot(app, '06b_uykuda_sevme.png', [cat.top])
    pump(app, 3.6)

    # Error.
    script.value = {'kind': 'downloading', 'progress': None, 'source': 'download', 'jobs': []}
    pump(app, 4)
    script.value = {'kind': 'idle', 'progress': None, 'source': None, 'jobs': []}
    script.outcome = 'error'
    pump(app, 0.8)
    checks['error_bubble'] = cat.mode == 'sad' and (cat.bubble_text() or ('',))[0] == 'Bir sorun çıktı'
    shot(app, '07_hata.png', [cat.top])
    t0 = time.time()
    while time.time() - t0 < 9 and cat.mode != 'sleep':
        pump(app, 0.1)

    # Wander: walks/runs and jumps between interface elements.
    dm.save_settings(roam=True); cat.prefs = dm.settings()
    perches = cat.perches()
    notes['perch_count'] = len(perches)
    checks['finds_interface_edges_to_stand_on'] = len(perches) >= 4
    cat.wake(cat.roam_plan()); seen = set(); positions = []
    t0 = time.time(); n = 0
    while time.time() - t0 < 14:
        pump(app, 0.1); seen.add(cat.mode); positions.append(tuple(int(v) for v in cat.feet))
        if cat.mode in ('walk', 'run') and n < 2:
            shot(app, f'08_geziniyor_{n}.png', [cat.top]); n += 1
    notes['wander_modes'] = sorted(seen)
    checks['wanders_by_walking_or_running'] = bool({'walk', 'run'} & seen)
    checks['moves_while_wandering'] = len(set(positions)) > 5
    # A jump to another element.
    here = cat.feet
    others = [p for p in cat.perches() if abs(p[0] - here[1]) > 40 and p[0] > cat.size[1] * 3]
    others.sort(key=lambda p: abs(p[0] - (here[1] - 150)))
    if others:
        py, a, b = others[0][:3]
        cat.queue = []; cat.start_jump(int((a + b) / 2), py)
        heights = []; t0 = time.time(); k = 0
        while time.time() - t0 < 1.5 and cat.mode == 'jump':
            pump(app, 0.05); heights.append(cat.feet[1])
            if k == 4:
                shot(app, '09_zipliyor.png', [cat.top])
            k += 1
        checks['jump_follows_an_arc'] = bool(heights) and min(heights) < min(here[1], py) - 5
        checks['jump_stays_inside_window'] = bool(heights) and min(heights) >= cat.size[1]
        checks['jump_lands_on_target'] = abs(cat.feet[1] - py) < 3
    else:
        checks['jump_follows_an_arc'] = False; checks['jump_lands_on_target'] = False
    dm.save_settings(roam=False); cat.prefs = dm.settings()

    # Drag and drop: lands on the element below and remembers the spot.
    pump(app, 1)
    start = cat.feet
    cat.press(SimpleNamespace(x_root=500, y_root=500))
    cat.motion(SimpleNamespace(x_root=300, y_root=380)); pump(app, 0.2)
    checks['drag_moves_the_cat'] = abs(cat.feet[0] - (start[0] - 200)) < 3
    cat.release(SimpleNamespace(x_root=300, y_root=380))
    t0 = time.time()
    while time.time() - t0 < 3 and cat.mode == 'fall':
        pump(app, 0.05)
    checks['drop_lands_on_an_element'] = any(abs(cat.feet[1] - p[0]) < 3 for p in cat.perches())
    checks['drop_is_remembered'] = dm.settings()['home'] is not None
    shot(app, '10_surukle_birak.png', [cat.top])

    # Scrolling the page does not move the cat; moving the window does, with it.
    before = (cat.top.winfo_rootx(), cat.top.winfo_rooty())
    scrolled = False
    stack = [app.public_url_panel]
    while stack:
        widget = stack.pop(); stack.extend(widget.winfo_children())
        canvas = getattr(widget, '_parent_canvas', None)
        if canvas is not None and widget.winfo_ismapped():
            canvas.yview_moveto(1.0); scrolled = True
    pump(app, 0.6)
    after = (cat.top.winfo_rootx(), cat.top.winfo_rooty())
    notes['scroll_attempted'] = scrolled
    # Owner's rule (18 Dec 2026): the cat moves with the page and hops onto what stays visible.
    checks['cat_stays_visible_while_scrolling'] = cat.visible and any(abs(cat.feet[1] - p[0]) < 4 for p in cat.perches(fresh=True))
    # The cat may also walk meanwhile: compare its place inside the window with where its feet are.
    def offset():
        return (cat.top.winfo_rootx() - app.winfo_rootx() - round(cat.feet[0]),
                cat.top.winfo_rooty() - app.winfo_rooty() - round(cat.feet[1]))
    before_move = offset()
    app.geometry('1500x950+140+90'); pump(app, 1.0)
    notes['window_move_offsets'] = [before_move, offset()]
    checks['cat_follows_window_move'] = all(abs(u - v) <= 1 for u, v in zip(before_move, offset()))

    # Another cat, light theme.
    cat.set_cat('cat-2'); pump(app, 0.8)
    shot(app, '11_siyah_kedi.png', [cat.top])
    checks['other_cat_selected'] = cat.scale[1] == 'cat-2'
    app.apply_theme('light', True); cat.set_cat('cat-1'); pump(app, 2.0)
    shot(app, '12_acik_tema.png', [cat.top])
    app.apply_theme('dark', True); pump(app, 1.0)

    # Tab change (owner, 19 Dec): the cat is simply in the new tab, on a card, no detour over the rail.
    rail_edge = app.nav_frame.winfo_rootx() - app.winfo_rootx() + app.nav_frame.winfo_width()
    trips = {}
    real_jump = cat.start_jump
    for tab in ('convert', 'pixel', 'sites', 'indir'):
        jumps = []
        cat.start_jump = lambda tx, ty, widget=None, j=jumps: (j.append([int(tx), int(ty)]), real_jump(tx, ty, widget))[1]
        app.sekme_degistir(tab); pump(app, 1.0)
        on_card = any(abs(cat.feet[1] - p[0]) < 4 and p[1] - 4 <= cat.feet[0] <= p[2] + 4 for p in cat.perches(fresh=True))
        trips[tab] = {'jumps': jumps, 'end': [int(v) for v in cat.feet], 'mode': cat.mode, 'on_card': on_card}
        if tab == 'convert':
            shot(app, '14_sekme_donustur.png', [cat.top])
    cat.start_jump = real_jump
    notes['tab_trips'] = trips
    checks['tab_change_no_rail_detour'] = all(not any(j[0] <= rail_edge + 10 for j in t['jumps']) for t in trips.values())
    checks['tab_change_lands_on_page'] = all(t['end'][0] > rail_edge and cat.visible for t in trips.values())
    checks['tab_change_on_a_card'] = all(t['on_card'] or t['end'][1] >= app.winfo_height() - 4 for t in trips.values())
    notes['covers_after_trip'] = cat.covers(*cat.feet)
    shot(app, '15_sekme_indir.png', [cat.top])
    # Only visible cards count as places to stand.
    notes['perch_kinds'] = sorted({type(p[3]).__name__ for p in cat.perches(fresh=True) if p[3] is not None})
    checks['perches_are_cards'] = all(cat.is_card(p[3]) for p in cat.perches(fresh=True) if p[3] is not None)
    # The Resolve button only shows with a link in the box.
    panel = app.public_url_panel
    panel.url.set(''); pump(app, 0.5)
    hidden_empty = not app.ui_polish.resolve_button.winfo_ismapped()
    panel.url.set('https://www.youtube.com/watch?v=jNQXAC9IVRw'); pump(app, 0.5)
    shown_link = app.ui_polish.resolve_button.winfo_ismapped()
    panel.url.set(''); pump(app, 0.5)
    checks['resolve_button_only_with_a_link'] = hidden_empty and shown_link and not app.ui_polish.resolve_button.winfo_ismapped()

    # Settings: the cat section with its switches, the cat picker and the credits.
    app.toggle_settings(); pump(app, 1.5)
    drawer = getattr(app, 'settings_drawer', None)
    found = texts(drawer) if drawer is not None else []
    notes['settings_cat_texts'] = [t for t in found if 'Kedi' in t or 'DudeAwesome' in t][:6]
    checks['settings_has_cat_section'] = any(t == 'Kediyi göster' for t in found) and any(t == 'Kedi sesleri' for t in found)
    checks['settings_credits_snore_author'] = any('DudeAwesome' in t and '790281' in t for t in found)
    shot(app, '13_ayarlar_kedi.png', [cat.top])
    app.toggle_settings(); pump(app, 1.0)

    # Minimise hides it, restore shows it.
    app.iconify(); pump(app, 1.0)
    checks['hidden_when_minimised'] = not cat.visible
    app.deiconify(); pump(app, 1.5)
    checks['back_after_restore'] = cat.visible
    # Real activity source on an idle app does not crash and says idle.
    checks['real_activity_idle'] = real_activity(app)['kind'] == 'idle'
    dm.save_settings(enabled=True, cat='cat-1', roam=True, home=None)
    app.destroy()
    checks['app_closes_with_cat'] = True
except Exception:
    result['error'] = traceback.format_exc()
for f in ('_base.png',):
    try:
        os.remove(os.path.join(OUT, f))
    except OSError:
        pass
result['passed'] = bool(checks) and all(checks.values()) and 'error' not in result
with open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8') as handle:
    json.dump(result, handle, ensure_ascii=False, indent=1, default=str)
print(json.dumps(result, ensure_ascii=False, indent=1, default=str))
sys.exit(0 if result['passed'] else 1)
