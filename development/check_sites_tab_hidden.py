"""Supported sites tab inside the real Modern app; run it through hidden_desktop.py.

    python development/hidden_desktop.py -- python development/check_sites_tab_hidden.py OUT_DIR

Writes OUT_DIR/result.json and PrintWindow screenshots (nothing on the user's
monitors). Exit code 0 only if all checks pass.
"""
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_pixel_studio_hidden_helpers import grab, pump, blue_in  # noqa: E402

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
checks = {}
result = {'checks': checks}
try:
    from desktop_app import create_app
    import modern_supported_sites as mss
    app = create_app(); app.geometry('1500x950+40+40'); pump(app, 3)
    tab = app.sites_tab; data = tab.data
    slaves = app.nav_frame.pack_slaves()
    checks['rail_entry_under_pixel_art'] = slaves.index(tab.rail) == slaves.index(app.pixel_studio.rail) + 1
    tab.open_tab(); pump(app, 2)
    checks['tab_shows_only_sites_page'] = (tab.panel._parent_frame.winfo_ismapped()
                                           and not app.panel_indir._parent_frame.winfo_ismapped()
                                           and not app.pixel_studio.panel._parent_frame.winfo_ismapped())
    checks['indicator_monochrome'] = str(tab.indicator.cget('fg_color')).lower() == mss.palette(app)['text'].lower()
    images = tab.popular.find_withtype('image') if hasattr(tab.popular, 'find_withtype') else [
        i for i in tab.popular.find_all() if tab.popular.type(i) == 'image']
    logos = sum(1 for site in data['popular'] if site['slug'])
    checks['every_popular_logo_drawn'] = len(images) == logos
    first = min(images, key=lambda i: tab.popular.coords(i)[1] * 10000 + tab.popular.coords(i)[0])
    checks['youtube_first_top_left'] = tab.popular.coords(first)[0] < 100 and data['popular'][0]['name'] == 'YouTube'
    names = [tab.others.itemcget(i, 'text') for i in tab.others.find_all()]
    checks['all_other_sites_listed'] = len(names) == len(data['others'])
    checks['no_adult_or_refusal_entries'] = not any(n.lower() in ('piracy', 'drm', 'generic') or 'porn' in n.lower()
                                                     for n in data['others'])
    result['counts'] = {'popular': len(data['popular']), 'logos': logos, 'others': len(data['others'])}
    shot = grab(app, OUT, '01_siteler_koyu.png')
    result['blue_dark'] = blue_in(shot, [tab.heading, tab.search, tab.others_title, tab.others, tab.note])
    tab.panel._parent_canvas.yview_moveto(1.0); pump(app, 1)
    grab(app, OUT, '02_siteler_koyu_alt.png')
    tab.panel._parent_canvas.yview_moveto(0.0)
    tab.search.insert(0, 'tube'); tab.filter(); pump(app, 1)
    visible = [tab.others.itemcget(i, 'text') for i in tab.others.find_all()]
    checks['search_filters'] = 0 < len(visible) < len(data['others']) and all('tube' in v.lower() for v in visible)
    grab(app, OUT, '03_arama_tube.png')
    tab.search.delete(0, 'end'); tab.search.insert(0, 'zzzzqq'); tab.filter(); pump(app, 1)
    checks['no_result_message'] = not tab.popular.winfo_ismapped() and any(
        tab.others.itemcget(i, 'text') for i in tab.others.find_all())
    tab.search.delete(0, 'end'); tab.filter(); pump(app, 1)
    checks['search_cleared_restores'] = tab.popular.winfo_ismapped() and len(tab.others.find_all()) == len(data['others'])
    app.theme_switch.select(); app.change_theme(); pump(app, 2.5)
    shot = grab(app, OUT, '04_siteler_acik.png')
    result['blue_light'] = blue_in(shot, [tab.heading, tab.search, tab.others_title, tab.others, tab.note])
    checks['light_indicator_monochrome'] = str(tab.indicator.cget('fg_color')).lower() == mss.palette(app)['text'].lower()
    checks['no_blue_outside_logos'] = result['blue_dark'] == 0 and result['blue_light'] == 0
    app.geometry('900x800+40+40'); pump(app, 2)
    grab(app, OUT, '05_dar_acik.png')
    app.sekme_degistir('convert'); pump(app, 1.5)
    grab(app, OUT, '06_donustur_acik.png')
    checks['leaving_tab_hides_page'] = (not tab.panel._parent_frame.winfo_ismapped()
                                        and str(tab.indicator.cget('fg_color')) == 'transparent')
    app.geometry('1500x950+40+40'); tab.open_tab(); pump(app, 1.5)
    app.theme_switch.deselect(); app.change_theme(); pump(app, 2)
    app.sekme_degistir('convert'); pump(app, 1.5)
    grab(app, OUT, '07_donustur_koyu.png')
    app.destroy()
except Exception:
    result['error'] = traceback.format_exc()
result['passed'] = 'error' not in result and all(checks.values())
with open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8') as handle:
    json.dump(result, handle, ensure_ascii=False, indent=1, default=str)
sys.exit(0 if result['passed'] else 1)
