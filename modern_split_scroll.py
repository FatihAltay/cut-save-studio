"""Convert page: the left column (source, file chooser, preview) does not scroll with the page.

Before: the left column sat inside the page's scrolled canvas and was pushed
back after every scroll step. A 60 fps recording showed it drawn off by
40-60 px with doubled "Dosya seç"/"Önizleme" for single frames: the page move
and the push-back reached the screen separately, and the file chooser (a page
widget only packed into the column) moved one Tk round later still.

Now the column's frame (`create_left_host`) is a child of the scrollable
frame's outer frame, beside the canvas, and its widgets are created inside it.
The page heading sits at its top. Empty strips in the page keep their place
and size (a slot in the column grid, a strip for the heading). In a wide
window the column never moves while the settings scroll; in a narrow window
it follows the page as one piece. If it is taller than the view, the wheel
over it scrolls the column itself. Modern only; Classic never loads this.
"""
import tkinter as tk

GAP = 12
STEP = 48  # pixels per wheel notch over a column taller than the view
# Empty space under the column's content. While the column follows the page
# (heading area, narrow window) the strip it just left shows its old pixels
# for one frame; measured, that was the bottom edge of the last button. With
# empty space there, old and new pixels are the same background.
TAIL = 64


def create_left_host(panel):
    """The left column's frame, outside the page's scrolled canvas.

    Created before the widgets that live in it (StudioPro's file chooser), so
    they never belong to the scrolled page.
    """
    outer = getattr(panel, '_parent_frame', None)
    if outer is None:
        return None
    import customtkinter as ctk
    host = ctk.CTkFrame(outer, fg_color='transparent', corner_radius=0)
    host._scs_left_column = True
    return host


def place_left(left_x, top_y, canvas_top, scroll, wide, own):
    """Column's top-left in outer-frame pixels.

    top_y is where the column starts in the page (the heading strip), in page
    pixels. A wide window keeps the column there whatever the page scroll, so
    it never moves while the settings scroll (own: the column's own offset
    when it is taller than the view). A narrow window stacks the columns, and
    the column follows the page.
    """
    if wide:
        return left_x, canvas_top + top_y - own
    return left_x, canvas_top + top_y - scroll


