"""Full repaint after scrolling or re-layout in Modern (Windows).

Scrolling a canvas full of embedded widgets, or re-packing many of them at once,
can leave stale copies of moved text on screen until something else repaints
that area. A single RedrawWindow of the whole top-level window, shortly after
the wheel stops or a section opens/closes, clears them. Classic never loads this.
"""
import os

RDW_INVALIDATE, RDW_ERASE, RDW_ALLCHILDREN, RDW_UPDATENOW = 0x0001, 0x0004, 0x0080, 0x0100
DELAY_MS = 120


def repaint_now(app):
    if os.name != 'nt':
        return
    try:
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = user32.GetParent(app.winfo_id()) or app.winfo_id()
        # Invalidate only: erasing first (RDW_ERASE) flashed whole columns black
        # while scrolling. Tk repaints the invalidated widgets on its own.
        user32.RedrawWindow(hwnd, None, None, RDW_INVALIDATE | RDW_ALLCHILDREN)
    except Exception:
        pass


def schedule(app):
    """Coalesce bursts (wheel ticks, several re-packs) into one repaint."""
    pending = getattr(app, '_repaint_after', None)
    if pending is not None:
        try:
            app.after_cancel(pending)
        except Exception:
            pass

    def run():
        app._repaint_after = None
        repaint_now(app)
    try:
        app._repaint_after = app.after(DELAY_MS, run)
    except Exception:
        pass


def install(app):
    # No repaint per wheel stop: measured, it only added flicker while scrolling.
    workspace = getattr(app, 'design_workspace', None)
    if workspace is not None and hasattr(workspace, 'toggle_advanced'):
        original = workspace.toggle_advanced

        def toggle_advanced():
            result = original()
            schedule(app)
            return result
        workspace.toggle_advanced = toggle_advanced
        workspace.advanced_button.configure(command=toggle_advanced)
