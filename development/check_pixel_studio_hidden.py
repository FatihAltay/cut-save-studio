"""Pixel Art tab inside the real Modern app; run it through hidden_desktop.py.

    python development/hidden_desktop.py -- python development/check_pixel_studio_hidden.py OUT_DIR PHOTO

Writes OUT_DIR/result.json (checks) and PNG screenshots taken with PrintWindow,
so nothing appears on the user's monitors. Exit code 0 only if all checks pass.
"""
import ctypes
import ctypes.wintypes as w
import json
import os
import sys
import time
import traceback

OUT, PHOTO = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)


def grab(app, name):
    from PIL import Image
    user, gdi = ctypes.windll.user32, ctypes.windll.gdi32
    hwnd = user.GetAncestor(app.winfo_id(), 2)
    rect = w.RECT(); user.GetWindowRect(hwnd, ctypes.byref(rect))
    width, height = rect.right - rect.left, rect.bottom - rect.top
    window_dc = user.GetWindowDC(hwnd); memory = gdi.CreateCompatibleDC(window_dc)
    bitmap = gdi.CreateCompatibleBitmap(window_dc, width, height); gdi.SelectObject(memory, bitmap)
    user.PrintWindow(hwnd, memory, 2)

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [('biSize', w.DWORD), ('biWidth', w.LONG), ('biHeight', w.LONG), ('biPlanes', w.WORD),
                    ('biBitCount', w.WORD), ('biCompression', w.DWORD), ('biSizeImage', w.DWORD),
                    ('biXPelsPerMeter', w.LONG), ('biYPelsPerMeter', w.LONG), ('biClrUsed', w.DWORD),
                    ('biClrImportant', w.DWORD)]
    header = BITMAPINFOHEADER(); header.biSize = ctypes.sizeof(header)
    header.biWidth, header.biHeight, header.biPlanes, header.biBitCount = width, -height, 1, 32
    buffer = ctypes.create_string_buffer(width * height * 4)
    gdi.GetDIBits(memory, bitmap, 0, height, buffer, ctypes.byref(header), 0)
    gdi.DeleteObject(bitmap); gdi.DeleteDC(memory); user.ReleaseDC(hwnd, window_dc)
    Image.frombuffer('RGB', (width, height), buffer, 'raw', 'BGRX', 0, 1).save(os.path.join(OUT, name))


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update(); time.sleep(0.02)


def wait_result(app, ps, seconds=10):
    end = time.time() + seconds
    while time.time() < end and (ps._done is not None or ps._pending is not None or ps.result is None):
        pump(app, 0.1)
    pump(app, 0.3)


checks = {}
result = {'checks': checks}
try:
    from desktop_app import create_app
    import modern_pixel_studio as mps
    app = create_app(); pump(app, 3)
    ps = app.pixel_studio
    slaves = app.nav_frame.pack_slaves()
    checks['rail_entry_under_convert'] = slaves.index(ps.rail) == slaves.index(app.f_nav_conv) + 1
    ps.open_tab(); pump(app, 1.5)
    checks['tab_shows_only_pixel_panel'] = (ps.panel._parent_frame.winfo_ismapped()
                                            and not app.panel_indir._parent_frame.winfo_ismapped()
                                            and not app.panel_convert._parent_frame.winfo_ismapped())
    checks['save_disabled_without_photo'] = str(ps.save.cget('state')) == 'disabled'
    grab(app, '01_bos_koyu.png')
    ps.load(PHOTO); ps.remove_bg.select(); ps._done = None; ps.changed(); wait_result(app, ps)
    checks['default_is_48x64'] = ps.result is not None and ps.result.size == (48, 64)
    grab(app, '02_karakter_koyu.png')
    sizes = {}
    for value in mps.preset_values()[:-1]:
        ps.size.set(value); ps.size_changed(); ps.result = None; wait_result(app, ps)
        sizes[value] = list(ps.result.size) if ps.result is not None else None
    result['preset_sizes'] = sizes
    checks['every_preset_exact'] = all(tuple(v or ()) == mps.size_for(k) for k, v in sizes.items())
    grab(app, '03_ekran_koyu.png')
    ps.size.set(mps.CUSTOM); ps.size_changed()
    ps.custom_w.delete(0, 'end'); ps.custom_w.insert(0, '20'); ps.custom_h.delete(0, 'end'); ps.custom_h.insert(0, '30')
    ps.result = None; ps.changed(); wait_result(app, ps)
    checks['custom_20x30'] = ps.result is not None and ps.result.size == (20, 30)
    ps.custom_w.delete(0, 'end'); ps.custom_w.insert(0, '3'); ps.changed(); pump(app, 0.6)
    checks['bad_custom_blocks_save'] = str(ps.save.cget('state')) == 'disabled' and bool(str(ps.status.cget('text')))
    ps.size.set('32×32'); ps.size_changed(); ps.outline.select(); ps.result = None; ps.changed(); wait_result(app, ps)
    target = os.path.join(OUT, 'kayit_testi')
    mps.filedialog.asksaveasfilename = lambda **kwargs: target
    ps.save_png()
    from PIL import Image
    with Image.open(target + '.png') as saved:
        alpha = saved.convert('RGBA').getchannel('A').histogram()
        checks['saved_png_exact_binary_alpha'] = (saved.format == 'PNG' and saved.size == (32, 32)
                                                  and sum(alpha[1:255]) == 0)
    ps.size.set('48×64 (karakter)'); ps.size_changed(); ps.result = None; wait_result(app, ps)
    app.theme_switch.select(); app.change_theme(); pump(app, 2.5)
    labels = ps.save._text_label.cget('background'), ps.choose._text_label.cget('background')
    checks['light_theme_labels_on_own_fill'] = (labels[0].lower() == str(ps.save.cget('fg_color')).lower()
                                                and labels[1].lower() == str(ps.choose.cget('fg_color')).lower())
    grab(app, '04_karakter_acik.png')
    app.sekme_degistir('indir'); pump(app, 1)
    checks['leaving_tab_hides_panel'] = (not ps.panel._parent_frame.winfo_ismapped()
                                         and app.service_selected == 'indir'
                                         and str(ps.indicator.cget('fg_color')) == 'transparent')
    ps.open_tab(); pump(app, 1)
    app.theme_switch.deselect(); app.change_theme(); pump(app, 1.5)
    checks['no_restyle_error'] = getattr(ps, 'restyle_error', None) is None
    app.destroy()
except Exception:
    result['error'] = traceback.format_exc()
result['passed'] = 'error' not in result and all(checks.values())
with open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8') as handle:
    json.dump(result, handle, ensure_ascii=False, indent=1, default=str)
sys.exit(0 if result['passed'] else 1)
