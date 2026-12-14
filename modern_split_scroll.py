"""Convert page: the source/preview column and the settings column scroll separately.

The page keeps one scrollable canvas (the settings column scrolls with it).
The left column is pinned to the top of the visible area by its top padding,
so it stays in view while the settings move. If the left column is taller than
the view, the wheel over it scrolls only the left column. Narrow windows stack
the columns, and then the page scrolls as one, as before. Modern only.
"""
GAP = 12
STEP = 48  # pixels per wheel notch over the left column


class SplitScroll:
    def __init__(self, app, workspace):
        self.app, self.ws = app, workspace
        self.panel = app.panel_convert
        self.canvas = self.panel._parent_canvas
        self.pad = 0; self.own = 0; self.overflow = 0; self.pinned = 0
        original = self.panel._check_if_valid_scroll

        def check(widget):
            # Let the page ignore the wheel while it is over a left column that
            # has its own range; on_wheel below scrolls that column instead.
            if self.left_has_wheel():
                return False
            return original(widget)
        self.panel._check_if_valid_scroll = check
        app.bind_all('<MouseWheel>', self.on_wheel, add='+')
        self.tick()

    def active(self):
        try:
            return bool(self.panel.winfo_ismapped() and getattr(self.ws, '_layout_wide', True)
                        and self.ws.source.winfo_manager() == 'grid')
        except Exception:
            return False

    def pointer_over_left(self):
        try:
            x, y = self.app.winfo_pointerxy()
            s = self.ws.source
            return s.winfo_rootx() <= x < s.winfo_rootx() + s.winfo_width() and \
                s.winfo_rooty() <= y < s.winfo_rooty() + s.winfo_height()
        except Exception:
            return False

    def left_has_wheel(self):
        return self.active() and self.overflow > 0 and self.pointer_over_left()

    def on_wheel(self, event):
        if not self.left_has_wheel():
            return
        notches = -event.delta / 120 if event.delta else 0
        # The left column moves inside its pinned range; at either end the page scrolls.
        own = max(0, min(self.overflow, self.pinned, self.own + notches * STEP))
        if own != self.own:
            self.own = own
        elif event.delta:
            self.canvas.yview('scroll', -int(event.delta / 6), 'units')
        self.update()

    def update(self):
        if not self.active():
            if self.pad:
                self.pad = 0; self.own = 0
                try:
                    self.ws.source.grid_configure(pady=0)
                except Exception:
                    pass
            return
        source, output = self.ws.source, self.ws.output
        top = self.canvas.canvasy(0)
        columns_top = self.ws.columns.winfo_rooty() - self.panel.winfo_rooty()
        view = self.canvas.winfo_height()
        left = source.winfo_reqheight()
        right = output.winfo_height()
        self.overflow = max(0, left - (view - 2 * GAP))
        self.own = max(0, min(self.overflow, self.own))
        pinned = self.pinned = max(0, top - columns_top + GAP)
        self.own = max(0, min(self.own, pinned))
        pad = int(max(0, min(pinned - self.own, right - left)))
        if abs(pad - self.pad) >= 1:
            self.pad = pad
            # Moving the column already repaints it; no extra full-window repaint per tick.
            source.grid_configure(pady=(pad, 0))

    def tick(self):
        try:
            if not self.panel.winfo_exists():
                return
            self.update()
        except Exception:
            pass
        self.app.after(40, self.tick)


def install(app):
    workspace = getattr(app, 'design_workspace', None)
    if workspace is None or not hasattr(workspace, 'source'):
        return None
    app.convert_split_scroll = SplitScroll(app, workspace)
    return app.convert_split_scroll
