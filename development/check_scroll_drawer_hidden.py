"""Wheel step, scrollbar and settings drawer on every Modern page; run through hidden_desktop.py.

    python development/hidden_desktop.py -- python development/check_scroll_drawer_hidden.py OUT_DIR

For each page (Download, Convert, Pixel Art, Supported sites, Settings drawer)
one wheel notch (delta -120) is sent to a widget inside the page and one to the
page's empty canvas; the pixels moved and whether the page hit its end are
recorded. The scrollbar is filmed at rest, with the pointer over its strip
(modern_smooth_scroll.pointer is replaced; the hidden desktop has no mouse) and
on a page whose content fits. With the drawer open the active page's right
edge is measured: the drawer must not cover it. Results: OUT_DIR/result.json
and PNG screenshots (PrintWindow).
"""
import json
import os
import sys
import time
import traceback

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
result = {'pages': {}, 'drawer': {}, 'bar': {}}


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update(); time.sleep(0.01)


try:
    import desktop_mascot
    desktop_mascot.SUPPORTED = False
    import StudioPro
    os.makedirs(os.path.join(OUT, 'state'), exist_ok=True)
    StudioPro.SETTINGS_FILE = os.path.join(OUT, 'state', 'settings.json')
    StudioPro.HISTORY_FILE = os.path.join(OUT, 'state', 'history.json')
    from desktop_app import create_app
    from development.check_pixel_studio_hidden_helpers import grab
    import localized_widgets as lw
    app = create_app()
    app.geometry('1500x950+40+40')
    pump(app, 5)
    smooth = getattr(app, 'smooth_scroll', None)
    result['smooth_scroll_installed'] = smooth is not None

    def scrollframes(root):
        found = []
        stack = [root]
        while stack:
            w = stack.pop()
            if isinstance(w, lw._ctk.CTkScrollableFrame):
                found.append(w)
            stack.extend(w.winfo_children())
        return found

    def page_frame(tab):
        if tab == 'indir':
            return app.public_url_panel.body
        if tab == 'convert':
            return app.panel_convert
        if tab == 'pixel':
            return app.pixel_studio.panel
        if tab == 'sites':
            return app.sites_tab.panel
        drawer = app.settings_drawer
        return scrollframes(drawer)[0]

    def open_tab(tab):
        if tab == 'pixel':
            app.sekme_degistir('pixel')
        elif tab == 'sites':
            app.sekme_degistir('sites')
        else:
            app.sekme_degistir(tab)
        pump(app, 1.2)

    def deepest(frame):
        """A label well inside the page (not the canvas)."""
        best = None
        stack = [frame]
        while stack:
            w = stack.pop()
            if w.winfo_ismapped() and w.winfo_class() in ('Label', 'Canvas') and w is not frame._parent_canvas:
                best = w
            stack.extend(w.winfo_children())
        return best or frame

    def offset(canvas):
        return int(canvas.canvasy(0))

    def notch(canvas, widget, delta=-120, wait=0.5):
        canvas.yview_moveto(0); pump(app, 0.3)
        before = offset(canvas)
        x, y = widget.winfo_rootx() + 5, widget.winfo_rooty() + 5
        widget.event_generate('<MouseWheel>', delta=delta, x=5, y=5, rootx=x, rooty=y, when='now')
        pump(app, wait)
        top, bottom = canvas.yview()
        return {'moved_px': offset(canvas) - before, 'at_end': bottom >= 0.999, 'yview': [round(top, 3), round(bottom, 3)]}

    def measure(name, tab):
        frame = page_frame(tab)
        canvas = frame._parent_canvas
        top, bottom = canvas.yview()
        view = canvas.winfo_height()
        total = round(view / max(1e-6, bottom - top))
        page = {'view_px': view, 'content_px': total, 'scroll_range_px': max(0, total - view)}
        page['notch_on_content'] = notch(canvas, deepest(frame))
        page['notch_on_canvas'] = notch(canvas, canvas)
        page['touchpad_delta_15'] = notch(canvas, deepest(frame), delta=-15)
        canvas.yview_moveto(0); pump(app, 0.3)
        result['pages'][name] = page
        print(name, page, flush=True)

    def bar_shots(name, tab, theme):
        frame = page_frame(tab)
        bar = frame._scrollbar
        pump(app, 1.4)  # the bar shown by the wheel notches above fades out
        grab(app, OUT, f'cubuk_normal_{name}_{theme}.png')
        entry = {'mapped_at_rest': bool(bar.winfo_ismapped())}
        if smooth is not None:
            smooth.pointer = lambda frame=frame: (frame._parent_frame.winfo_rootx() + frame._parent_frame.winfo_width() - 4,
                                                  frame._parent_frame.winfo_rooty() + 200)
            pump(app, 0.6)
            grab(app, OUT, f'cubuk_ustunde_{name}_{theme}.png')
            entry.update(shown_on_hover=bool(bar.winfo_ismapped()), fits=smooth.fits(frame),
                         button_color=str(bar.cget('button_color')))
            smooth.pointer = smooth.real_pointer
            pump(app, 0.8)
            entry['hidden_after_leave'] = not bar.winfo_ismapped()
        result['bar'][f'{name}_{theme}'] = entry

    for name, tab in (('indir', 'indir'), ('donustur', 'convert'), ('piksel', 'pixel'), ('siteler', 'sites')):
        open_tab(tab)
        measure(name, tab)
        bar_shots(name, tab, 'koyu')
    app.theme_switch.select(); app.change_theme(); pump(app, 2.5)
    for name, tab in (('indir', 'indir'), ('donustur', 'convert'), ('siteler', 'sites')):
        open_tab(tab)
        bar_shots(name, tab, 'acik')
    open_tab('indir')
    app.toggle_settings(); pump(app, 1.5)
    grab(app, OUT, 'ayarlar_acik_indir_acik_tema.png')
    app.toggle_settings(); pump(app, 0.8)
    app.theme_switch.deselect(); app.change_theme(); pump(app, 2.5)
    for name, tab in (('donustur', 'convert'), ('piksel', 'pixel'), ('siteler', 'sites')):
        open_tab(tab)
        app.toggle_settings(); pump(app, 1.2)
        right = app.orta_kapsayici.winfo_rootx() + app.orta_kapsayici.winfo_width()
        result['drawer'][f'overlap_px_{name}'] = max(0, right - app.settings_drawer.winfo_rootx())
        grab(app, OUT, f'ayarlar_acik_{name}.png')
        app.toggle_settings(); pump(app, 0.6)
    # Settings drawer over (or beside) the Download page.
    open_tab('indir')
    panel_root = app.orta_kapsayici
    before_right = panel_root.winfo_rootx() + panel_root.winfo_width()
    app.toggle_settings(); pump(app, 1.5)
    drawer = app.settings_drawer
    after_right = panel_root.winfo_rootx() + panel_root.winfo_width()
    result['drawer'] = {**result['drawer'], 'page_right_before': before_right, 'page_right_open': after_right,
                        'drawer_left': drawer.winfo_rootx(), 'drawer_width': drawer.winfo_width(),
                        'overlap_px': max(0, after_right - drawer.winfo_rootx()),
                        'manager': drawer.winfo_manager()}
    grab(app, OUT, 'ayarlar_acik_indir.png')
    measure('ayarlar', 'drawer')
    app.toggle_settings(); pump(app, 1.0)
    result['drawer']['page_right_closed'] = panel_root.winfo_rootx() + panel_root.winfo_width()
    print(result['drawer'], flush=True)
    app.destroy()
except Exception:
    result['error'] = traceback.format_exc()
with open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8') as handle:
    json.dump(result, handle, ensure_ascii=False, indent=1)
