"""Keep the Modern main window transparent while it is built and torn down.

Startup builds and re-lays out hundreds of widgets over roughly a second; with
the window visible this showed blank blocks and overlapping tabs/menus. The
window is not withdrawn (native title-bar callbacks can restore a withdrawn
state); it stays mapped at alpha 0 and is shown once its layout stops changing.
"""
import tkinter as tk

import startup_batch

MAX_PASSES = 6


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


def hide_for_close(window):
    """Everything of the app leaves the screen at once, then it is torn down.

    Destroying the widgets takes seconds; the cat (a window of its own) stayed
    on the bare desktop and the taskbar button stayed until the end.
    """
    hide(window)
    try:
        for child in window.winfo_children():
            if isinstance(child, tk.Toplevel):
                tk.Wm.withdraw(child)
        tk.Wm.withdraw(window)
        window.update_idletasks()
    except tk.TclError:
        pass


def show(window):
    try:
        startup_batch.paint_visible(window)
        from window_transition import install, reveal
        install(window, hooks=getattr(window, '_reveal_hooks', ()))
        reveal(window)
    except tk.TclError:
        pass
    import startup_splash
    startup_splash.close()


def reveal_when_settled(window, before_show=()):
    """Lay out, run the startup passes, and show the window once nothing moves.

    before_show: callables run once on the laid-out page (the first pass of the
    periodic layers), so their next tick cannot resize anything after reveal.
    Everything happens in one go, without returning to the event loop: there the
    half-styled widgets were painted, only to be painted again before the reveal.
    """
    window._reveal_hooks = tuple(before_show)  # window_transition runs them for a new size too

    def run_hooks():
        for hook in before_show:
            try:
                hook()
            except Exception:
                pass  # cosmetic pass only; never keep the window hidden

    def settle():
        try:
            # Once before the first layout, so that is already (nearly) the final
            # one, and once on it for everything that depends on real widths.
            run_hooks()
            startup_batch.open_visible_pages()
            window.update_idletasks()
            run_hooks()
            startup_batch.prepare_drawings()
            last = None
            for _ in range(MAX_PASSES):
                window.update_idletasks()
                current = _layout(window)
                if current == last:
                    break
                last = current
        except Exception:
            # Never leave a running app invisible; closing it meanwhile is fine.
            import logging
            logging.getLogger(__name__).exception('startup layout pass failed')
        show(window)
        startup_batch.finish_idle(window)

    # Short timers that are already due (page layout, first ticks) run first.
    window.after_idle(settle)
