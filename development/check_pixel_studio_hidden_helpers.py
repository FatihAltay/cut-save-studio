"""Screenshot and pump helpers for the hidden-desktop tab checks (PrintWindow)."""
import ctypes
import ctypes.wintypes as w
import os
import time


def grab(app, out, name):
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
    image.save(os.path.join(out, name))
    return image, (rect.left, rect.top)


def blue_in(shot, widgets):
    """Solid 2x2 blue blocks inside the given widgets (ClearType fringes are not counted)."""
    image, (left, top) = shot
    count = 0
    for widget in widgets:
        if not widget.winfo_ismapped():
            continue
        x0, y0 = widget.winfo_rootx() - left, widget.winfo_rooty() - top
        ww, wh = widget.winfo_width(), widget.winfo_height()
        box = image.crop((x0, y0, x0 + ww, y0 + wh)).load()
        for y in range(0, wh - 1, 2):
            for x in range(0, ww - 1, 2):
                if all(b > r + 40 and b > g + 40 for r, g, b in
                       (box[x, y], box[x + 1, y], box[x, y + 1], box[x + 1, y + 1])):
                    count += 1
    return count


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update(); time.sleep(0.02)
