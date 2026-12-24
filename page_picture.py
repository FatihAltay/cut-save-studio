"""A still picture held over the Modern window while it changes (Windows).

The picture window is a native layered popup filled with UpdateLayeredWindow:
position, size, pixels and opacity change in one step, so it never shows an
unpainted (black) or half-placed state, and nothing has to run the Tk event
loop to paint it. It never takes the focus. The mouse passes through it only
where the page underneath is the one it shows.

Pictures are bitmaps copied from the window's own device context (see
freeze_frame) and stay in GDI memory: showing one takes a few milliseconds.
`Shot.image()` converts to PIL for tests only.
"""
import os
import zlib

SUPPORTED = os.name == 'nt'
WS_POPUP = 0x80000000
WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x80000, 0x20, 0x80, 0x08000000
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE, SWP_SHOWWINDOW = 0x1, 0x2, 0x10, 0x40
SWP_HIDEWINDOW, SWP_NOZORDER, SWP_NOOWNERZORDER = 0x80, 0x4, 0x200
SS_NOTIFY, GWL_EXSTYLE = 0x100, -20
SRCCOPY, ULW_ALPHA = 0x00CC0020, 2
GA_ROOT = 2

if SUPPORTED:
    import ctypes
    import ctypes.wintypes as w
    # Private handles: argtypes set here never affect other modules' windll.
    user32 = ctypes.WinDLL('user32')
    gdi32 = ctypes.WinDLL('gdi32')
    dwmapi = ctypes.WinDLL('dwmapi')

    class BLENDFUNCTION(ctypes.Structure):
        _fields_ = [('BlendOp', ctypes.c_ubyte), ('BlendFlags', ctypes.c_ubyte),
                    ('SourceConstantAlpha', ctypes.c_ubyte), ('AlphaFormat', ctypes.c_ubyte)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [('biSize', w.DWORD), ('biWidth', w.LONG), ('biHeight', w.LONG), ('biPlanes', w.WORD),
                    ('biBitCount', w.WORD), ('biCompression', w.DWORD), ('biSizeImage', w.DWORD),
                    ('biXPelsPerMeter', w.LONG), ('biYPelsPerMeter', w.LONG), ('biClrUsed', w.DWORD),
                    ('biClrImportant', w.DWORD)]

    def _declare(library, name, result, *arguments):
        function = getattr(library, name)
        function.restype, function.argtypes = result, arguments
        return function
    _declare(user32, 'GetAncestor', w.HWND, w.HWND, w.UINT)
    _declare(user32, 'GetDC', w.HDC, w.HWND)
    _declare(user32, 'GetDCEx', w.HDC, w.HWND, w.HANDLE, w.DWORD)
    _declare(user32, 'ReleaseDC', ctypes.c_int, w.HWND, w.HDC)
    _declare(user32, 'ClientToScreen', w.BOOL, w.HWND, ctypes.POINTER(w.POINT))
    _declare(user32, 'CreateWindowExW', w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int,
             ctypes.c_int, ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID)
    _declare(user32, 'SetWindowLongW', w.LONG, w.HWND, ctypes.c_int, w.LONG)
    _declare(user32, 'GetWindow', w.HWND, w.HWND, w.UINT)
    _declare(user32, 'GetWindowLongW', w.LONG, w.HWND, ctypes.c_int)
    _declare(user32, 'GetQueueStatus', w.DWORD, w.UINT)
    _declare(user32, 'IsWindow', w.BOOL, w.HWND)
    _declare(user32, 'DestroyWindow', w.BOOL, w.HWND)
    _declare(user32, 'SetWindowPos', w.BOOL, w.HWND, w.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.UINT)
    _declare(user32, 'BeginDeferWindowPos', w.HANDLE, ctypes.c_int)
    _declare(user32, 'DeferWindowPos', w.HANDLE, w.HANDLE, w.HWND, w.HWND, ctypes.c_int, ctypes.c_int,
             ctypes.c_int, ctypes.c_int, w.UINT)
    _declare(user32, 'EndDeferWindowPos', w.BOOL, w.HANDLE)
    _declare(user32, 'UpdateLayeredWindow', w.BOOL, w.HWND, w.HDC, ctypes.POINTER(w.POINT), ctypes.POINTER(w.SIZE),
             w.HDC, ctypes.POINTER(w.POINT), w.COLORREF, ctypes.POINTER(BLENDFUNCTION), w.DWORD)
    _declare(gdi32, 'CreateCompatibleDC', w.HDC, w.HDC)
    _declare(gdi32, 'CreateDIBSection', w.HBITMAP, w.HDC, ctypes.POINTER(BITMAPINFOHEADER), w.UINT,
             ctypes.POINTER(ctypes.c_void_p), w.HANDLE, w.DWORD)
    _declare(gdi32, 'SelectObject', w.HGDIOBJ, w.HDC, w.HGDIOBJ)
    _declare(gdi32, 'DeleteObject', w.BOOL, w.HGDIOBJ)
    _declare(gdi32, 'DeleteDC', w.BOOL, w.HDC)
    _declare(gdi32, 'GdiFlush', w.BOOL)
    _declare(gdi32, 'BitBlt', w.BOOL, w.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
             w.HDC, ctypes.c_int, ctypes.c_int, w.DWORD)


    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [('cbSize', w.UINT), ('dwTime', w.DWORD)]


def seconds_since_input():
    """Since the last key press or mouse move anywhere (0 when unknown)."""
    if not SUPPORTED:
        return 0.0
    info = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
    if not user32.GetLastInputInfo(ctypes.byref(info)):
        return 0.0
    return ((ctypes.windll.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000


def input_waiting():
    """A key press, mouse button or mouse move is in this thread's queue, not handled yet."""
    return bool(user32.GetQueueStatus(0x0001 | 0x0002 | 0x0004) >> 16) if SUPPORTED else False


class Shot:
    """Pixels of part of a window, in a GDI bitmap or (pack) compressed."""

    def __init__(self, hwnd, x, y, width, height):
        self.size = width, height
        self.dc = self.bitmap = self.packed = None
        source = user32.GetDC(hwnd)
        if not source:
            raise OSError('GetDC')
        try:
            self.allocate(source)
            if not gdi32.BitBlt(self.dc, 0, 0, width, height, source, x, y, SRCCOPY):
                raise OSError('BitBlt')
            gdi32.GdiFlush()
        except Exception:
            self.free()
            raise
        finally:
            user32.ReleaseDC(hwnd, source)

    def allocate(self, source=None):
        width, height = self.size
        self.dc = gdi32.CreateCompatibleDC(source)
        header = BITMAPINFOHEADER(biSize=ctypes.sizeof(BITMAPINFOHEADER), biWidth=width, biHeight=-height,
                                  biPlanes=1, biBitCount=32)
        self.bits = ctypes.c_void_p()
        self.bitmap = gdi32.CreateDIBSection(self.dc, ctypes.byref(header), 0, ctypes.byref(self.bits), None, 0)
        if not self.bitmap:
            raise OSError('CreateDIBSection')
        self.previous = gdi32.SelectObject(self.dc, self.bitmap)

    def pack(self):
        """Keep ~1 MB instead of the bitmap (29 MB at 4K); ~10 ms each way."""
        if self.bitmap and self.packed is None:
            gdi32.GdiFlush()
            length = self.size[0] * self.size[1] * 4
            self.packed = zlib.compress((ctypes.c_char * length).from_address(self.bits.value), 1)
        if self.packed is not None:
            self.free()

    def unpack(self):
        """The bitmap is there again (False: no memory for it)."""
        if self.bitmap:
            return True
        if self.packed is None:
            return False
        length = self.size[0] * self.size[1] * 4
        try:
            self.allocate()
        except OSError:
            self.free()
            return False
        ctypes.memmove(self.bits, zlib.decompress(self.packed, bufsize=length), length)
        return True

    def restore(self, hwnd, x=0, y=0):
        """Put the pixels back into the window, over its child windows too."""
        if not self.unpack():
            return False
        target = user32.GetDCEx(hwnd, None, 0x2)     # DCX_CACHE, no DCX_CLIPCHILDREN
        if not target:
            return False
        try:
            done = gdi32.BitBlt(target, x, y, *self.size, self.dc, 0, 0, SRCCOPY)
            gdi32.GdiFlush()
            return bool(done)
        finally:
            user32.ReleaseDC(hwnd, target)

    def checksum(self):
        """Equal pictures, equal numbers (~15 ms for a 4K window)."""
        if not self.unpack():
            return None
        gdi32.GdiFlush()
        size = self.size[0] * self.size[1] * 4
        return zlib.crc32((ctypes.c_char * size).from_address(self.bits.value))

    def image(self):
        from PIL import Image
        width, height = self.size
        self.unpack()
        return Image.frombuffer('RGB', self.size, ctypes.string_at(self.bits, width * height * 4), 'raw', 'BGRX', 0, 1)

    def free(self):
        if self.bitmap:
            if getattr(self, 'previous', None):
                gdi32.SelectObject(self.dc, self.previous)
            gdi32.DeleteObject(self.bitmap)
        if self.dc:
            gdi32.DeleteDC(self.dc)
        self.dc = self.bitmap = None

    def __del__(self):
        try:
            self.free()
        except Exception:
            pass


class PagePicture:
    """The one picture window of an application window."""

    def __init__(self, app):
        self.app = app
        self.hwnd = None
        self.shot = None       # what is on screen now (None: hidden)

    def capture(self, box):
        """The window's pixels in box = (x, y, width, height), or None."""
        if not SUPPORTED:
            return None
        try:
            return Shot(self.app.winfo_id(), *box)
        except OSError:
            return None

    def window(self):
        if not self.hwnd or not user32.IsWindow(self.hwnd):
            # Owned by the main window: always above it, minimised and
            # destroyed with it, no taskbar button.
            owner = user32.GetAncestor(self.app.winfo_id(), GA_ROOT)
            self.hwnd = user32.CreateWindowExW(
                WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
                'Static', None, WS_POPUP | SS_NOTIFY, 0, 0, 1, 1, owner, None, None, None)
        return self.hwnd

    def just_above_owner(self):
        """Directly over the main window: below its cat and below any other
        program's window that covers it."""
        owner = user32.GetAncestor(self.app.winfo_id(), GA_ROOT)
        above = user32.GetWindow(owner, 3)  # GW_HWNDPREV
        while above == self.hwnd:
            above = user32.GetWindow(above, 3)
        topmost = [bool(user32.GetWindowLongW(h, GWL_EXSTYLE) & 0x8) if h else False for h in (owner, above)]
        if above and topmost[0] == topmost[1]:
            return above
        return w.HWND(-1 if topmost[0] else 0)  # first of its band: HWND_TOPMOST / HWND_TOP

    def show(self, shot, box, through=False, before=None, other=None):
        """Put `shot` over `box` of the window.

        through: clicks reach the page underneath. Otherwise they are dropped:
        they would land on controls that are not where the picture shows them.
        before: runs when the picture is ready, just before it appears.
        other: a picture that leaves in the same refresh.
        """
        hwnd = self.window()
        if not hwnd:
            return False
        self.let_through(through)
        origin = w.POINT(box[0], box[1])
        user32.ClientToScreen(self.app.winfo_id(), ctypes.byref(origin))
        self.origin = origin
        if not self.paint(shot, 255):
            return False
        self.shot = shot
        if before is not None:
            before()
        flags = SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE | SWP_NOOWNERZORDER
        moves = other is not None and user32.BeginDeferWindowPos(2)
        moves = moves and user32.DeferWindowPos(moves, hwnd, self.just_above_owner(), 0, 0, 0, 0,
                                                flags | SWP_SHOWWINDOW)
        moves = moves and user32.DeferWindowPos(moves, other.hwnd, None, 0, 0, 0, 0,
                                                flags | SWP_NOZORDER | SWP_HIDEWINDOW)
        if moves and user32.EndDeferWindowPos(moves):
            other.shot = None
        else:
            user32.SetWindowPos(hwnd, self.just_above_owner(), 0, 0, 0, 0, flags | SWP_SHOWWINDOW)
            if other is not None:
                other.hide()
        # On screen before anything underneath moves: without waiting for this
        # refresh the change was seen for one frame first (filmed on scrolling).
        dwmapi.DwmFlush()
        return True

    def let_through(self, through):
        style = WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | (WS_EX_TRANSPARENT if through else 0)
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, style)

    def paint(self, shot, alpha):
        if not shot.unpack():
            return False
        size, source = w.SIZE(*shot.size), w.POINT(0, 0)
        blend = BLENDFUNCTION(0, 0, max(0, min(255, int(alpha))), 0)
        return user32.UpdateLayeredWindow(self.hwnd, None, ctypes.byref(self.origin), ctypes.byref(size), shot.dc,
                                          ctypes.byref(source), 0, ctypes.byref(blend), ULW_ALPHA)

    def fade(self, alpha):
        if self.shot is not None:
            self.paint(self.shot, alpha * 255)

    def hide(self, other=None):
        """other: a second picture that goes in the same refresh."""
        gone = [p for p in (self, other) if p is not None and p.shot is not None]
        if not gone:
            return
        gdi32.GdiFlush()  # everything drawn underneath is on its way first
        if len(gone) > 1:
            dwmapi.DwmFlush()  # both fit well into one refresh from its start
        flags = SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE | SWP_NOZORDER | SWP_HIDEWINDOW
        moves = user32.BeginDeferWindowPos(len(gone))
        for picture in gone:
            moves = moves and user32.DeferWindowPos(moves, picture.hwnd, None, 0, 0, 0, 0, flags)
            picture.shot = None
        if not (moves and user32.EndDeferWindowPos(moves)):
            for picture in (self, other):
                if picture is not None and picture.hwnd:
                    user32.SetWindowPos(picture.hwnd, None, 0, 0, 0, 0, flags)
