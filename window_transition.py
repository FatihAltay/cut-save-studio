"""Maximise, restore, un-minimise, resize and DPI changes in one clean step (Windows).

Tk lays out and paints a resized window widget by widget. Filmed from the
screen, maximising showed about twenty half-built pictures over a second:
black bands where the window had grown, the old page torn into the new one,
buttons without text. Windows meanwhile stretched those pictures in its own
maximise animation.

A size jump now goes like this:
  1. just before Windows changes the size (WM_WINDOWPOSCHANGING) the window's
     picture is copied from the screen into a click-through layered window at
     the same place, and the real window is cloaked. A cloaked window is not
     shown, but keeps its size, focus and taskbar button, and it is painted;
  2. Tk lays out and paints the new size completely (finish);
  3. in one screen refresh the real window is uncloaked and the picture goes.

While an edge is dragged, Tk is told about the new size when the mouse rests
or is released, not for every pixel (one full layout costs far more than a
screen refresh). Until then the page stays still and the newly opened strip is
filled by extending the page's own edge pixels, so nothing is ever blank.

The window procedure below uses Win32 only: calling Tk from a foreign callback
breaks tkinter's thread bookkeeping. Everything that needs Tk runs from the
<Configure>/<Map> events that follow. A Win32 timer uncloaks the window
whatever happens. SCS_NO_WINDOW_TRANSITION=1 turns all of it off.
"""
import os
import time
import tkinter as tk

PAUSE_MS = 90            # an edge drag that rests this long gets its real layout
FAILSAFE_MS = 2500       # never stay cloaked longer than this without a finish
DRAIN_S = 4.0            # upper limit for laying out and painting a new size
RESCALE_S = 12.0         # ... and for a new DPI, which rebuilds every widget once
TIMER_PAUSE, TIMER_FAILSAFE = 0x5C51, 0x5C52
SUBCLASS_ID = 0x5C53

WM_ERASEBKGND, WM_WINDOWPOSCHANGING, WM_WINDOWPOSCHANGED = 0x14, 0x46, 0x47
WM_NCDESTROY, WM_SYSCOMMAND, WM_TIMER = 0x82, 0x112, 0x113
WM_SIZING, WM_ENTERSIZEMOVE, WM_EXITSIZEMOVE = 0x214, 0x231, 0x232
HANDLED = frozenset((WM_ERASEBKGND, WM_WINDOWPOSCHANGING, WM_WINDOWPOSCHANGED, WM_NCDESTROY,
                     WM_SYSCOMMAND, WM_TIMER, WM_SIZING, WM_ENTERSIZEMOVE, WM_EXITSIZEMOVE))
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE = 0x1, 0x2, 0x4, 0x10
SWP_SHOWWINDOW, SWP_HIDEWINDOW = 0x40, 0x80
DWMWA_TRANSITIONS_FORCEDISABLED, DWMWA_EXTENDED_FRAME_BOUNDS, DWMWA_CLOAK = 3, 9, 13
SRCCOPY = 0x00CC0020


