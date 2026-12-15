"""Pixel Art tab inside the real Modern app; run it through hidden_desktop.py.

    python development/hidden_desktop.py -- python development/check_pixel_studio_hidden.py OUT_DIR PHOTO

Writes OUT_DIR/result.json (checks) and PNG screenshots taken with PrintWindow,
so nothing appears on the user's monitors. Exit code 0 only if all checks pass.
"""
import ctypes
import ctypes.wintypes as w
import json
import os
import shutil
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
    image = Image.frombuffer('RGB', (width, height), buffer, 'raw', 'BGRX', 0, 1)
    image.save(os.path.join(OUT, name))
    return image, (rect.left, rect.top)


def blue_pixels(app, ps, shot):
    """Solid blue spots in the Pixel Art page and footer, outside the photo preview."""
    image, (left, top) = shot
    zone = ps.zone
    zx, zy = zone.winfo_rootx() - left, zone.winfo_rooty() - top
    zw, zh = zone.winfo_width(), zone.winfo_height()
    count = 0
    for root in (ps.panel._parent_frame, ps.footer):
        x0, y0 = root.winfo_rootx() - left, root.winfo_rooty() - top
        box = image.crop((x0, y0, x0 + root.winfo_width(), y0 + root.winfo_height())).load()
        for y in range(0, root.winfo_height(), 2):
            for x in range(0, root.winfo_width(), 2):
                if zx <= x0 + x < zx + zw and zy <= y0 + y < zy + zh:
                    continue
                # A solid 2x2 blue block: ClearType's 1 px colour fringe on
                # grey text (also on Convert) is not counted, blue text is.
                if x + 1 < root.winfo_width() and y + 1 < root.winfo_height() and all(
                        b > r + 40 and b > g + 40 for r, g, b in
                        (box[x, y], box[x + 1, y], box[x, y + 1], box[x + 1, y + 1])):
                    count += 1
    return count


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update(); time.sleep(0.02)


def wait_preview(app, ps, seconds=15):
    end = time.time() + seconds
    pump(app, 0.3)
    while time.time() < end and (ps._pending is not None or ps.result is None):
        pump(app, 0.1)
    pump(app, 0.3)


def wait_saved(app, ps, seconds=60):
    end = time.time() + seconds
    pump(app, 0.2)
    while time.time() < end and ps.running:
        pump(app, 0.1)
    pump(app, 0.3)