class SplitScroll:
    def __init__(self, app, workspace):
        self.app, self.ws = app, workspace
        self.panel = app.panel_convert
        self.canvas = self.panel._parent_canvas
        self.outer = self.panel._parent_frame
        self.body = workspace.source
        self.slot = workspace.source_slot
        self.own = 0
        self.overflow = 0
        self.placed = None
        self.slot_height = None
        self.sync_enabled = True
        self._settling = False
        try:
            tk.Misc.tkraise(self.body)  # above the canvas beside it
        except tk.TclError:
            pass
        self.couple()
        app.bind_all('<MouseWheel>', self.on_wheel, add='+')
        self.tick()

    # ---- keeping the column in step with the page ---------------------
    def couple(self):
        """Place the column in the same step as every page scroll."""
        canvas = self.canvas
        for name in ('yview', 'yview_moveto', 'yview_scroll'):
            original = getattr(canvas, name)

            def coupled(*args, _original=original, **kwargs):
                if not (args or kwargs):  # a query (yview()) changes nothing
                    return _original(*args, **kwargs)
                result = _original(*args, **kwargs)
                try:
                    moved = self.update()
                except Exception:
                    moved = False
                if moved and self.sync_enabled:
                    self.settle()
                return result
            setattr(canvas, name, coupled)
        scrollbar = getattr(self.panel, '_scrollbar', None)
        if scrollbar is not None:
            try:
                scrollbar.configure(command=canvas.yview)
            except Exception:
                pass

    def settle(self):
        """While the column follows its slot, apply both moves at once."""
        if self._settling or not self.shown():
            return
        self._settling = True
        try:
            self.app.update_idletasks()
        except Exception:
            pass
        finally:
            self._settling = False

    # ---- state ---------------------------------------------------------
    def shown(self):
        try:
            return bool(self.panel.winfo_ismapped() and self.slot.winfo_manager() == 'grid')
        except Exception:
            return False

    def wide(self):
        return bool(getattr(self.ws, '_layout_wide', True))

    def pointer_over_left(self):
        try:
            x, y = self.app.winfo_pointerxy()
            b = self.body
            return b.winfo_rootx() <= x < b.winfo_rootx() + b.winfo_width() and \
                b.winfo_rooty() <= y < b.winfo_rooty() + b.winfo_height()
        except Exception:
            return False

    def column_wheel(self, event):
        """modern_smooth_scroll: the column taller than the view scrolls itself."""
        if not event.delta or not self.shown() or not self.pointer_over_left():
            return False
        if self.overflow > 0 and self.wide():
            own = max(0, min(self.overflow, self.own - event.delta / 120 * STEP))
            if own != self.own:
                self.own = own
                self.update()
                return True
        return False

    def on_wheel(self, event):
        if not event.delta or not self.shown() or not self.pointer_over_left():
            return
        if self.overflow > 0 and self.wide():
            own = max(0, min(self.overflow, self.own - event.delta / 120 * STEP))
            if own != self.own:
                self.own = own
                self.update()
                return
        # The page's own wheel handler ignores the column (it is outside the page).
        self.canvas.yview('scroll', -int(event.delta / 6), 'units')

    def header_height(self):
        header = getattr(self.ws, 'header_box', None)
        return header.winfo_reqheight() if header is not None else 0

    def column_start(self):
        """Left edge (outer-frame pixels) and top (page pixels) of the column:
        the heading strip's top, or the slot's when there is no heading strip."""
        c, cols, slot = self.canvas, self.ws.columns, self.slot
        x = c.winfo_x() + cols.winfo_x() + slot.winfo_x() - int(c.canvasx(0))
        spacer = getattr(self.ws, 'header_spacer', None)
        top = spacer.winfo_y() if spacer is not None else cols.winfo_y() + slot.winfo_y()
        return x, top

    def update(self):
        """Place the column; True if it moved."""
        self.paint_strips()
        body, slot = self.body, self.slot
        if not self.shown():
            if self.placed is not None and not self.panel.winfo_ismapped():
                return False
            if self.placed is not None and slot.winfo_manager() != 'grid':
                tk.Place.place_forget(body)
                self.placed = None
            return False
        content = body.winfo_reqheight()
        height = content + int(TAIL * body._get_widget_scaling())
        header = self.header_height()
        sizes = (max(1, height - header), max(1, header))
        if sizes != self.slot_height:
            self.slot_height = sizes
            tk.Frame.configure(slot, height=sizes[0])
            spacer = getattr(self.ws, 'header_spacer', None)
            if spacer is not None:
                tk.Frame.configure(spacer, height=sizes[1])
        view = self.canvas.winfo_height()
        wide = self.wide()
        self.overflow = max(0, content - view + GAP) if wide else 0
        self.own = max(0, min(self.overflow, self.own))
        lx, top = self.column_start()
        x, y = place_left(lx, top, self.canvas.winfo_y(), int(self.canvas.canvasy(0)), wide, self.own)
        spot = (int(x), int(y), max(1, slot.winfo_width()), height)
        if spot == self.placed:
            return False
        self.placed = spot
        # Raw Tk: outer-frame pixels, never DPI-scaled or replayed by CTk.
        tk.Place.place_configure(body, x=spot[0], y=spot[1], width=spot[2], height=spot[3])
        return True

    def paint_strips(self):
        """The empty strips behind the column follow the page's colour at once:
        after a theme change they stayed dark until the next tick."""
        bg = self.canvas.cget('bg')
        for strip in (self.slot, getattr(self.ws, 'header_spacer', None)):
            if strip is not None and strip.cget('bg') != bg:
                tk.Frame.configure(strip, bg=bg)

    def tick(self):
        try:
            if not self.panel.winfo_exists():
                return
            self.update()
        except Exception:
            pass
        self.app.after(40, self.tick)


def install(app):
    existing = getattr(app, 'convert_split_scroll', None)
    if existing is not None:
        return existing
    workspace = getattr(app, 'design_workspace', None)
    if workspace is None or getattr(workspace, 'source_slot', None) is None:
        return None
    if workspace.source_slot is workspace.source:
        return None  # no fixed column (older layout): nothing to manage
    app.convert_split_scroll = SplitScroll(app, workspace)
    return app.convert_split_scroll