def _bindings():
    """Private DLL handles, so argument types never leak into other modules."""
    import ctypes
    import ctypes.wintypes as w
    p, i = ctypes.c_void_p, ctypes.c_int
    user32, gdi32 = ctypes.WinDLL('user32'), ctypes.WinDLL('gdi32')
    dwm, comctl = ctypes.WinDLL('dwmapi'), ctypes.WinDLL('comctl32')

    def declare(library, name, result, *arguments):
        function = getattr(library, name)
        function.restype, function.argtypes = result, list(arguments)
    for name, result, arguments in (
            ('GetAncestor', p, (p, w.UINT)), ('GetWindowRect', w.BOOL, (p, p)), ('GetClientRect', w.BOOL, (p, p)),
            ('IsIconic', w.BOOL, (p,)), ('IsZoomed', w.BOOL, (p,)), ('IsWindowVisible', w.BOOL, (p,)),
            ('GetDC', p, (p,)), ('ReleaseDC', i, (p, p)), ('FillRect', i, (p, p, p)),
            ('SetTimer', p, (p, p, w.UINT, p)), ('KillTimer', w.BOOL, (p, p)),
            ('GetWindowLongW', w.LONG, (p, i)), ('ShowWindow', w.BOOL, (p, i)), ('DestroyWindow', w.BOOL, (p,)),
            ('SetWindowPos', w.BOOL, (p, p, i, i, i, i, w.UINT)),
            ('RedrawWindow', w.BOOL, (p, p, p, w.UINT)),
            ('CreateWindowExW', p, (w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, i, i, i, i, p, p, p, p)),
            ('UpdateLayeredWindow', w.BOOL, (p, p, p, p, p, p, w.DWORD, p, w.DWORD))):
        declare(user32, name, result, *arguments)
    for name, result, arguments in (
            ('CreateCompatibleDC', p, (p,)), ('CreateCompatibleBitmap', p, (p, i, i)), ('SelectObject', p, (p, p)),
            ('DeleteObject', w.BOOL, (p,)), ('DeleteDC', w.BOOL, (p,)), ('CreateSolidBrush', p, (w.DWORD,)),
            ('BitBlt', w.BOOL, (p, i, i, i, i, p, i, i, w.DWORD)), ('GdiFlush', w.BOOL, ()),
            ('StretchBlt', w.BOOL, (p, i, i, i, i, p, i, i, i, i, w.DWORD))):
        declare(gdi32, name, result, *arguments)
    declare(dwm, 'DwmSetWindowAttribute', w.LONG, p, w.DWORD, p, w.DWORD)
    declare(dwm, 'DwmGetWindowAttribute', w.LONG, p, w.DWORD, p, w.DWORD)
    declare(dwm, 'DwmFlush', w.LONG)
    procedure = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, p, w.UINT, ctypes.c_size_t, ctypes.c_ssize_t, p, p)
    declare(comctl, 'SetWindowSubclass', w.BOOL, p, procedure, p, p)
    declare(comctl, 'RemoveWindowSubclass', w.BOOL, p, procedure, p)
    declare(comctl, 'DefSubclassProc', ctypes.c_ssize_t, p, w.UINT, ctypes.c_size_t, ctypes.c_ssize_t)

    class WindowPos(ctypes.Structure):
        _fields_ = [('hwnd', p), ('after', p), ('x', i), ('y', i), ('cx', i), ('cy', i), ('flags', w.UINT)]
    return ctypes, w, user32, gdi32, dwm, comctl, procedure, WindowPos


