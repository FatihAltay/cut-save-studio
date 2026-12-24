"""Paint every CustomTkinter widget once at startup instead of ~4 times.

While the main window is built it is fully transparent, yet CustomTkinter
repaints a widget's canvas for its constructor, for every configure() of the
later layout/colour/typography layers and for every <Configure> event, and its
option menus and scroll bars flush the whole window's layout each time they are
drawn. Between begin() and finish() a repaint only marks the widget; finish()
lays the window out once and paints each visible widget once with its final
values. Widgets on pages that are not open are painted in short idle slices
after the window is shown, or at once when something needs them earlier.
"""
import time
import tkinter
from collections import deque

import customtkinter
from customtkinter.windows.widgets.core_rendering import CTkCanvas

_CLASSES = ('CTkButton', 'CTkCheckBox', 'CTkComboBox', 'CTkEntry', 'CTkFrame', 'CTkLabel', 'CTkOptionMenu',
            'CTkProgressBar', 'CTkRadioButton', 'CTkScrollbar', 'CTkSlider', 'CTkSwitch', 'CTkTextbox')
SLICE_S = 0.012
SLICE_GAP_MS = 6

_originals = {}      # class -> its own _draw
_pending = {}        # widget -> True, in creation order
_drawings = []       # painters of self-drawn widgets, run before the reveal
_held = []           # scrolled pages whose content is not mapped yet
_later = deque()     # (widget, action): work the shown window does not need yet
_collecting = False
_building = False    # from begin() until the first paint
_starting = False    # from begin() until the idle slices are done


class _NoShapes:
    """Draw engine stand-in: lets CTkButton._draw create its labels only."""

    def __getattr__(self, name):
        return lambda *args, **kwargs: False


_NO_SHAPES = _NoShapes()


def _needs_label(widget):
    return ((getattr(widget, '_text', None) and widget._text_label is None)
            or (widget._image is not None and widget._image_label is None))


def _wrap(cls):
    original = cls.__dict__['_draw']
    is_button = cls is customtkinter.CTkButton

    def _draw(self, no_color_updates=False):
        if _collecting:
            _pending[self] = True
            if is_button and _needs_label(self):
                # Callers bind to and measure the label right after construction.
                engine, self._draw_engine = self._draw_engine, _NO_SHAPES
                try:
                    original(self, False)
                finally:
                    self._draw_engine = engine
            return
        if _pending.pop(self, None) is not None:
            no_color_updates = False    # its colours were never painted
        original(self, no_color_updates)
    _draw._scs_batch = True
    _originals[cls] = original
    cls._draw = _draw


def begin():
    """Start collecting repaints (idempotent)."""
    global _collecting, _starting, _building
    if _collecting:
        return
    _building = True
    for waiting in (_pending, _later, _held, _drawings):
        waiting.clear()     # left over from a window closed while starting
    _starting = True
    if not _originals:
        for name in _CLASSES:
            _wrap(getattr(customtkinter, name))
    CTkCanvas.update_idletasks = lambda self: None
    _collecting = True


def later(widget, action):
    """Run action now, or after the window is shown while the app is starting."""
    if _starting:
        _later.append((widget, action))
    else:
        action()


def drawing(paint):
    """Register a self-drawn widget's painter to run before the window is shown."""
    if _starting:
        _drawings.append(paint)


def prepare_drawings():
    for paint in _drawings:
        try:
            paint()
        except tkinter.TclError:
            pass
    _drawings.clear()


def hold_page(scrollable):
    """While starting, keep a scrolled page's content unmapped until it is open.

    A Tk canvas maps its window items even on a closed page, so the first layout
    created and placed the native windows of every page (~3 ms per window).
    """
    if not _collecting:
        return
    canvas = scrollable._parent_canvas
    canvas.itemconfigure(scrollable._create_window_id, state='hidden')
    _held.append(scrollable)
    canvas.bind('<Map>', lambda event: _release_page(scrollable), add='+')


def _release_page(scrollable):
    if scrollable in _held:
        _held.remove(scrollable)
        if not _collecting:     # opened by the user before its idle slices ran
            _paint_inside(scrollable)
        try:
            scrollable._parent_canvas.itemconfigure(scrollable._create_window_id, state='normal')
        except tkinter.TclError:
            pass


def _is_open(widget):
    """Every ancestor is managed: the widget is mapped by the next layout."""
    tk = widget.tk
    path = str(widget)
    top = str(widget.winfo_toplevel())
    while path != top:
        if not tk.call('winfo', 'manager', path):
            return False
        path = str(tk.call('winfo', 'parent', path))
    return True


def open_visible_pages():
    """Before the first layout: map the content of the pages that are open."""
    # Frames without a visible shape drop their canvas before it is ever mapped.
    for widget in list(_pending):
        drop = getattr(widget, '_drop_flat_shape', None)
        if drop is not None:
            try:
                drop()
            except tkinter.TclError:
                _pending.pop(widget, None)      # destroyed while it was waiting
    for scrollable in list(_held):
        if _is_open(scrollable._parent_canvas):
            _release_page(scrollable)


def _run_later():
    widget, action = _later.popleft()
    try:
        if widget.winfo_exists():
            action()
    except tkinter.TclError:
        pass


def _paint(widget):
    if _pending.pop(widget, None) is None:
        return
    try:
        widget._draw(False)
    except (tkinter.TclError, AttributeError):
        pass    # destroyed while it was waiting