checks = {}
result = {'checks': checks}
try:
    from desktop_app import create_app
    import modern_pixel_studio as mps
    from PIL import Image
    # A folder with two photos and one text file: the folder is expanded, the text file skipped.
    folder = os.path.join(OUT, 'girdi'); shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder)
    with Image.open(PHOTO) as source:
        source.convert('RGBA').save(os.path.join(folder, 'ikinci.png'))
        source.convert('RGB').save(os.path.join(folder, 'ucuncu.jpg'))
    with open(os.path.join(folder, 'not.txt'), 'w', encoding='utf-8') as handle:
        handle.write('görsel değil')
    app = create_app(); app.geometry('1500x950+40+40'); pump(app, 3)
    ps = app.pixel_studio
    slaves = app.nav_frame.pack_slaves()
    checks['rail_entry_under_convert'] = slaves.index(ps.rail) == slaves.index(app.f_nav_conv) + 1
    ps.open_tab(); pump(app, 2)
    checks['tab_shows_only_pixel_page'] = (ps.panel._parent_frame.winfo_ismapped() and ps.footer.winfo_ismapped()
                                           and not app.panel_indir._parent_frame.winfo_ismapped()
                                           and not app.panel_convert._parent_frame.winfo_ismapped())
    checks['indicator_monochrome'] = str(ps.indicator.cget('fg_color')).lower() == mps.palette(app)['text'].lower()
    checks['drop_target_registered'] = ps.drop is not None
    checks['no_background_removal_option'] = not hasattr(ps, 'remove_bg') and 'remove_background' not in ps.options()
    checks['save_disabled_without_photo'] = str(ps.save.cget('state')) == 'disabled'
    shot = grab(app, '01_bos_koyu.png')
    result['blue_empty_dark'] = blue_pixels(app, ps, shot)
    # The drop callback is what tkinterdnd2 calls with the dropped paths.
    ps.drop.callback([PHOTO, folder]); wait_preview(app, ps)
    checks['queue_from_drop_and_folder'] = len(ps.items) == 3
    checks['skipped_non_image'] = '1' in str(ps.status.cget('text'))
    checks['default_is_48x64'] = ps.result is not None and ps.result.size == (48, 64)
    checks['save_counts_queue'] = str(ps.save.cget('state')) == 'normal' and '3' in str(ps.save.cget('text'))
    shot = grab(app, '02_kuyruk_koyu.png')
    result['blue_queue_dark'] = blue_pixels(app, ps, shot)
    sizes = {}
    for value in mps.preset_values()[:-1]:
        ps.size.set(value); ps.size_changed(); ps.result = None; wait_preview(app, ps)
        sizes[value] = list(ps.result.size) if ps.result is not None else None
    result['preset_sizes'] = sizes
    checks['every_preset_exact'] = all(tuple(v or ()) == mps.size_for(k) for k, v in sizes.items())
    grab(app, '03_ekran_koyu.png')
    ps.size.set(mps.CUSTOM); ps.size_changed()
    ps.custom_w.delete(0, 'end'); ps.custom_w.insert(0, '20'); ps.custom_h.delete(0, 'end'); ps.custom_h.insert(0, '30')
    ps.result = None; ps.changed(); wait_preview(app, ps)
    checks['custom_20x30'] = ps.result is not None and ps.result.size == (20, 30)
    ps.custom_w.delete(0, 'end'); ps.custom_w.insert(0, '3'); ps.changed(); pump(app, 0.6)
    checks['bad_custom_blocks_save'] = str(ps.save.cget('state')) == 'disabled' and bool(str(ps.status.cget('text')))
    ps.size.set('32×32'); ps.size_changed(); ps.outline.select(); ps.result = None; ps.changed(); wait_preview(app, ps)
    target = os.path.join(OUT, 'kayit'); shutil.rmtree(target, ignore_errors=True)
    ps.folder = target
    ps.save_all(); wait_saved(app, ps)
    files = sorted(os.listdir(target)) if os.path.isdir(target) else []
    result['saved_first'] = files
    exact = True
    for name in files:
        with Image.open(os.path.join(target, name)) as saved:
            alpha = saved.convert('RGBA').getchannel('A').histogram()
            exact = exact and saved.format == 'PNG' and saved.size == (32, 32) and sum(alpha[1:255]) == 0
    checks['queue_saved_all_exact'] = len(files) == 3 and exact and all(i.state == 'done' for i in ps.items)
    checks['nothing_left_to_save'] = str(ps.save.cget('state')) == 'disabled'
    ps.dither.select(); ps.changed(); pump(app, 0.5)
    ps.save_all(); wait_saved(app, ps)
    files = sorted(os.listdir(target))
    result['saved_second'] = files
    checks['second_run_never_overwrites'] = len(files) == 6
    grab(app, '04_kaydedildi_koyu.png')
    app.theme_switch.select(); app.change_theme(); pump(app, 2.5)
    shot = grab(app, '05_kuyruk_acik.png')
    result['blue_queue_light'] = blue_pixels(app, ps, shot)
    checks['light_indicator_monochrome'] = str(ps.indicator.cget('fg_color')).lower() == mps.palette(app)['text'].lower()
    checks['no_blue_pixels'] = result['blue_empty_dark'] == 0 and result['blue_queue_dark'] == 0 and result['blue_queue_light'] == 0
    first = ps.items[0]
    ps.remove(first); pump(app, 0.5)
    checks['remove_row'] = len(ps.items) == 2 and first not in ps.items and ps.selected in ps.items
    app.sekme_degistir('indir'); pump(app, 1)
    checks['leaving_tab_hides_page'] = (not ps.panel._parent_frame.winfo_ismapped() and not ps.footer.winfo_ismapped()
                                        and app.service_selected == 'indir'
                                        and str(ps.indicator.cget('fg_color')) == 'transparent')
    ps.open_tab(); pump(app, 1)
    ps.clear_queue(); pump(app, 0.5)
    checks['clear_queue'] = not ps.items and str(ps.save.cget('state')) == 'disabled' and not ps.clear.winfo_ismapped()
    grab(app, '06_bos_acik.png')
    app.theme_switch.deselect(); app.change_theme(); pump(app, 1.5)
    app.destroy()
except Exception:
    result['error'] = traceback.format_exc()
result['passed'] = 'error' not in result and all(checks.values())
with open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8') as handle:
    json.dump(result, handle, ensure_ascii=False, indent=1, default=str)
sys.exit(0 if result['passed'] else 1)
