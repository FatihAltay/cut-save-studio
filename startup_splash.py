"""Small logo window shown while the Modern window is still being built (Windows).

The main window stays at alpha 0 until its layout has settled (window_reveal),
which takes seconds; this fills the wait from the first moments of the process.

- Runs on its own daemon thread with its own message queue, so it moves while
  the main thread builds widgets. It is a layered window: Windows keeps its
  picture, there is no painting and no Tk.
- It never takes focus, has no taskbar button and is not topmost, so dialogs
  open above it. It never touches the process DPI awareness (CustomTkinter sets
  that later); only its own thread is per-monitor aware.
- window_reveal.show() calls close() as soon as the real window is visible.
  Any failure here is silent: startup must not depend on decoration.
"""
import os
import threading

CLASS_NAME = 'CutSaveStudioSplash'
MAX_SECONDS = 90          # never outlive a start that hangs
FRAME_S = 1 / 40
CARD, LOGO, RADIUS = 184, 88, 18      # logical px at 100 %
BAR_WIDTH, BAR_HEIGHT, BAR_CHUNK = 96, 3, 32
CYCLE_S = 1.5
# canvas, border, track, bar: the same values as desktop_workspace_colors.PALETTES
# (canvas, divider, divider, action); that module is too heavy to import this early.
COLORS = {'dark': ('#161616', '#3D3D3D', '#3D3D3D', '#EEEEEE'),
          'light': ('#F5F5F5', '#D2D2D2', '#D2D2D2', '#202020')}
_current = None


def saved_theme(settings=None):
    try:
        import json
        if settings is None:
            from platform_compat import preference_file
            settings = preference_file('settings.json', '.mediastudiopro_settings.json')
        with open(settings, encoding='utf-8-sig') as stream:
            return 'light' if json.load(stream).get('theme') == 'light' else 'dark'
    except Exception:
        return 'dark'


def show(settings=None):
    """Start the splash; returns at once. SCS_NO_SPLASH=1 turns it off."""
    global _current
    if os.name != 'nt' or _current is not None or os.environ.get('SCS_NO_SPLASH') == '1':
        return
    try:
        _current = Splash(settings)
    except Exception:
        pass


def close():
    """Remove the splash. Safe from any thread, more than once, or without one."""
    if _current is not None:
        _current.stop.set()


