"""window_transition / tk_palette_calls on a small CTk window (Windows; hidden desktop is fine).

    python development/hidden_desktop.py -- python development/test_window_transition.py

A size jump, un-minimise and an edge drag must end with the window uncloaked
and Tk at the real size, also when Tk raises or never answers in between.
"""
import ctypes
import ctypes.wintypes as w
import os
import sys
import time
import tkinter as tk
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import customtkinter as ctk
import tk_palette_calls
import window_transition

user32 = ctypes.WinDLL('user32')
dwm = ctypes.WinDLL('dwmapi')
user32.SetWindowPos.argtypes = [w.HWND, w.HWND] + [ctypes.c_int] * 4 + [w.UINT]
user32.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
user32.SendMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
user32.IsWindowVisible.argtypes = [w.HWND]
dwm.DwmGetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]


@unittest.skipUnless(os.name == 'nt', 'Windows only')
class TransitionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patched = tk_palette_calls.install()
        cls.app = ctk.CTk()
        cls.app.geometry('500x400+40+40')
        for index in range(20):
            ctk.CTkButton(cls.app, text=str(index)).pack(fill='x')
        cls.pump(0.6)
        cls.calls = []
        cls.transition = window_transition.install(cls.app, hooks=[lambda: cls.calls.append(cls.app.winfo_width())])

    @classmethod
    def tearDownClass(cls):
        cls.app.destroy()

    @classmethod
    def pump(cls, seconds):
        end = time.time() + seconds
        while time.time() < end:
            cls.app.update()
            time.sleep(0.005)

    def cloaked(self):
        value = ctypes.c_int()
        dwm.DwmGetWindowAttribute(self.transition.hwnd, 14, ctypes.byref(value), 4)
        return value.value

    def assert_shown(self):
        t = self.transition
        self.assertFalse(t.active or t.cloaked or t.finishing)
        self.assertEqual(self.cloaked(), 0)
        if t.overlay:
            self.assertFalse(user32.IsWindowVisible(t.overlay))
        rect = w.RECT()
        user32.GetClientRect(w.HWND(t.hwnd), ctypes.byref(rect))
        self.assertEqual((self.app.winfo_width(), self.app.winfo_height()), (rect.right, rect.bottom))

    def test_maximise_and_restore(self):
        for state in ('zoomed', 'normal'):
            self.calls.clear()
            before = self.app.winfo_width()
            self.app.state(state)
            self.assertTrue(self.transition.active, 'the size jump was not covered')
            self.pump(0.4)
            self.assertNotEqual(self.app.winfo_width(), before)
            self.assertEqual(self.calls[-1], self.app.winfo_width())
            self.assert_shown()

    def test_minimise_and_back(self):
        self.app.iconify(); self.pump(0.3)
        self.app.deiconify(); self.pump(0.5)
        self.assertEqual(self.app.state(), 'normal')
        self.assert_shown()

    def test_edge_drag_reaches_tk_once_at_rest(self):
        t = self.transition
        rect = w.RECT(); user32.GetWindowRect(w.HWND(t.hwnd), ctypes.byref(rect))
        width, height = rect.right - rect.left, rect.bottom - rect.top
        user32.PostMessageW(t.hwnd, window_transition.WM_ENTERSIZEMOVE, 0, 0); self.app.update()
        user32.SendMessageW(t.hwnd, window_transition.WM_SIZING, 8, ctypes.addressof(rect))
        before = self.app.winfo_width()
        for step in range(1, 11):
            user32.SetWindowPos(t.hwnd, None, 0, 0, width + 8 * step, height + 4 * step, 0x16)
        self.assertTrue(t.held)
        self.assertEqual(self.app.winfo_width(), before)
        self.pump(0.5)
        self.assertEqual(self.app.winfo_width(), before + 80)
        user32.SetWindowPos(t.hwnd, None, 0, 0, width, height, 0x16)
        user32.PostMessageW(t.hwnd, window_transition.WM_EXITSIZEMOVE, 0, 0); self.pump(0.4)
        self.assertEqual(self.app.winfo_width(), before)
        self.assertFalse(t.sizing or t.held)
        self.assert_shown()

    def test_a_failing_hook_does_not_keep_it_hidden(self):
        def broken():
            raise RuntimeError('x')
        self.transition.hooks.insert(0, broken)
        try:
            self.app.geometry('620x450'); self.pump(0.4)
        finally:
            self.transition.hooks.remove(broken)
        self.assert_shown()

    def test_timer_uncloaks_when_nothing_follows(self):
        original, window_transition.FAILSAFE_MS = window_transition.FAILSAFE_MS, 200
        try:
            self.transition.hold()
            self.assertTrue(self.transition.active)
            self.pump(0.6)
        finally:
            window_transition.FAILSAFE_MS = original
        self.assert_shown()

    def test_palette_calls_are_redirected_and_drawing_still_works(self):
        self.assertIn(self.patched, (0, 2))
        canvas = tk.Canvas(self.app, width=20, height=20, bg='#123456', highlightthickness=0)
        canvas.place(x=0, y=0); tk.Misc.lift(canvas); self.pump(0.2)
        from freeze_frame import grab
        self.assertEqual(grab(self.app, 5, 5, 1, 1).getpixel((0, 0)), (0x12, 0x34, 0x56))
        canvas.destroy()


class SlowWindow:
    """Fake window: its layout changes during the first `moves` passes."""
    def __init__(self, moves):
        self.moves, self.passes, self.queue = moves, 0, []

    def update_idletasks(self):
        self.passes += 1
        if self.moves is None:
            raise RuntimeError('layout failed')

    def after_idle(self, action):
        self.queue.append(action)


class RevealTest(unittest.TestCase):
    """The reveal lays out in one go (it polled on a timer before, with time limits)."""

    def run_reveal(self, moves):
        import window_reveal
        from unittest import mock
        window, order = SlowWindow(moves), []
        with mock.patch.object(window_reveal, 'startup_batch', mock.Mock()), \
                mock.patch.object(window_reveal, '_layout', lambda _: min(window.passes, window.moves)), \
                mock.patch.object(window_reveal, 'show', lambda _: order.append('show')):
            window_reveal.reveal_when_settled(window, [lambda: order.append('hook')])
            while window.queue:
                window.queue.pop(0)()
        self.assertEqual(order[-1], 'show')
        self.assertEqual(order.count('show'), 1)
        self.assertIn('hook', order)
        return window.passes

    def test_waits_for_rest(self):
        self.assertGreater(self.run_reveal(moves=4), 4)

    def test_fast_start_is_not_delayed(self):
        self.assertLessEqual(self.run_reveal(moves=1), 3)

    def test_restless_layout_is_still_shown(self):
        self.assertLess(self.run_reveal(moves=1000), 10)

    def test_failing_layout_is_still_shown(self):
        import logging
        logging.disable(logging.CRITICAL)
        try:
            self.run_reveal(moves=None)
        finally:
            logging.disable(logging.NOTSET)


if __name__ == '__main__':
    unittest.main(verbosity=2)
