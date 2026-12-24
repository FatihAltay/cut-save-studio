"""Film the Modern window during a transition, from a second thread.

The Tk thread runs the transition exactly as a click would; a background thread
copies the client area of every visible top-level window of this process
(BitBlt from the window's own DC, composited bottom to top) every few ms.
BitBlt sends no message, so frames keep coming while the Tk thread is busy
inside one long callback: half-built pages, black fills and flashes that the
user would see between paints are caught. (PrintWindow would wait for the
Tk thread to pump messages and therefore only sees finished states.)

Used by development/check_transition_glitches_hidden.py (hidden desktop only).
"""
import ctypes
import os
import ctypes.wintypes as w
import threading
import time

user32 = ctypes.WinDLL('user32', use_last_error=True)
gdi32 = ctypes.WinDLL('gdi32')
kernel32 = ctypes.WinDLL('kernel32')
dwmapi = ctypes.WinDLL('dwmapi')
user32.GetDC.argtypes = [w.HWND]
user32.GetDC.restype = w.HDC
user32.ReleaseDC.argtypes = [w.HWND, w.HDC]
user32.GetClientRect.argtypes = [w.HWND, ctypes.POINTER(w.RECT)]
user32.ClientToScreen.argtypes = [w.HWND, ctypes.POINTER(w.POINT)]
user32.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
user32.IsWindowVisible.argtypes = [w.HWND]
user32.IsWindow.argtypes = [w.HWND]
user32.IsIconic.argtypes = [w.HWND]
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
user32.GetWindowLongW.argtypes = [w.HWND, ctypes.c_int]
user32.GetLayeredWindowAttributes.argtypes = [w.HWND, ctypes.POINTER(w.DWORD), ctypes.POINTER(ctypes.c_ubyte),
                                              ctypes.POINTER(w.DWORD)]
user32.PrintWindow.argtypes = [w.HWND, w.HDC, w.UINT]
SRCCOPY = 0x00CC0020
GWL_EXSTYLE, WS_EX_LAYERED, LWA_ALPHA, LWA_COLORKEY = -20, 0x00080000, 0x2, 0x1
EnumProc = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [('biSize', w.DWORD), ('biWidth', w.LONG), ('biHeight', w.LONG), ('biPlanes', w.WORD),
                ('biBitCount', w.WORD), ('biCompression', w.DWORD), ('biSizeImage', w.DWORD),
                ('biXPelsPerMeter', w.LONG), ('biYPelsPerMeter', w.LONG), ('biClrUsed', w.DWORD),
                ('biClrImportant', w.DWORD)]


def client_box(hwnd):
    rect = w.RECT(); user32.GetClientRect(hwnd, ctypes.byref(rect))
    origin = w.POINT(0, 0); user32.ClientToScreen(hwnd, ctypes.byref(origin))
    return origin.x, origin.y, rect.right - rect.left, rect.bottom - rect.top


def layered_alpha(hwnd):
    """None for an ordinary window, else its constant alpha 0..255.

    A layered window's device context does not hold its picture (BitBlt
    returns whatever lies behind it on the screen), so it is handled apart.
    """
    if not user32.GetWindowLongW(hwnd, GWL_EXSTYLE) & WS_EX_LAYERED:
        return None
    key, alpha, flags = w.DWORD(), ctypes.c_ubyte(), w.DWORD()
    if not user32.GetLayeredWindowAttributes(hwnd, ctypes.byref(key), ctypes.byref(alpha), ctypes.byref(flags)):
        return 255
    return alpha.value if flags.value & LWA_ALPHA else 255


def colour_keyed(hwnd):
    """A window drawn with a transparent colour key (the cat overlay)."""
    if not user32.GetWindowLongW(hwnd, GWL_EXSTYLE) & WS_EX_LAYERED:
        return False
    key, alpha, flags = w.DWORD(), ctypes.c_ubyte(), w.DWORD()
    if not user32.GetLayeredWindowAttributes(hwnd, ctypes.byref(key), ctypes.byref(alpha), ctypes.byref(flags)):
        return False
    return bool(flags.value & LWA_COLORKEY)


