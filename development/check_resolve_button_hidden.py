"""Resolve button in the real Modern app (hidden desktop, real network).

    python development/hidden_desktop.py --timeout 400 -- python development/check_resolve_button_hidden.py OUT_DIR

1. Paste, wait 10 s: only the hint shows (no title, no busy bar) although the
   link is resolved in the background; pressing Resolve shows it at once.
2. Paste and press at once: title and cover come from the quick lookup, the
   full result follows.
Writes OUT_DIR/result.json and screenshots. Exit 0 only if all checks pass.
"""
import json, os, sys, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_pixel_studio_hidden_helpers import grab, pump  # noqa: E402

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
checks = {}; result = {'checks': checks}


def until(app, condition, seconds):
    start = time.monotonic()
    while time.monotonic() - start < seconds and not condition():
        pump(app, 0.02)
    return round(time.monotonic() - start, 2)


try:
    from desktop_app import create_app
    from desktop_url_panel import text
    app = create_app(); app.geometry('1500x950+40+40'); pump(app, 3)
    panel = app.public_url_panel; polish = app.ui_polish
    checks['resolve_button_in_link_row'] = polish.resolve_button.winfo_ismapped() and \
        polish.resolve_button.master is polish.link_row_frame
    resolved = lambda url: panel.metadata is not None and panel.inspected == url and not panel.operation
    card_title = lambda: panel.card is not None and panel.card.winfo_ismapped() and str(panel.card_title.cget('text'))

    # 1: paste, wait, press.
    url1 = 'https://www.youtube.com/watch?v=aqz-KE-bpKQ'
    panel.url.set(url1); pump(app, 10)
    checks['hidden_until_pressed'] = (str(panel.status.cget('text')) == str(text('resolve_hint'))
                                      and not panel.busy_progress and not (panel.card and panel.card.winfo_ismapped()))
    checks['resolved_in_background'] = panel.session is not None and panel.session.done.is_set()
    grab(app, OUT, '01_yapistirildi_bekliyor.png')
    t = time.monotonic(); polish.resolve_button.invoke()
    result['press_to_result_seconds'] = until(app, lambda: resolved(url1) and card_title(), 10)
    checks['instant_after_wait'] = result['press_to_result_seconds'] < 0.5
    result['card_1'] = [str(panel.card_title.cget('text')), str(panel.card_note.cget('text'))]
    checks['cover_shown'] = bool(panel.card_photo)
    pump(app, 0.5); grab(app, OUT, '02_cozumle_basildi.png')

    # 2: paste and press at once.
    url2 = 'https://www.youtube.com/watch?v=R6MlUcmOul8'
    panel.url.set(url2); pump(app, 0.05)
    polish.resolve_button.invoke()
    result['press_to_title_seconds'] = until(app, card_title, 10)
    result['card_quick'] = [str(panel.card_title.cget('text')), str(panel.card_note.cget('text'))]
    checks['quick_title_under_1s'] = result['press_to_title_seconds'] < 1.0 and bool(panel.card_photo)
    grab(app, OUT, '03_hizli_ad_kapak.png')
    result['press_to_result_seconds_2'] = round(result['press_to_title_seconds'] + until(app, lambda: resolved(url2), 60), 2)
    pump(app, 0.5)
    result['card_2'] = [str(panel.card_title.cget('text')), str(panel.card_note.cget('text'))]
    checks['full_result_follows'] = resolved(url2) and ':' in result['card_2'][1]
    grab(app, OUT, '04_tamamlandi_koyu.png')
    app.theme_switch.select(); app.change_theme(); pump(app, 2.5)
    checks['card_follows_light_theme'] = str(panel.card_image.cget('background')).lower() in ('#ffffff', 'white')
    grab(app, OUT, '05_tamamlandi_acik.png')
    panel.url.set(''); pump(app, 0.5)
    checks['cleared_link_hides_card'] = not panel.card.winfo_ismapped()
    app.theme_switch.deselect(); app.change_theme(); pump(app, 1.5)
    app.destroy()
except Exception:
    result['error'] = traceback.format_exc()
result['passed'] = 'error' not in result and all(checks.values())
with open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8') as handle:
    json.dump(result, handle, ensure_ascii=False, indent=1, default=str)
sys.exit(0 if result['passed'] else 1)