class Transition:
    def __init__(self, app):
        (self.ct, self.w, self.user32, self.gdi32, self.dwm, self.comctl,
         self.procedure_type, self.WindowPos) = _bindings()
        self.app = app
        self.hooks = []           # Tk-side passes to run on the new size before it is shown
        self.hwnd = None
        self.overlay = None
        self.active = self.cloaked = self.finishing = False
        self.moving = self.sizing = self.held = False
        self.minimised = False
        self.colour, self.gutter = 0, 20
        self.procedure = self.procedure_type(self.window_procedure)
        self.attach()
        app.bind('<Configure>', self.changed, add='+')
        app.bind('<Map>', self.changed, add='+')
        app.bind('<Destroy>', self.destroyed, add='+')

    # -- window ----------------------------------------------------------
    def attach(self):
        """Tk may replace its outer window (e.g. a style change): follow it."""
        self.inner = self.app.winfo_id()
        hwnd = self.user32.GetAncestor(self.inner, 2)
        if hwnd == self.hwnd:
            return
        if self.comctl.SetWindowSubclass(hwnd, self.procedure, SUBCLASS_ID, None):
            self.hwnd = hwnd
            self.minimised = bool(self.user32.IsIconic(hwnd))
        self.refresh_colour()

    def refresh_colour(self):
        try:
            red, green, blue = (value >> 8 for value in self.app.winfo_rgb(tk.Misc.cget(self.app, 'bg')))
            self.colour = red | green << 8 | blue << 16
            # The page ends this far from the right edge (an empty strip follows).
            self.gutter = max(1, round(20 * self.app._get_window_scaling()))
        except (tk.TclError, AttributeError):
            pass

    def attribute(self, name, value):
        value = self.ct.c_int(value)
        return self.dwm.DwmSetWindowAttribute(self.hwnd, name, self.ct.byref(value), 4) == 0

    def rect(self, function, hwnd):
        rect = self.w.RECT()
        function(hwnd, self.ct.byref(rect))
        return rect

    def window_procedure(self, hwnd, message, wparam, lparam, _id, _data):
        if message in HANDLED:
            try:
                result = self.handle(hwnd, message, wparam, lparam)
                if result is not None:
                    return result
            except Exception:
                self.release()
        return self.comctl.DefSubclassProc(hwnd, message, wparam, lparam)

    def handle(self, hwnd, message, wparam, lparam):
        """Win32 only. None = let Tk have the message."""
        if message == WM_WINDOWPOSCHANGING:
            self.before_change(hwnd, self.WindowPos.from_address(lparam))
        elif message == WM_WINDOWPOSCHANGED:
            self.minimised = bool(self.user32.IsIconic(hwnd))
            pos = self.WindowPos.from_address(lparam)
            if self.sizing and not self.minimised and not self.user32.IsZoomed(hwnd):
                if self.held or not pos.flags & SWP_NOSIZE:
                    self.held = True
                    self.extend(hwnd)
                    self.user32.SetTimer(hwnd, TIMER_PAUSE, PAUSE_MS, None)
                    return 0
        elif message == WM_ERASEBKGND and self.sizing:
            self.extend(hwnd)     # a flat colour here alternated with the extended page
            return 1
        elif message == WM_ERASEBKGND:
            brush = self.gdi32.CreateSolidBrush(self.colour)
            rect = self.rect(self.user32.GetClientRect, hwnd)
            self.user32.FillRect(wparam, self.ct.byref(rect), brush)
            self.gdi32.DeleteObject(brush)
            return 1
        elif message == WM_TIMER and wparam == TIMER_PAUSE:
            self.deliver(hwnd)
            return 0
        elif message == WM_TIMER and wparam == TIMER_FAILSAFE:
            if not self.finishing:
                self.release()
            return 0
        elif message == WM_ENTERSIZEMOVE:
            self.moving = True
        elif message == WM_SIZING:
            self.sizing = self.moving
        elif message == WM_EXITSIZEMOVE:
            self.moving = self.sizing = False
            self.deliver(hwnd)
        elif message == WM_NCDESTROY:
            self.release()
            self.comctl.RemoveWindowSubclass(hwnd, self.procedure, SUBCLASS_ID)
            self.hwnd = None
        return None

    def before_change(self, hwnd, pos):
        if self.active or self.sizing or pos.flags & (SWP_NOSIZE | SWP_HIDEWINDOW) or pos.x <= -32000:
            return
        if not self.user32.IsWindowVisible(hwnd):
            return
        if self.minimised:
            self.hold(picture=False)
            return
        rect = self.rect(self.user32.GetWindowRect, hwnd)
        if abs(rect.right - rect.left - pos.cx) > 2 or abs(rect.bottom - rect.top - pos.cy) > 2:
            self.hold()

    # -- edge drag -------------------------------------------------------
    def extend(self, hwnd):
        """Fill the strip the drag opened with the page's own edge pixels."""
        outer = self.rect(self.user32.GetClientRect, hwnd)
        inner = self.rect(self.user32.GetClientRect, self.inner)
        width, height = inner.right, inner.bottom
        if width < 2 or height < 2:
            return
        column = max(0, width - 1 - self.gutter)
        source, target = self.user32.GetDC(self.inner), self.user32.GetDC(hwnd)
        try:
            if outer.right > width:
                self.gdi32.StretchBlt(target, width, 0, outer.right - width, height,
                                      source, column, 0, 1, height, SRCCOPY)
            if outer.bottom > height:
                self.gdi32.StretchBlt(target, 0, height, width, outer.bottom - height,
                                      source, 0, height - 1, width, 1, SRCCOPY)
                if outer.right > width:
                    self.gdi32.StretchBlt(target, width, height, outer.right - width, outer.bottom - height,
                                          source, column, height - 1, 1, 1, SRCCOPY)
        finally:
            self.user32.ReleaseDC(self.inner, source)
            self.user32.ReleaseDC(hwnd, target)
        self.gdi32.GdiFlush()

    def deliver(self, hwnd):
        """Tell Tk the size it was not told during the drag."""
        self.user32.KillTimer(hwnd, TIMER_PAUSE)
        if not self.held:
            return
        self.held = False
        # Same rectangle before and after: the picture alone hides the work,
        # so the window under the mouse is not cloaked.
        self.hold(cloak=False)
        rect = self.rect(self.user32.GetWindowRect, hwnd)
        pos = self.WindowPos(hwnd, None, rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top,
                             SWP_NOZORDER | SWP_NOACTIVATE)
        self.comctl.DefSubclassProc(hwnd, WM_WINDOWPOSCHANGED, 0, self.ct.addressof(pos))

    # -- still picture ---------------------------------------------------
    def hold(self, picture=True, cloak=True):
        if self.active or not self.hwnd:
            return
        self.active = True
        self.attribute(DWMWA_TRANSITIONS_FORCEDISABLED, 1)
        self.user32.SetTimer(self.hwnd, TIMER_FAILSAFE, FAILSAFE_MS, None)
        if picture and not self.show_picture():
            cloak = False         # no picture to hold: better a rough step than no window
        if cloak:
            self.cloaked = self.attribute(DWMWA_CLOAK, 1)

    def show_picture(self):
        """What the screen shows at the window's place, in a window on top."""
        rect = self.w.RECT()
        if self.dwm.DwmGetWindowAttribute(self.hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, self.ct.byref(rect), 16):
            return False
        width, height = rect.right - rect.left, rect.bottom - rect.top
        if width <= 0 or height <= 0:
            return False
        user32, gdi32 = self.user32, self.gdi32
        if not self.overlay:
            # LAYERED | TRANSPARENT (clicks pass) | NOACTIVATE | TOOLWINDOW (no taskbar button)
            self.overlay = user32.CreateWindowExW(0x08080000 | 0x20 | 0x80, 'STATIC', '', 0x80000000,
                                                  0, 0, 1, 1, None, None, None, None)
            if not self.overlay:
                return False
            off = self.ct.c_int(1)
            self.dwm.DwmSetWindowAttribute(self.overlay, DWMWA_TRANSITIONS_FORCEDISABLED, self.ct.byref(off), 4)
        screen = user32.GetDC(None)
        memory = gdi32.CreateCompatibleDC(screen)
        bitmap = gdi32.CreateCompatibleBitmap(screen, width, height)
        previous = gdi32.SelectObject(memory, bitmap)
        try:
            if not gdi32.BitBlt(memory, 0, 0, width, height, screen, rect.left, rect.top, SRCCOPY):
                return False
            place, extent = self.w.POINT(rect.left, rect.top), self.w.SIZE(width, height)
            origin = self.w.POINT(0, 0)
            if not user32.UpdateLayeredWindow(self.overlay, screen, self.ct.byref(place), self.ct.byref(extent),
                                              memory, self.ct.byref(origin), 0, None, 4):  # ULW_OPAQUE
                return False
        finally:
            gdi32.SelectObject(memory, previous)
            gdi32.DeleteObject(bitmap)
            gdi32.DeleteDC(memory)
            user32.ReleaseDC(None, screen)
        topmost = user32.GetWindowLongW(self.hwnd, -20) & 0x8
        user32.SetWindowPos(self.overlay, -1 if topmost else -2, 0, 0, 0, 0,
                            SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE | SWP_SHOWWINDOW)
        user32.SetWindowPos(self.overlay, -1 if topmost else 0, 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)
        return True

    def release(self):
        """Show the real window and drop the picture within one screen refresh."""
        if not self.active:
            return
        self.active = False
        if self.hwnd:
            self.user32.KillTimer(self.hwnd, TIMER_FAILSAFE)
            if self.cloaked and self.overlay:
                # Put the picture under the (still cloaked) window first: once uncloaked,
                # the window covers it by itself, even if hiding it slips to the next refresh.
                self.user32.SetWindowPos(self.overlay, self.hwnd, 0, 0, 0, 0,
                                         SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)
            self.dwm.DwmFlush()
            if self.cloaked:
                self.attribute(DWMWA_CLOAK, 0)
        self.cloaked = False
        if self.overlay:
            self.user32.ShowWindow(self.overlay, 0)
        if self.hwnd:
            self.attribute(DWMWA_TRANSITIONS_FORCEDISABLED, 0)

    # -- Tk side ---------------------------------------------------------
    def drain(self, limit=DRAIN_S):
        """Layout and paint events only: timers and other work wait."""
        end = time.monotonic() + limit
        flags = 2 | 4 | 32      # TCL_DONT_WAIT | TCL_WINDOW_EVENTS | TCL_IDLE_EVENTS
        while self.app.tk.dooneevent(flags) and time.monotonic() < end:
            pass

    def changed(self, event):
        if event.widget is not self.app:
            return
        if event.type == tk.EventType.Map:
            self.attach()
        if self.active and not self.finishing:
            self.finish()

    def finish(self, limit=DRAIN_S):
        self.finishing = True
        started = time.monotonic()
        try:
            self.drain(limit)
            sites = getattr(self.app, 'sites_tab', None)
            for hook in self.hooks + ([sites.refresh_if_changed] if sites is not None else []):
                try:
                    hook()
                except Exception:
                    pass          # cosmetic pass only
            self.drain(limit)
            self.carry_cat()
            self.refresh_colour()
        except tk.TclError:
            pass                  # the window was closed meanwhile
        finally:
            self.finishing = False
            self.release()
            self.last_ms = round((time.monotonic() - started) * 1000)

    def carry_cat(self):
        """The cat sits on its element of the new page in the first picture, not a moment later."""
        mascot = getattr(self.app, 'mascot', None)
        try:
            if mascot is not None and mascot.visible and mascot.feet is not None and getattr(mascot, '_box', None):
                mascot.ride()
                mascot.place()
                mascot.top.update_idletasks()
        except Exception:
            pass

    def run(self, action):
        """A change made by the program (DPI rescale) under the same picture."""
        if self.active or not self.hwnd or not self.app.winfo_viewable():
            return action()
        self.hold()
        self.finishing = True     # <Configure> events in between do not end it
        try:
            return action()
        finally:
            if self.active:
                self.finish(RESCALE_S)

    def destroyed(self, event):
        if event.widget is self.app:
            self.release()
            if self.overlay:
                self.user32.DestroyWindow(self.overlay)
                self.overlay = None


