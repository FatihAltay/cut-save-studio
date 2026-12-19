"""Keep the Modern main window transparent while it is built and torn down.

Startup builds and re-lays out hundreds of widgets over roughly a second; with
the window visible this showed blank blocks and overlapping tabs/menus. The
window is not withdrawn (native title-bar callbacks can restore a withdrawn
state); it stays mapped at alpha 0 and is shown once its layout stops changing.
"""
import time
import tkinter as tk

POLL_MS = 50
STABLE_POLLS = 2
# desktop_design_preview schedules startup passes at 150/350/450 ms
# (tab switch, colors, fit_controls); never judge stability before them.
MIN_WAIT_S = 0.55
MAX_WAIT_S = 1.5


def hide(window):
    try:
        window.attributes('-alpha', 0.0)
    except tk.TclError:
        pass


def _layout(window):
    shape = []
    stack = [window]
    while stack:
        widget = stack.pop()
        if getattr(widget, '_background_helper', False):
            continue        # the cat, its job list, the transition picture: they move on their own
        try:
            if not widget.winfo_ismapped():
                continue
            shape.append((str(widget), widget.winfo_x(), widget.winfo_y(),
                          widget.winfo_width(), widget.winfo_height()))
            stack.extend(widget.winfo_children())
        except tk.TclError:
            continue
    return tuple(shape)


def show(window):
    try:
        window.update_idletasks()
        window.attributes('-alpha', 1.0)
    except tk.TclError:
        pass


def reveal_when_settled(window, before_show=()):
    """Show the window once startup passes ran and geometry is stable (max 1.5 s).

    before_show: callables run once on the settled geometry (e.g. the periodic
    button fitter) so their next tick cannot resize anything after reveal.
    """
    state = {'last': None, 'stable': 0, 'start': None, 'hooks_ran': not before_show}

    def check():
        now = time.monotonic()
        state['start'] = state['start'] or now
        try:
            window.update_idletasks()
            current = _layout(window)
        except tk.TclError:
            return
        state['stable'] = state['stable'] + 1 if current == state['last'] else 0
        state['last'] = current
        waited = now - state['start']
        settled = state['stable'] >= STABLE_POLLS and waited >= MIN_WAIT_S
        if settled and not state['hooks_ran']:
            state['hooks_ran'] = True
            for hook in before_show:
                try:
                    hook()
                except Exception:
                    pass  # cosmetic pass only; never keep the window hidden
            state['stable'] = 0  # re-confirm geometry after the hooks
            window.after(POLL_MS, check)
        elif settled or waited >= MAX_WAIT_S:
            show(window)
        else:
            window.after(POLL_MS, check)

    # Timing starts when the event loop runs, like the startup passes themselves.
    window.after_idle(check)
