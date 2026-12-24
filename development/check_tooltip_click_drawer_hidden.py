"""Tooltip, click-on-release and settings drawer reuse in the real Modern app.

    python development/hidden_desktop.py -- python development/check_tooltip_click_drawer_hidden.py OUT_DIR

The hidden desktop has no mouse: the pointer position the tooltip reads is
replaced, and presses/releases are generated on the label. Exit 0 if all pass.
"""
import json, os, sys, time, traceback

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
checks, result = {}, {}


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update(); time.sleep(0.01)


try:
    import StudioPro
    StudioPro.SETTINGS_FILE = os.path.join(OUT, 'settings.json')
    StudioPro.HISTORY_FILE = os.path.join(OUT, 'history.json')
    from desktop_app import create_app
    app = create_app(); app.ui_polish.WARM_DRAWER_IDLE_S = float('inf'); app.geometry('1302x912+40+40'); pump(app, 5)
    # (WARM_DRAWER_IDLE_S: the app prepares the drawer while idle; here the first build is measured.)
    panel = app.public_url_panel
    label = panel.folder_label
    tips = [t for t in (app.ui_polish.tooltips or {}).values() if getattr(t, 'widget', None) is label] \
        if isinstance(getattr(app.ui_polish, 'tooltips', None), dict) else []
    import ui_tooltip
    tip = tips[0] if tips else ui_tooltip.Tooltip(label, lambda: 'Klasör yolu')  # same class the app uses
    result['app_tooltip_found'] = bool(tips)
    inside = [True]

    def pointer():
        x, y = label.winfo_rootx() + 5, label.winfo_rooty() + 5
        return (x, y) if inside[0] else (x + 2000, y + 2000)
    label.winfo_pointerxy = pointer
    tip.schedule(); pump(app, 0.8)
    checks['tooltip_shows_on_hover'] = tip.window is not None and bool(tip.window.winfo_exists())
    inside[0] = False; pump(app, 0.5)
    checks['tooltip_hides_when_pointer_leaves_without_leave_event'] = tip.window is None
    inside[0] = True; tip.schedule(); pump(app, 0.8)
    shown = tip.window is not None
    app.geometry('1302x912+140+90'); pump(app, 0.6)
    checks['tooltip_hides_when_window_moves'] = shown and tip.window is None
    inside[0] = False; tip.schedule(); pump(app, 0.8)
    checks['tooltip_not_shown_if_pointer_already_gone'] = tip.window is None

    # The rail's bottom button (Settings): its tip stays inside the window.
    gear = app.btn_settings
    gear_tip = (getattr(app.ui_polish, 'tooltips', {}) or {}).get(gear)
    if gear_tip is not None:
        gear.winfo_pointerxy = lambda: (gear.winfo_rootx() + 4, gear.winfo_rooty() + 4)
        gear_tip.schedule(); pump(app, 0.9)
        window = gear_tip.window
        if window is not None:
            bottom = window.winfo_rooty() + window.winfo_height()
            result['gear_tip'] = [window.winfo_rootx(), window.winfo_rooty(), bottom, app.winfo_rooty() + app.winfo_height()]
            checks['bottom_tip_inside_window'] = bottom <= app.winfo_rooty() + app.winfo_height()
        else:
            checks['bottom_tip_inside_window'] = False
        gear.winfo_pointerxy = lambda: (0, 0)
        pump(app, 0.4)
        checks['bottom_tip_hides'] = gear_tip.window is None
    opened = []
    os.startfile = lambda path: opened.append(path)
    target = getattr(label, '_label', None) or getattr(label, '_text_label', None) or label  # a real click lands on the text inside
    x, y = target.winfo_rootx() + 5, target.winfo_rooty() + 5
    target.event_generate('<ButtonPress-1>', x=5, y=5, rootx=x, rooty=y, when='now')
    target.event_generate('<ButtonRelease-1>', x=205, y=5, rootx=x + 200, rooty=y, when='now')
    pump(app, 0.2)
    checks['drag_off_label_does_not_open'] = opened == []
    target.event_generate('<ButtonPress-1>', x=5, y=5, rootx=x, rooty=y, when='now')
    pump(app, 0.1)
    checks['press_alone_does_not_open'] = opened == []
    target.event_generate('<ButtonRelease-1>', x=6, y=5, rootx=x + 1, rooty=y, when='now')
    pump(app, 0.2)
    checks['click_opens_once'] = len(opened) == 1

    times = []
    for _ in range(2):
        t = time.perf_counter(); app.toggle_settings(); pump(app, 0.05); times.append(round((time.perf_counter() - t) * 1000))
        drawer = app.settings_drawer
        checks.setdefault('drawer_shown', True)
        checks['drawer_shown'] = checks['drawer_shown'] and drawer is not None and drawer.winfo_manager() == 'grid'
        pump(app, 1.0)
        app.toggle_settings(); pump(app, 0.5)
    result['open_ms'] = times
    checks['drawer_closed'] = app.settings_drawer is None
    checks['second_open_reuses'] = times[1] < times[0] * 0.6
    # A change the drawer shows: rebuilt, not reused.
    app.hedef_klasor = os.path.join(OUT, 'baska')
    t = time.perf_counter(); app.toggle_settings(); pump(app, 0.05)
    result['open_after_change_ms'] = round((time.perf_counter() - t) * 1000)
    checks['rebuilt_after_change'] = result['open_after_change_ms'] > times[1] * 2
    app.toggle_settings(); pump(app, 0.3)
    app.destroy()
except Exception:
    result['error'] = traceback.format_exc()
result['checks'] = checks
result['passed'] = 'error' not in result and bool(checks) and all(checks.values())
json.dump(result, open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
sys.exit(0 if result['passed'] else 1)
