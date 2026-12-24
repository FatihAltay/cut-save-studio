"""A long scrolled page filled in from the top, in short slices.

Creating a native window costs ~3 ms on the owner's machine. The settings
drawer has 600 of them and shows about 80 at a time: opening it stood still
for 2.5 s.
"""
import time
import tkinter as tk

import startup_batch

SLICE_S = 0.012
GAP_MS = 8
MARGIN = 250        # pixels below the visible part that are filled at once


def _height(widget, info):
    pady = info.get('pady', 0)
    outer = sum(pady) if isinstance(pady, (tuple, list)) else 2 * int(pady)
    return widget.winfo_reqheight() + outer + 2 * int(info.get('ipady', 0))


class _Column:
    """The packed children of one container, taken out behind a spacer."""

    def __init__(self, container):
        self.container = container
        self.waiting = []
        for widget in container.pack_slaves():
            info = widget.pack_info()
            # -in after -before moves the child to the end again.
            info.pop('in', None)
            tk.Pack.pack_forget(widget)
            self.waiting.append((widget, info))
        self.heights = None
        self.spacer = tk.Frame(container, height=1, width=1, bd=0, highlightthickness=0,
                               background=tk.Frame.cget(container, 'background'))

    def measure(self):
        self.heights = [_height(widget, info) for widget, info in self.waiting]
        self._space()
        tk.Pack.pack_configure(self.spacer, side='top')

    def _space(self):
        self.spacer.configure(height=max(1, sum(self.heights)))

    def put_back(self):
        """Pack the next child; the spacer gives up exactly its height."""
        widget, info = self.waiting.pop(0)
        self.heights.pop(0)
        if widget.winfo_exists():
            startup_batch.paint_inside(widget)
            tk.Pack.pack_configure(widget, before=self.spacer, **info)
        self._space()
        if not self.waiting:
            self.spacer.destroy()
        return widget


class LazyColumn:
    """Fill a scrolled page from the top; what is in view is always there."""

    def __init__(self, app, scrollable, inner=()):
        """inner: containers inside the page whose rows are filled the same way."""
        self.app, self.page = app, scrollable
        self.canvas = scrollable._parent_canvas
        self.inner = [_Column(container) for container in inner]
        self.columns = [_Column(scrollable)]
        self.preparing = None
        # Children lay themselves out unmapped: their heights without a window.
        app.update_idletasks()
        for column in self.inner:
            column.measure()
        app.update_idletasks()
        self.columns[0].measure()
        scrollable._scs_fill = self.fill
        app.update_idletasks()
        self.fill(margin=0)     # the opening itself: only what is seen
        app.after(GAP_MS, self.step)

    def next_top(self):
        """Where the next missing child starts, relative to the visible part."""
        return self.columns[-1].spacer.winfo_rooty() - self.canvas.winfo_rooty()

    def advance(self):
        column = self.columns[-1]
        widget = column.put_back()
        if not column.waiting:
            self.columns.pop()
        for inner in list(self.inner):
            if str(inner.container).startswith(str(widget) + '.'):
                self.inner.remove(inner)
                if inner.waiting:
                    self.columns.append(inner)
                else:
                    inner.spacer.destroy()

    def fill(self, margin=MARGIN):
        """Everything down to the visible bottom (plus a margin), now."""
        try:
            while self.columns:
                bottom = max(self.canvas.winfo_height(), 1) + margin
                top = self.next_top()
                if top > bottom:
                    return
                # As many as fit by their heights, then one layout for all.
                column = self.columns[-1]
                while self.columns and self.columns[-1] is column and top <= bottom:
                    top += column.heights[0]
                    self.advance()
                self.app.update_idletasks()
        except tk.TclError:
            self.columns = []

    def prepared(self):
        """Create and paint the next child's windows one by one, unmapped."""
        widget = self.columns[-1].waiting[0][0]
        if self.preparing is None or self.preparing[0] is not widget:
            parts = [widget] if widget.winfo_exists() else []
            for part in parts:      # grows while it is read: parents first
                parts.extend(part.children.values())
            self.preparing = (widget, iter(parts))
        end = time.perf_counter() + SLICE_S
        for part in self.preparing[1]:
            if part.winfo_exists() and not isinstance(part, tk.Menu):
                part.winfo_id()
                startup_batch.paint_one(part)
            if time.perf_counter() >= end:
                return False
        return True

    def step(self):
        try:
            if not self.columns or not self.page.winfo_exists():
                return
            polish = getattr(self.app, 'ui_polish', None)
            if not getattr(polish, 'switching', False) and self.canvas.winfo_viewable():
                self.app.update_idletasks()     # positions after the last child
                self.fill()
                if self.columns and self.prepared():
                    self.advance()
            self.app.after(GAP_MS if self.columns else 1, self.step)
        except tk.TclError:
            self.columns = []