def install(app, hooks=()):
    """Once the window is built. None where it is unsupported or turned off."""
    existing = getattr(app, '_window_transition', None)
    if existing is not None or os.name != 'nt' or os.environ.get('SCS_NO_WINDOW_TRANSITION') == '1':
        return existing
    try:
        transition = Transition(app)
    except Exception:
        return None               # an old Windows without cloaking: plain behaviour
    transition.hooks.extend(hooks)
    app._window_transition = transition
    try:
        quiet_dpi_changes(app, transition)
    except Exception:
        pass
    return transition


def quiet_dpi_changes(app, transition):
    """CustomTkinter's DPI check, without dimming the window.

    When a window reaches a monitor with another scaling, CTk sets it to 15 %
    opacity, rescales every widget and sets it back: a ghost window, then
    blank widgets (see reveal). The rescale runs under the picture instead.
    """
    from customtkinter.windows.widgets.scaling.scaling_tracker import ScalingTracker

    def rescale(cls, window):
        window.block_update_dimensions_event()
        try:
            cls.update_scaling_callbacks_for_window(window)
        finally:
            window.unblock_update_dimensions_event()

    def check(cls):
        changed = False
        for window in list(cls.window_widgets_dict):
            if window.winfo_exists() and window.state() != 'iconic':
                scaling = cls.get_window_dpi_scaling(window)
                if scaling != cls.window_dpi_scaling_dict[window]:
                    cls.window_dpi_scaling_dict[window] = scaling
                    if window is app:
                        transition.run(lambda: rescale(cls, app))
                    else:
                        rescale(cls, window)
                    changed = True
        for window in list(cls.window_widgets_dict):
            try:
                window.after(cls.loop_pause_after_new_scaling if changed else cls.update_loop_interval,
                             cls.check_dpi_scaling)
                return
            except Exception:
                continue
        cls.update_loop_running = False
    ScalingTracker.check_dpi_scaling = classmethod(check)


def reveal(app):
    """First show: alpha 0 -> 1 with every widget already painted.

    At full alpha Tk drops the layered style and Windows throws the painted
    picture away; the first second showed labels as empty boxes. The window is
    cloaked while it is painted again and then shown finished.
    """
    transition = getattr(app, '_window_transition', None)
    if transition is None:
        app.attributes('-alpha', 1.0)
        return
    transition.hold(picture=False)
    transition.finishing = True
    try:
        app.attributes('-alpha', 1.0)
        app.update_idletasks()
        transition.user32.RedrawWindow(transition.hwnd, None, None, 0x0001 | 0x0080)  # INVALIDATE | ALLCHILDREN
        transition.drain()
    finally:
        transition.finishing = False
        transition.release()
