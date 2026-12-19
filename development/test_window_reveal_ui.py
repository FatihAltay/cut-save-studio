"""Startup/close overlap glitch regression (2026-12-11), real Modern window.

Before: the window was visible during ~1 s of construction and relayout
(blank block, duplicated tabs, wrapping footer buttons). Now it stays at
alpha 0 until geometry settles, then never changes geometry, and it is hidden
before widget teardown on close. Isolated state; no media or accounts.
"""
import os, sys, time, faulthandler
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
out = ROOT / 'development/test-outputs/window-reveal-ui'; out.mkdir(parents=True, exist_ok=True)
os.environ.update(LOCALAPPDATA=str(out / 'local'), APPDATA=str(out / 'roaming'), SCS_DEV_STATE_DIR=str(out / 'state'))
faulthandler.dump_traceback_later(120, exit=True)
import development.run_dev as mod
import window_reveal

events = []
original_show, original_hide = window_reveal.show, window_reveal.hide
window_reveal.show = lambda w: (events.append(('show', time.monotonic())), original_show(w))
from desktop_app import create_app
app = create_app(mod.studio)
errors = []; app.report_callback_exception = lambda t, v, tb: errors.append(repr(v))
assert float(app.attributes('-alpha')) == 0.0, 'window visible during construction'

after_show = []; last = [None, None]
def tick():
    shown = [t for name, t in events if name == 'show']
    current = window_reveal._layout(app); now = time.monotonic()
    # Compare two layouts both taken after the reveal: the first one after it used to be
    # compared with a layout from before it, so a change made just before the reveal counted.
    if shown and last[0] is not None and last[1] >= shown[0] and current != last[0]:
        after_show.append(round(now - shown[0], 3))
    last[0], last[1] = current, now
    if shown and time.monotonic() - shown[0] > 1.5: app.quit()
    else: app.after(30, tick)
app.after(0, tick); app.mainloop()

assert any(name == 'show' for name, _ in events), 'window never shown'
assert float(app.attributes('-alpha')) == 1.0
assert not after_show, f'geometry changed after reveal at {after_show}s'
assert not errors, errors

# Close: alpha must be 0 before any widget is destroyed.
seen = {}
import tkinter as tk
original_destroy = tk.Misc.destroy
def spy(self):
    if 'alpha' not in seen and self is not app:
        try: seen['alpha'] = float(app.attributes('-alpha'))
        except tk.TclError: pass
    return original_destroy(self)
tk.Misc.destroy = spy
try: app.destroy()
finally: tk.Misc.destroy = original_destroy
assert seen.get('alpha') == 0.0, seen
print('WINDOW_REVEAL_UI_PASS', flush=True)
