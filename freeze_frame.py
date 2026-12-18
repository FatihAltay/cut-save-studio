"""Pixels of the Modern window itself, for the picture held over a transition.

Tab switches, the settings drawer, the theme change and other large re-layouts
are performed under a still picture of the window (desktop_ui_polish.frozen).
The picture used to come from ImageGrab (a screen grab): that also caught any
window lying over the app (the cat, a tooltip, another program) and failed
where there is no visible screen. BitBlt from the window's own device context
copies what Windows composes for this window only, whether or not it is
covered, without sending it a message. Windows only; None elsewhere.
"""
import os

SRCCOPY = 0x00CC0020


def _api():
    import ctypes
    import ctypes.wintypes as w
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    user32.GetAncestor.argtypes = [w.HWND, w.UINT]
    user32.GetAncestor.restype = w.HWND
    user32.GetDC.argtypes = [w.HWND]
    user32.GetDC.restype = w.HDC
    user32.ReleaseDC.argtypes = [w.HWND, w.HDC]
    gdi32.CreateCompatibleDC.argtypes = [w.HDC]
    gdi32.CreateCompatibleDC.restype = w.HDC
    gdi32.CreateCompatibleBitmap.argtypes = [w.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = w.HBITMAP
    gdi32.SelectObject.argtypes = [w.HDC, w.HGDIOBJ]
    gdi32.SelectObject.restype = w.HGDIOBJ
    gdi32.DeleteObject.argtypes = [w.HGDIOBJ]
    gdi32.DeleteDC.argtypes = [w.HDC]
    gdi32.BitBlt.argtypes = [w.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                             w.HDC, ctypes.c_int, ctypes.c_int, w.DWORD]
    gdi32.GetDIBits.argtypes = [w.HDC, w.HBITMAP, w.UINT, w.UINT, ctypes.c_void_p, ctypes.c_void_p, w.UINT]
    return ctypes, w, user32, gdi32


def grab(widget, x, y, width, height):
    """PIL image of (x, y, width, height) in `widget`'s top-level client area."""
    if os.name != 'nt' or width <= 0 or height <= 0:
        return None
    from PIL import Image
    ctypes, w, user32, gdi32 = _api()

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [('biSize', w.DWORD), ('biWidth', w.LONG), ('biHeight', w.LONG), ('biPlanes', w.WORD),
                    ('biBitCount', w.WORD), ('biCompression', w.DWORD), ('biSizeImage', w.DWORD),
                    ('biXPelsPerMeter', w.LONG), ('biYPelsPerMeter', w.LONG), ('biClrUsed', w.DWORD),
                    ('biClrImportant', w.DWORD)]
    toplevel = widget.winfo_toplevel()
    # The Tk toplevel window (inside the Windows frame) starts at the client
    # origin; winfo x/y of widgets are relative to it.
    inner = toplevel.winfo_id()
    dc = user32.GetDC(inner)
    if not dc:
        return None
    memory = gdi32.CreateCompatibleDC(dc)
    bitmap = gdi32.CreateCompatibleBitmap(dc, width, height)
    old = gdi32.SelectObject(memory, bitmap)
    try:
        if not gdi32.BitBlt(memory, 0, 0, width, height, dc, x, y, SRCCOPY):
            return None
        header = BITMAPINFOHEADER(); header.biSize = ctypes.sizeof(header)
        header.biWidth, header.biHeight, header.biPlanes, header.biBitCount = width, -height, 1, 32
        buffer = ctypes.create_string_buffer(width * height * 4)
        gdi32.SelectObject(memory, old); old = None
        if not gdi32.GetDIBits(memory, bitmap, 0, height, buffer, ctypes.byref(header), 0):
            return None
        return Image.frombuffer('RGB', (width, height), buffer, 'raw', 'BGRX', 0, 1).copy()
    finally:
        if old is not None:
            gdi32.SelectObject(memory, old)
        gdi32.DeleteObject(bitmap); gdi32.DeleteDC(memory); user32.ReleaseDC(inner, dc)