def copy_client(hwnd, printwindow=False, box=None):
    """(left, top, width, height, BGRX bytes) of the window's client area (box: of the screen)."""
    left, top, width, height = box or client_box(hwnd)
    if width <= 0 or height <= 0:
        return None
    dc = user32.GetDC(hwnd)
    memory = gdi32.CreateCompatibleDC(dc)
    bitmap = gdi32.CreateCompatibleBitmap(dc, width, height)
    old = gdi32.SelectObject(memory, bitmap)
    if printwindow:
        # PW_CLIENTONLY | PW_RENDERFULLCONTENT; waits until the Tk thread pumps.
        user32.PrintWindow(hwnd, memory, 1 | 2)
    else:
        gdi32.BitBlt(memory, 0, 0, width, height, dc, *((left, top) if box else (0, 0)), SRCCOPY)
    header = BITMAPINFOHEADER(); header.biSize = ctypes.sizeof(header)
    header.biWidth, header.biHeight, header.biPlanes, header.biBitCount = width, -height, 1, 32
    buffer = ctypes.create_string_buffer(width * height * 4)
    gdi32.SelectObject(memory, old)
    gdi32.GetDIBits(memory, bitmap, 0, height, buffer, ctypes.byref(header), 0)
    gdi32.DeleteObject(bitmap); gdi32.DeleteDC(memory); user32.ReleaseDC(hwnd, dc)
    return (left, top, width, height, buffer.raw)


def process_windows(skip=(), pid=None):
    """Visible top-level windows of this process, bottom of the z-order first."""
    pid = pid or kernel32.GetCurrentProcessId()
    found = []

    def visit(hwnd, _):
        owner = w.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd) and hwnd not in skip:
            found.append(hwnd)
        return True
    user32.EnumWindows(EnumProc(visit), 0)  # top of the z-order first
    return list(reversed(found))


class Recorder:
    """Every few ms: the main window's client area with the process's other windows on it."""

    def __init__(self, main_hwnd, interval=0.006, skip=()):
        self.main = main_hwnd
        self.interval = interval
        self.skip = set(skip)
        self.frames = []
        self.error = None
        # hwnd -> PIL image the app put into that (layered) window; set from
        # the Tk thread when the picture window is shown.
        self.known = {}
        self.alphas = {}  # hwnd -> 0..255 for UpdateLayeredWindow windows
        # Per frame (time, cat box or None, cat covered by a window above it).
        # The cat's pixels are not copied: reading its colour-keyed window
        # would make this thread wait for the busy Tk thread.
        self.cats = []
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        self.frames = []
        self.cats = []
        self.taken = 0
        self.last_time = 0.0
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        time.sleep(0.05)

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(5)
        return self.frames

    def _run(self):
        start = time.perf_counter()
        while not self._stop.is_set():
            try:
                shot = self.shoot()
            except Exception as exc:  # keep filming; report the first failure
                self.error = self.error or repr(exc)
                shot = None
            now = time.perf_counter() - start
            if shot is not None:
                shot, cat = shot
                self.cats.append((now, cat))
                self.taken += 1
                self.last_time = now
                # Only pictures that differ from the previous one are kept
                # (a full frame is ~6 MB); the time of the last copy is kept.
                if not self.frames or self.frames[-1][1] != shot:
                    self.frames.append((now, shot))
            time.sleep(self.interval)

    def cloaked(self):
        """window_transition cloaks the window while it is laid out: its pixels change
        but the screen keeps showing the still picture, i.e. the previous frame."""
        value = ctypes.c_int()
        dwmapi.DwmGetWindowAttribute(w.HWND(self.main), 14, ctypes.byref(value), 4)
        return bool(value.value)

    def shoot(self):
        if self.cloaked():
            return None
        base = copy_client(self.main)
        if self.cloaked():
            return None     # cloaked during the copy
        if base is None:
            return None
        left, top, width, height, raw = base
        layers = []
        cat = None
        above_cat = []
        for hwnd in process_windows(self.skip):
            if hwnd == self.main:
                continue
            l, t, ww, hh = client_box(hwnd)
            if l >= left + width or t >= top + height or l + ww <= left or t + hh <= top:
                continue
            if colour_keyed(hwnd):
                cat = (l - left, t - top, ww, hh)
                continue
            alpha = layered_alpha(hwnd)
            if alpha == 0:
                continue  # fully transparent: the user sees what is behind it
            if cat is not None:
                above_cat.append((l - left, t - top, ww, hh))
            known = self.known.get(hwnd)
            if alpha is not None and known is not None:
                alpha = self.alphas.get(hwnd, alpha)
                layers.append((l, t, ww, hh, known, alpha))
                continue
            if alpha is not None and not os.environ.get('SCS_GLITCH_PRINTWINDOW'):
                # Another semi-transparent window of the app (the batch queue
                # at 254/255): PrintWindow on it waited forever for a DWM frame
                # on the hidden desktop and hung the whole scan. Not filmed;
                # its own build-up was measured separately.
                continue
            layer = copy_client(hwnd, printwindow=alpha is not None)
            if alpha is not None and (not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd)
                                      or layered_alpha(hwnd) == 0):
                # PrintWindow waited for the Tk thread, which meanwhile hid or
                # destroyed the window: the copy is not what was on screen.
                continue
            if layer is not None:
                layers.append(layer + (alpha if alpha is not None else 255,))
        covered = False
        if cat is not None:
            cx, cy, cw, ch = cat
            covered = any(x < cx + cw and cx < x + ww and y < cy + ch and cy < y + hh for x, y, ww, hh in above_cat)
        return (left, top, width, height, raw, layers), (cat, covered)


