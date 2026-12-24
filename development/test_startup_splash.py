"""Startup logo window and the modules that must stay unloaded until needed."""
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import startup_splash as splash


class SplashTests(unittest.TestCase):
    def setUp(self):
        splash._current = None

    def tearDown(self):
        splash.close()
        splash._current = None

    def test_theme_follows_saved_setting(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / 'settings.json'
            self.assertEqual(splash.saved_theme(file), 'dark')
            for text, expected in (('{"theme":"light"}', 'light'), ('{"theme":"dark"}', 'dark'), ('[]', 'dark'), ('{', 'dark')):
                file.write_text(text, encoding='utf-8')
                self.assertEqual(splash.saved_theme(file), expected)

    def test_colors_match_the_workspace_palette(self):
        from desktop_workspace_colors import PALETTES
        for theme, colors in splash.COLORS.items():
            p = PALETTES[theme]
            self.assertEqual(colors, (p['canvas'], p['divider'], p['divider'], p['action']))

    def test_pictures_scale(self):
        for scale in (1, 1.5, 3):
            card, strip = splash.pictures('dark', scale)
            self.assertEqual(card.size, (round(184 * scale),) * 2)
            self.assertEqual(card.getpixel((0, 0))[3], 0)
            self.assertEqual(len(splash.premultiplied(card)), card.width * card.height * 4)

    @unittest.skipUnless(os.name == 'nt', 'Windows window')
    def test_window_appears_without_focus_and_closes(self):
        user32 = ctypes.WinDLL('user32')
        user32.FindWindowW.restype = ctypes.c_void_p
        user32.GetForegroundWindow.restype = ctypes.c_void_p
        user32.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        with patch.dict(os.environ, SCS_NO_SPLASH='0'):
            splash.show('missing.json')
        handle, end = None, time.monotonic() + 5
        while not handle and time.monotonic() < end:
            time.sleep(.01)
            handle = user32.FindWindowW(splash.CLASS_NAME, None)
        self.assertTrue(handle)
        time.sleep(.1)
        self.assertNotEqual(user32.GetForegroundWindow(), handle)
        self.assertFalse(user32.GetWindowLongW(handle, -20) & 0x8, 'must not stay topmost')
        thread = splash._current.thread
        splash.close(); splash.close()
        thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertFalse(user32.FindWindowW(splash.CLASS_NAME, None))

    def test_failure_is_silent(self):
        with patch.dict(os.environ, SCS_NO_SPLASH='0'), patch.object(splash, 'pictures', side_effect=OSError):
            splash.show('missing.json')
            splash._current.thread.join(5)
        self.assertFalse(splash._current.thread.is_alive())

    def test_heavy_modules_are_not_loaded_to_open(self):
        code = ("import sys,json;import StudioPro,desktop_url_panel,download_output_plan,desktop_app;"
                "print(json.dumps([m for m in ('yt_dlp','fastapi','pydantic','curl_cffi') if m in sys.modules]))")
        out = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True, timeout=60,
                             env={**os.environ, 'PYTHONPATH': str(ROOT)})
        self.assertEqual(json.loads(out.stdout or 'null'), [], out.stderr)


if __name__ == '__main__':
    unittest.main()
