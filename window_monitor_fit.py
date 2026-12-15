"""Keep the Modern window on one monitor when it changes DPI scale (Windows).

CustomTkinter multiplies the stored window size by the monitor scale whenever
the window reaches a monitor with a different DPI. On a 300 % 4K monitor next to
100 % monitors, 1300x880 became 3900x2640 physical pixels - larger than the
3840x2160 monitor - so the window spilled over the neighbours; a maximized
1920-wide window became 5760 px and covered every monitor. The minimum size
(1050x720) at 300 % was also taller than the monitor's work area.

This clamps the stored size, the minimum size and the position to the work area
of the monitor CustomTkinter measured the scale on, and keeps a maximized window
maximized. Only the Modern window installs it; Classic never loads this module.
"""
import os
import tkinter as tk

FRAME_FALLBACK = (16, 39)  # border + title bar at 100 %, physical px
TOLERANCE = 4  # logical px of rounding between CTk's stored and measured size


def fit_size(size, minimum, room, scale):
    """Logical (w, h) and logical minimum that fit `room` physical px at `scale`."""
    limit_w = max(1, int(room[0] / scale))
    limit_h = max(1, int(room[1] / scale))
    return ((min(size[0], limit_w), min(size[1], limit_h)),
            (min(minimum[0], limit_w), min(minimum[1], limit_h)))


def fit_position(left, top, outer, area):
    """Top-left (physical) that keeps an `outer` (w, h) window inside `area`."""
    a_left, a_top, a_right, a_bottom = area
    x = max(a_left, min(left, a_right - outer[0]))
    y = max(a_top, min(top, a_bottom - outer[1]))
    return x, y


class Monitor:
    """Win32 queries; replaced by a fake in tests."""

    def __init__(self, window):
        self.window = window

    def _user32(self):
        import ctypes
        return ctypes.windll.user32

    def outer_hwnd(self):
        user32 = self._user32()
        inner = self.window.winfo_id()
        return user32.GetParent(inner) or inner

    def work_area(self):
        import ctypes
        from ctypes import wintypes

        class INFO(ctypes.Structure):
            _fields_ = [('cbSize', wintypes.DWORD), ('rcMonitor', wintypes.RECT),
                        ('rcWork', wintypes.RECT), ('dwFlags', wintypes.DWORD)]
        user32 = self._user32()
        # Same window and rule CustomTkinter uses to pick the scale.
        handle = user32.MonitorFromWindow(wintypes.HWND(self.window.winfo_id()), 2)
        info = INFO()
        info.cbSize = ctypes.sizeof(INFO)
        if not user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            return None
        r = info.rcWork
        return (r.left, r.top, r.right, r.bottom)

    def outer_rect(self):
        import ctypes
        from ctypes import wintypes
        rect = wintypes.RECT()
        if not self._user32().GetWindowRect(self.outer_hwnd(), ctypes.byref(rect)):
            return None
        return (rect.left, rect.top, rect.right, rect.bottom)


class Fit:
    def __init__(self, app, monitor=None):
        self.app = app
        self.monitor = monitor or Monitor(app)
        self.rezoom = False

    def frame(self, scale):
        """Physical px the frame adds around the client area."""
        rect = self.monitor.outer_rect()
        try:
            client = (self.app.winfo_width(), self.app.winfo_height())
        except Exception:
            client = (0, 0)
        if rect and client[0] > 1 and client[1] > 1:
            extra = (rect[2] - rect[0] - client[0], rect[3] - rect[1] - client[1])
            if 0 <= extra[0] < 200 and 0 <= extra[1] < 300:
                return extra
        return (int(FRAME_FALLBACK[0] * scale), int(FRAME_FALLBACK[1] * scale))

    def clamp(self, scale):
        """Shrink the stored logical size/minimum to the work area; return it."""
        app = self.app
        area = self.monitor.work_area()
        if not area:
            return None
        extra = self.frame(scale)
        room = (area[2] - area[0] - extra[0], area[3] - area[1] - extra[1])
        current = (app._current_width, app._current_height)
        last = getattr(self, 'last_fit', None)
        # Remember the size the user chose; a shrink made only to fit the
        # 300 % monitor must not stick when the window returns to 100 %.
        if last is None or abs(current[0] - last[0]) > TOLERANCE or abs(current[1] - last[1]) > TOLERANCE:
            self.wanted = current
        size, minimum = fit_size(self.wanted, (app._min_width or 0, app._min_height or 0), room, scale)
        app._current_width, app._current_height = size
        self.last_fit = size
        self.min_fit = minimum
        self.area, self.extra = area, extra
        return area

    def place(self, scale):
        rect = self.monitor.outer_rect()
        if not rect or not getattr(self, 'area', None):
            return
        outer = (int(self.app._current_width * scale) + self.extra[0],
                 int(self.app._current_height * scale) + self.extra[1])
        x, y = fit_position(rect[0], rect[1], outer, self.area)
        if (x, y) != (rect[0], rect[1]):
            tk.Wm.wm_geometry(self.app, f'+{x}+{y}')

    def set_scaling(self, original, widget_scaling, window_scaling):
        app = self.app
        try:
            self.rezoom = app.state() == 'zoomed' or self.rezoom
        except Exception:
            pass
        try:
            self.clamp(window_scaling)
        except Exception:
            pass
        original(widget_scaling, window_scaling)
        try:
            self.place(window_scaling)
        except Exception:
            pass

    def set_scaled_min_max(self, original):
        """CTk restores the min/max 1 s after a scale change; keep them on-screen."""
        original()
        app = self.app
        try:
            scale = app._get_window_scaling()
            if self.clamp(scale):
                w, h = self.min_fit
                tk.Wm.wm_minsize(app, int(w * scale), int(h * scale))
        except Exception:
            pass
        if self.rezoom:
            self.rezoom = False
            try:
                app.state('zoomed')
            except Exception:
                pass


def install(app, monitor=None):
    """Wrap the CTk scaling callback of `app`; safe to call once per window."""
    if os.name != 'nt' or getattr(app, '_monitor_fit', None):
        return getattr(app, '_monitor_fit', None)
    fit = app._monitor_fit = Fit(app, monitor)
    original = app._set_scaling
    original_min_max = app._set_scaled_min_max

    def set_scaling(widget_scaling, window_scaling):
        fit.set_scaling(original, widget_scaling, window_scaling)

    # ScalingTracker keeps the bound method it got at construction time.
    try:
        from customtkinter.windows.widgets.scaling.scaling_tracker import ScalingTracker
        callbacks = ScalingTracker.window_widgets_dict.get(app, [])
        for index, callback in enumerate(callbacks):
            if callback == original:
                callbacks[index] = set_scaling
    except Exception:
        pass
    app._set_scaling = set_scaling
    app._set_scaled_min_max = lambda: fit.set_scaled_min_max(original_min_max)
    # Started on the 300 % monitor: the first size is already scaled up.
    try:
        scale = app._get_window_scaling()
        if fit.clamp(scale):
            w, h = fit.min_fit
            tk.Wm.wm_minsize(app, int(w * scale), int(h * scale))
            tk.Wm.wm_geometry(app, f'{int(app._current_width * scale)}x{int(app._current_height * scale)}')
    except Exception:
        pass
    return fit