def pictures(theme, scale):
    """(card, bar strip): the card without its bar, and one bar row to slide over the track."""
    from PIL import Image, ImageDraw
    from runtime_paths import asset
    canvas, border, track, bar = COLORS[theme]
    size, over = round(CARD * scale), 4
    card = Image.new('RGBA', (size * over, size * over), canvas)
    line = max(1, round(scale)) * over
    draw = ImageDraw.Draw(card)
    mask = Image.new('L', card.size, 0)
    edge = (0, 0, card.width - 1, card.height - 1)
    ImageDraw.Draw(mask).rounded_rectangle(edge, RADIUS * scale * over, fill=255)
    draw.rounded_rectangle(edge, RADIUS * scale * over, outline=border, width=line)
    card.putalpha(mask)
    card = card.resize((size, size), Image.Resampling.BOX)
    side = round(LOGO * scale)
    with Image.open(asset('assets/shared/favicon-512.png')) as source:
        logo = source.convert('RGBA').resize((side, side), Image.Resampling.LANCZOS)
    card.alpha_composite(logo, ((size - side) // 2, round(38 * scale)))
    width, chunk = round(BAR_WIDTH * scale), round(BAR_CHUNK * scale)
    strip = Image.new('RGBA', (2 * width + chunk, 1), track)
    strip.paste(bar, (width, 0, width + chunk, 1))
    return card, strip


def premultiplied(image):
    """BGRA bytes with premultiplied alpha, as UpdateLayeredWindow expects."""
    from PIL import Image, ImageChops
    red, green, blue, alpha = image.split()
    red, green, blue = (ImageChops.multiply(band, alpha) for band in (red, green, blue))
    return Image.merge('RGBA', (blue, green, red, alpha)).tobytes()


class Splash:
    def __init__(self, settings=None):
        self.settings = settings
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.run, name='startup-splash', daemon=True)
        self.thread.start()

    def run(self):
        try:
            self.window()
        except Exception:
            pass

    def window(self):
        import ctypes
        import math
        import time
        from ctypes import wintypes as w
        # Private library objects: argtypes set here must not leak into ctypes.windll users.
        user32 = ctypes.WinDLL('user32')
        gdi32 = ctypes.WinDLL('gdi32')
        kernel32 = ctypes.WinDLL('kernel32')
        pointer = ctypes.c_void_p

        def declare(library, name, result, *arguments):
            function = getattr(library, name)
            function.restype, function.argtypes = result, arguments
            return function

        class WNDCLASS(ctypes.Structure):
            _fields_ = [('style', w.UINT), ('proc', pointer), ('extra', ctypes.c_int), ('window_extra', ctypes.c_int),
                        ('instance', pointer), ('icon', pointer), ('cursor', pointer), ('background', pointer),
                        ('menu', w.LPCWSTR), ('name', w.LPCWSTR)]

        class MONITORINFO(ctypes.Structure):
            _fields_ = [('size', w.DWORD), ('monitor', w.RECT), ('work', w.RECT), ('flags', w.DWORD)]

        class STARTUPINFO(ctypes.Structure):
            _fields_ = [('size', w.DWORD), ('reserved', pointer), ('desktop', pointer), ('title', pointer),
                        ('x', w.DWORD), ('y', w.DWORD), ('width', w.DWORD), ('height', w.DWORD),
                        ('columns', w.DWORD), ('rows', w.DWORD), ('fill', w.DWORD), ('flags', w.DWORD),
                        ('show', w.WORD), ('reserved_size', w.WORD), ('reserved2', pointer),
                        ('stdin', pointer), ('stdout', pointer), ('stderr', pointer)]

        class BITMAPINFO(ctypes.Structure):
            _fields_ = [('size', w.DWORD), ('width', w.LONG), ('height', w.LONG), ('planes', w.WORD),
                        ('bits', w.WORD), ('compression', w.DWORD), ('image', w.DWORD), ('x', w.LONG),
                        ('y', w.LONG), ('used', w.DWORD), ('important', w.DWORD), ('colors', w.DWORD * 3)]

        try:
            aware = declare(user32, 'SetThreadDpiAwarenessContext', pointer, pointer)
            aware(pointer(-4)) or aware(pointer(-3))      # per monitor v2, then v1
        except AttributeError:
            pass
        # Where Windows will put the main window (default placement): on the monitor
        # Explorer passed to the process, otherwise on the primary one.
        start = STARTUPINFO()
        start.size = ctypes.sizeof(start)
        declare(kernel32, 'GetStartupInfoW', None, pointer)(ctypes.byref(start))
        if start.flags & 1 and start.show in (0, 2, 6, 7, 11):
            return      # started hidden or minimized
        information = declare(user32, 'GetMonitorInfoW', w.BOOL, pointer, pointer)
        monitor, info = None, MONITORINFO()
        info.size = ctypes.sizeof(info)
        if start.flags & 0x400 and start.stdout and information(start.stdout, ctypes.byref(info)):
            monitor = start.stdout
        if monitor is None:
            monitor = declare(user32, 'MonitorFromPoint', pointer, w.POINT, w.DWORD)(w.POINT(0, 0), 1)
            if not information(monitor, ctypes.byref(info)):
                return
        dpi = w.UINT(96)
        try:
            declare(ctypes.WinDLL('shcore'), 'GetDpiForMonitor', ctypes.c_long, pointer, ctypes.c_int, pointer, pointer)(
                monitor, 0, ctypes.byref(dpi), ctypes.byref(w.UINT()))
        except (OSError, AttributeError):
            pass
        scale = (dpi.value or 96) / 96
        card, strip = pictures(saved_theme(self.settings), scale)
        size, pixels, strip_pixels = card.width, premultiplied(card), premultiplied(strip)
        if self.stop.is_set():
            return

        # DefWindowProc itself is the window procedure: no Python runs inside messages.
        instance = declare(kernel32, 'GetModuleHandleW', pointer, w.LPCWSTR)(None)
        kind = WNDCLASS()
        kind.proc = ctypes.cast(user32.DefWindowProcW, pointer)
        kind.instance, kind.name = instance, CLASS_NAME
        kind.cursor = declare(user32, 'LoadCursorW', pointer, pointer, pointer)(None, pointer(32650))   # arrow + busy
        declare(user32, 'RegisterClassW', w.WORD, pointer)(ctypes.byref(kind))
        # Layered, tool window (no taskbar button), never activated. No title: scripts
        # that look for the product name must find the real window.
        handle = declare(user32, 'CreateWindowExW', pointer, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, *[ctypes.c_int] * 4,
                         *[pointer] * 4)(0x08080080, CLASS_NAME, None, 0x80000000, 0, 0, size, size,
                                         None, None, instance, None)
        if not handle:
            return
        context = declare(gdi32, 'CreateCompatibleDC', pointer, pointer)(None)
        header, bits = BITMAPINFO(), pointer()
        header.size, header.width, header.height, header.planes, header.bits = 40, size, -size, 1, 32
        bitmap = declare(gdi32, 'CreateDIBSection', pointer, pointer, pointer, w.UINT, pointer, pointer, w.DWORD)(
            context, ctypes.byref(header), 0, ctypes.byref(bits), None, 0)
        select = declare(gdi32, 'SelectObject', pointer, pointer, pointer)
        previous = None
        try:
            if not bitmap or not bits.value:
                return
            previous = select(context, bitmap)
            ctypes.memmove(bits.value, pixels, len(pixels))
            work = info.work
            place = w.POINT((work.left + work.right - size) // 2, (work.top + work.bottom - size) // 2)
            extent, origin = w.SIZE(size, size), w.POINT(0, 0)
            blend = (ctypes.c_ubyte * 4)(0, 0, 255, 1)
            update = declare(user32, 'UpdateLayeredWindow', w.BOOL, *[pointer] * 6, w.DWORD, pointer, w.DWORD)
            width = round(BAR_WIDTH * scale)
            travel = strip.width - width
            rows = [bits.value + 4 * (y * size + (size - width) // 2)
                    for y in range(round(148 * scale), round(148 * scale) + max(2, round(BAR_HEIGHT * scale)))]
            source = ctypes.create_string_buffer(strip_pixels, len(strip_pixels))
            address, began = ctypes.addressof(source), time.monotonic()

            def draw():
                phase = ((time.monotonic() - began) % CYCLE_S) / CYCLE_S
                eased = (1 - math.cos(math.pi * phase)) / 2
                offset = 4 * round(travel * (1 - eased))
                for row in rows:
                    ctypes.memmove(row, address + offset, 4 * width)
                return update(handle, None, ctypes.byref(place), ctypes.byref(extent), context,
                              ctypes.byref(origin), 0, blend, 2)
            if not draw():
                return
            position = declare(user32, 'SetWindowPos', w.BOOL, pointer, pointer, *[ctypes.c_int] * 4, w.UINT)
            # Topmost for an instant, then normal: above the windows that are open now
            # without activation, but below any window or dialog opened later.
            position(handle, pointer(-1), 0, 0, 0, 0, 0x0053)     # NOSIZE|NOMOVE|NOACTIVATE|SHOWWINDOW
            position(handle, pointer(-2), 0, 0, 0, 0, 0x0013)
            message = w.MSG()
            peek = declare(user32, 'PeekMessageW', w.BOOL, pointer, pointer, w.UINT, w.UINT, w.UINT)
            dispatch = declare(user32, 'DispatchMessageW', pointer, pointer)
            while not self.stop.wait(FRAME_S) and time.monotonic() - began < MAX_SECONDS:
                while peek(ctypes.byref(message), None, 0, 0, 1):
                    dispatch(ctypes.byref(message))
                draw()
        finally:
            declare(user32, 'DestroyWindow', w.BOOL, pointer)(handle)
            if previous:
                select(context, previous)
            if bitmap:
                declare(gdi32, 'DeleteObject', w.BOOL, pointer)(bitmap)
            declare(gdi32, 'DeleteDC', w.BOOL, pointer)(context)