def to_image(shot):
    from PIL import Image
    left, top, width, height, raw, layers = shot
    image = Image.frombuffer('RGB', (width, height), raw, 'raw', 'BGRX', 0, 1).copy()
    for l, t, ww, hh, data, alpha in layers:
        if hasattr(data, 'bits'):  # page_picture.Shot
            data = data.image()
        if isinstance(data, Image.Image):
            layer = data.convert('RGB').resize((ww, hh)) if data.size != (ww, hh) else data.convert('RGB')
        else:
            layer = Image.frombuffer('RGB', (ww, hh), data, 'raw', 'BGRX', 0, 1)
        box = (l - left, t - top)
        if alpha < 250:
            under = image.crop((box[0], box[1], box[0] + ww, box[1] + hh))
            layer = Image.blend(under, layer, alpha / 255)
        image.paste(layer, box)
    return image


class ScreenRecorder:
    """Film the real screen from another process (SCS_GLITCH_SCREEN=1).

    What DWM shows, every window composed; needs a visible desktop and the
    app topmost. A thread of the app's own process held the GIL for its 8 MB
    copies and starved the Tk thread until the app stood still.
    """

    def __init__(self, main_hwnd, interval=0.012):
        self.main, self.interval = main_hwnd, interval
        self.known, self.alphas, self.error = {}, {}, None

    def start(self):
        import subprocess
        import sys
        self.child = subprocess.Popen([sys.executable, os.path.abspath(__file__), str(self.main), str(os.getpid()), str(self.interval)],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.child.stdout.readline()

    def stop(self):
        import pickle
        self.child.stdin.write(b'stop\n'); self.child.stdin.flush()
        self.frames, self.cats, self.taken, self.last_time = pickle.load(self.child.stdout)
        self.child.wait(10)
        return self.frames


def film_screen(hwnd, pid, interval):
    import pickle
    import sys
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    stopped = threading.Event()
    threading.Thread(target=lambda: (sys.stdin.buffer.readline(), stopped.set()), daemon=True).start()
    frames, cats, taken, now = [], [], 0, 0.0
    sys.stdout.buffer.write(b'ready\n'); sys.stdout.buffer.flush()
    while not stopped.is_set():
        left, top, width, height = client_box(hwnd)
        cat = None
        for other in process_windows(pid=pid):
            if other != hwnd and colour_keyed(other):
                l, t, ww, hh = client_box(other)
                cat = (l - left, t - top, ww, hh)
        shot = copy_client(None, box=(left, top, width, height)) if width > 0 and height > 0 else None
        now = time.perf_counter()  # the system-wide counter: comparable across processes
        if shot is not None:
            taken += 1
            cats.append((now, (cat, False)))
            shot = shot + ([],)
            if not frames or frames[-1][1] != shot:
                frames.append((now, shot))
        time.sleep(interval)
    pickle.dump((frames, cats, taken, now), sys.stdout.buffer, protocol=5)
    sys.stdout.buffer.flush()


if __name__ == '__main__':
    import sys
    film_screen(int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]))