def _uninstall():
    for cls, original in _originals.items():
        if getattr(cls.__dict__.get('_draw'), '_scs_batch', False):
            cls._draw = original
    _originals.clear()


def cancel():
    """Construction failed: put CustomTkinter back as it was."""
    global _collecting, _starting
    _collecting = _starting = False
    _later.clear()
    _held.clear()
    _drawings.clear()
    CTkCanvas.__dict__.get('update_idletasks') and delattr(CTkCanvas, 'update_idletasks')
    _pending.clear()
    _uninstall()


def _box(tk, path):
    x, y = tk.call('winfo', 'rootx', path), tk.call('winfo', 'rooty', path)
    return x, y, x + tk.call('winfo', 'width', path), y + tk.call('winfo', 'height', path)


def paint_on_screen():
    """Paint what waits and can be seen; not what is scrolled out of view."""
    views = {}
    for widget in list(_pending):
        try:
            if not widget.winfo_viewable():
                continue
            path, tk = str(widget), widget.tk
            page = path.rpartition('.!ctkscrollableframe.')[0]
            if page:
                if page not in views:
                    views[page] = _box(tk, page)
                left, top, right, bottom = views[page]
                x0, y0, x1, y1 = _box(tk, path)
                if x1 <= left or x0 >= right or y1 <= top or y0 >= bottom:
                    continue
            _paint(widget)
        except tkinter.TclError:
            _pending.pop(widget, None)


def paint_visible(window):
    """Lay the open page out and paint it, ready to be shown."""
    global _collecting, _building
    open_visible_pages()
    window.update_idletasks()
    if _collecting:
        # Sizes are final now; painting may still map late widgets (auto-hiding
        # scroll bars, wrapped rows), so repeat until nothing visible waits.
        paint_on_screen()
        _collecting = _building = False
        if 'update_idletasks' in CTkCanvas.__dict__:
            del CTkCanvas.update_idletasks
    drain_paint(window)
    paint_on_screen()
    drain_paint(window)


def collecting():
    return _collecting


def starting():
    """The shown window still has closed pages and drop zones to finish."""
    return _starting


def building():
    """The first window is under construction: nothing was ever painted."""
    return _collecting and _building


def paint_all():
    """Paint every waiting widget, closed pages included (theme change)."""
    global _collecting
    collecting, _collecting = _collecting, False
    try:
        for widget in list(_pending):
            _paint(widget)
    finally:
        _collecting = collecting


def _paint_inside(root):
    prefix = str(root) + '.'
    for widget in list(_pending):
        if str(widget).startswith(prefix):
            _paint(widget)


def paint_one(widget):
    if not _collecting:
        _paint(widget)


def paint_inside(root):
    """Paint what waits in this tree (it is about to be mapped)."""
    if not _collecting:
        _paint(root)
        _paint_inside(root)


def waiting():
    return bool(_pending)


def _mapped(event):
    if _pending and not _collecting and event.widget in _pending:
        _paint(event.widget)


def finish_idle(window):
    """Paint the other pages and run the later() work in short slices."""
    def step():
        global _starting
        end = time.perf_counter() + SLICE_S
        while (_pending or _later) and time.perf_counter() < end:
            # Drop zones first: behind ~500 paints of closed pages they refused
            # files for 12 s and more after the window was shown.
            if _later:
                _run_later()
            else:
                _paint(next(iter(_pending)))
        if _pending or _later:
            window.after(SLICE_GAP_MS, step)
        else:
            _starting = False
            _uninstall()
    # A section can open before the slices are done: paint what it shows.
    # (A Tk binding on the window sees the events of every widget inside it.)
    window.bind('<Map>', _mapped, add='+')
    window.after(SLICE_GAP_MS, step)


# ---- the same for one large change while the app runs --------------------
def collect():
    """Mark repaints until paint_collected(); False if already collecting.

    A theme change painted each control up to five times, and every option
    menu flushed the layout of the whole window each time.
    """
    global _collecting
    if _collecting:
        return False
    if not _originals:
        for name in _CLASSES:
            _wrap(getattr(customtkinter, name))
    CTkCanvas.update_idletasks = lambda self: None
    _collecting = True
    return True


def paint_collected(window):
    """Paint what is on screen now, closed pages in idle slices."""
    global _collecting
    if 'update_idletasks' in CTkCanvas.__dict__:
        del CTkCanvas.update_idletasks
    _collecting = False
    paint_on_screen()
    if not _starting:
        window.after(SLICE_GAP_MS, lambda: _slice(window))


def _slice(window):
    if _collecting or _starting:
        return          # whoever collects now goes on with them
    end = time.perf_counter() + SLICE_S
    while _pending and time.perf_counter() < end:
        _paint(next(iter(_pending)))
    if _pending:
        window.after(SLICE_GAP_MS, lambda: _slice(window))
    else:
        _uninstall()


def drain_paint(window, limit_s=1.0):
    """Handle the queued window and idle events (no timers, no nested update()).

    update_idletasks() leaves WM_PAINT/Expose waiting: the window used to appear
    with empty boxes where its labels are, filled in one by one afterwards.
    """
    WINDOW_EVENTS, IDLE_EVENTS, DONT_WAIT = 4, 32, 2
    end = time.perf_counter() + limit_s
    while window.tk.dooneevent(WINDOW_EVENTS | IDLE_EVENTS | DONT_WAIT) and time.perf_counter() < end:
        pass
