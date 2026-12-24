"""Wheel scrolling and scrollbars of every Modern page (Windows CustomTkinter).

Wheel: measured before this module, one notch moved the Download page 24 px
over a control but 144 px (to the very end) over empty space: CTk's own
handler scrolled 20 "units" and that page's unit was 24 px. Supported sites
and Settings moved 20 px per notch (5 000 px of sites = 260 notches). Now one
handler serves every CTkScrollableFrame: a notch is STEP logical pixels
(DPI-scaled), touchpad deltas are proportional, and the page moves there in
one step per notch (an eased glide doubled rows at the bottom edge).

Scrollbar: hidden and taking no room. It is laid over the page's right edge
and fades in (canvas colour -> controlborder in a few steps; CTk has no real
transparency) while the pointer is over that strip or the page is being
scrolled, then fades out. A page whose content fits never shows it.

Classic never loads this.
"""
import time
import tkinter as tk

import startup_batch

STEP = 80            # logical pixels per wheel notch (delta 120)
# Share of the remaining distance per frame. 1.0 = the notch lands at once.
# An eased glide (0.38 and 0.6 tried) was filmed with single frames showing the
# row entering at the bottom edge twice (Tk maps those controls one paint
# late); landing at once showed none. Kept configurable for a later attempt.
GLIDE = 1.0
FRAME_MS = 12
BAR_WIDTH = 10       # logical pixels
STRIP = 18           # logical pixels at the page's right edge that reveal the bar
FADE_IN = 0.34       # level change per tick (~4 ticks)
FADE_OUT = 0.2
TICK_MS = 40
SHOW_AFTER_WHEEL_S = 0.9
WHEEL_MODIFIERS = 0x0001 | 0x0004  # Shift, Control: timelines zoom/pan with these


def _mix(a, b, t):
    try:
        return '#' + ''.join(f'{round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t):02x}' for i in (1, 3, 5))
    except (TypeError, ValueError):
        return b


class SmoothScroll:
    def __init__(self, app):
        self.app = app
        self.frames = []          # registered CTkScrollableFrames
        self.glides = {}          # canvas -> [position, target, after id]
        self.bars = {}            # frame -> state dict
        self.pointer = self.real_pointer
        import customtkinter
        self.base = customtkinter.CTkScrollableFrame
        self.take_over_wheel()
        self.register_all(app)
        self.tick()

    # ---- registry -------------------------------------------------------
    def register_all(self, root):
        stack = [root]
        while stack:
            widget = stack.pop()
            if isinstance(widget, self.base):
                self.register(widget)
            try:
                stack.extend(widget.winfo_children())
            except tk.TclError:
                pass

    def register(self, frame):
        if frame in self.bars or getattr(frame, '_orientation', 'vertical') != 'vertical':
            return
        self.frames.append(frame)
        canvas = frame._parent_canvas
        canvas._scs_scroll_owner = frame
        frame._parent_frame._scs_scroll_owner = frame
        try:
            # Pixel positions: a coarser increment rounds every glide step.
            canvas.configure(yscrollincrement=1)
        except tk.TclError:
            pass
        bar = frame._scrollbar
        bar._scs_autohide = True  # desktop_workspace_colors leaves its colours to us
        try:
            # It now lies over the page's edge: slimmer than CTk's 16 px.
            bar.configure(width=BAR_WIDTH)
            bar.configure(command=lambda *view: self.steady(canvas, lambda: canvas.yview(*view)))
        except (tk.TclError, ValueError):
            pass
        self.bars[frame] = {'level': 0.0, 'shown': None, 'colors': None, 'wheel_at': 0.0, 'fits': True}
        self.detach_bar(frame)

        def scrolled(first, last, frame=frame):
            try:
                frame._scrollbar.set(first, last)
            except tk.TclError:
                pass
            self.bars[frame]['fits'] = float(last) - float(first) >= 0.999
        canvas.configure(yscrollcommand=scrolled)
        frame._scs_scrolled = scrolled

    def detach_bar(self, frame):
        """Out of the frame's grid, and no column kept for it (no gutter)."""
        bar = frame._scrollbar
        try:
            if bar.winfo_manager() == 'grid':
                bar.grid_remove()
            # desktop_workspace_interactions reserved the bar's width as a
            # column minimum (and re-reserves it when the bar is resized).
            if int(frame._parent_frame.grid_columnconfigure(1, 'minsize') or 0):
                frame._parent_frame.grid_columnconfigure(1, minsize=0)
        except tk.TclError:
            pass

    def alive(self, frame):
        try:
            return bool(frame.winfo_exists())
        except tk.TclError:
            return False

    # ---- wheel ----------------------------------------------------------
    def take_over_wheel(self):
        """One wheel handler instead of one per scrollable frame."""
        base = self.base
        if not getattr(base, '_scs_wheel_disabled', False):
            # Frames built later (Settings drawer) bind CTk's handler to 'all'
            # again; make it inert so only this module scrolls.
            base._mouse_wheel_all = lambda frame, event: None
            base._scs_wheel_disabled = True
        self.app.bind_all('<MouseWheel>', self.wheel)  # replaces CTk's and split scroll's handlers

    def wheel(self, event):
        if not getattr(event, 'delta', 0) or event.state & WHEEL_MODIFIERS:
            return None
        widget = event.widget
        if isinstance(widget, str):
            return None
        try:
            if widget.winfo_class() in ('Listbox', 'Text', 'Treeview'):
                return None  # scrolls itself
        except tk.TclError:
            return None
        split = getattr(self.app, 'convert_split_scroll', None)
        if split is not None and split.column_wheel(event):
            return 'break'
        frame = self.owner(widget)
        if frame is None and split is not None and split.pointer_over_left() and split.shown():
            frame = split.panel
        if frame is None:
            return None
        self.scroll(frame, event.delta)
        return 'break'

    def owner(self, widget):
        while widget is not None:
            owner = getattr(widget, '_scs_scroll_owner', None)
            if owner is not None:
                return owner
            if isinstance(widget, self.base):
                self.register(widget)
                return widget
            widget = getattr(widget, 'master', None)
        return None

    def scroll(self, frame, delta):
        canvas = frame._parent_canvas
        try:
            first, last = canvas.yview()
            view = canvas.winfo_height()
        except tk.TclError:
            return
        if last - first >= 0.999 or view <= 1:
            return
        total = view / (last - first)
        limit = total - view
        glide = self.glides.get(canvas)
        if glide is None:
            glide = self.glides[canvas] = [first * total, first * total, None]
        elif glide[2] is None:
            glide[0] = glide[1] = first * total  # moved by other means (scrollbar drag)
        scale = frame._get_widget_scaling() if hasattr(frame, '_get_widget_scaling') else 1.0
        glide[1] = max(0.0, min(limit, glide[1] - delta / 120 * STEP * scale))
        state = self.bars.get(frame)
        if state is not None:
            state['wheel_at'] = time.monotonic()
        if glide[2] is None:
            self.glide(canvas, total)

    def glide(self, canvas, total):
        glide = self.glides.get(canvas)
        if glide is None:
            return
        position, target = glide[0], glide[1]
        position += (target - position) * GLIDE
        if abs(target - position) < 0.75:
            position = target
        glide[0] = position
        def move():
            canvas.yview_moveto(round(position) / total)
            fill = getattr(self.owner(canvas), '_scs_fill', None)
            if fill is not None:
                fill()      # rows still being built in the background (widget_slices)
            if startup_batch.waiting():
                startup_batch.paint_on_screen()     # built, not painted yet
            # Move the canvas and every embedded control in one pass: left to
            # later idle turns, a row was drawn at its old and new place for a
            # frame (filmed as doubled labels).
            canvas.update_idletasks()
        glide[2] = 'moving'  # notches arriving meanwhile only move the target
        try:
            self.steady(canvas, move)
        except tk.TclError:
            glide[2] = None
            return
        if position == glide[1]:
            glide[2] = None
            return
        glide[2] = self.app.after(FRAME_MS, lambda: self.glide(canvas, total))

    def steady(self, canvas, move):
        """Show the step once the strip that came into view is painted too."""
        steady = getattr(getattr(self.app, 'ui_polish', None), 'steady', None)
        return steady(canvas, move) if steady is not None else move()

    # ---- scrollbar --------------------------------------------------------
    def real_pointer(self):
        return self.app.winfo_pointerxy()

    def fits(self, frame):
        try:
            first, last = frame._parent_canvas.yview()
        except tk.TclError:
            return True
        return last - first >= 0.999

    def hovered(self, frame, point):
        host = frame._parent_frame
        try:
            if not host.winfo_ismapped():
                return False
            x, y = point
            left, top = host.winfo_rootx(), host.winfo_rooty()
            right, bottom = left + host.winfo_width(), top + host.winfo_height()
            strip = STRIP * (frame._get_widget_scaling() if hasattr(frame, '_get_widget_scaling') else 1.0)
            if not (right - strip <= x < right and top <= y < bottom):
                return False
            # Only if this window is the one under the pointer (not a popup over it).
            under = host.winfo_containing(x, y)
            return under is not None and under.winfo_toplevel() is host.winfo_toplevel()
        except (tk.TclError, KeyError):
            return False

    def tick(self):
        try:
            if not self.app.winfo_exists():
                return
        except tk.TclError:
            return
        try:
            point = self.pointer()
        except Exception:
            point = (-1, -1)
        now = time.monotonic()
        for frame in list(self.frames):
            if not self.alive(frame):
                self.frames.remove(frame); self.bars.pop(frame, None)
                continue
            try:
                self.update_bar(frame, point, now)
            except tk.TclError:
                pass
        self.app.after(TICK_MS, self.tick)

    def update_bar(self, frame, point, now):
        state = self.bars[frame]
        bar = frame._scrollbar
        self.detach_bar(frame)  # CTk re-grids it on DPI/size changes
        mapped = frame._parent_frame.winfo_ismapped()
        wanted = 0.0
        if mapped and not self.fits(frame):
            if self.hovered(frame, point) or now - state['wheel_at'] < SHOW_AFTER_WHEEL_S:
                wanted = 1.0
        level = state['level']
        if wanted > level:
            level = min(wanted, level + FADE_IN)
        elif wanted < level:
            level = max(wanted, level - FADE_OUT)
        state['level'] = level
        if level <= 0.0:
            if state['shown']:
                tk.Place.place_forget(bar)
                state['shown'] = False
            return
        from desktop_workspace_colors import PALETTES
        mode = getattr(getattr(self.app, 'theme_transition', None), 'value', 'dark')
        p = PALETTES.get(mode, PALETTES['dark'])
        bg = str(frame._parent_canvas.cget('background'))
        colors = (bg, _mix(bg, p['controlborder'], level), _mix(bg, p['text'], level))
        if colors != state['colors']:
            state['colors'] = colors
            bar.configure(fg_color=bg, bg_color=bg, button_color=colors[1], button_hover_color=colors[2])
        if not state['shown']:
            # Over the page's right edge, in the frame's own pixels: no gutter.
            tk.Place.place_configure(bar, relx=1.0, rely=0.0, relheight=1.0, anchor='ne', x=0, y=0)
            tk.Misc.tkraise(bar)
            state['shown'] = True


def install(app):
    existing = getattr(app, 'smooth_scroll', None)
    if existing is not None:
        return existing
    app.smooth_scroll = SmoothScroll(app)
    import localized_widgets
    original = localized_widgets.CTkScrollableFrame.__init__
    if not getattr(original, '_scs_registers', False):
        def init(frame, *args, **kwargs):
            original(frame, *args, **kwargs)
            manager = getattr(frame._root(), 'smooth_scroll', None)
            if manager is not None:
                manager.register(frame)
        init._scs_registers = True
        localized_widgets.CTkScrollableFrame.__init__ = init
    panel = getattr(app, 'public_url_panel', None)
    tag = getattr(panel, 'wheel_tag', None)
    if tag:
        # The Download page's own tag runs before 'all'; send it here too.
        panel.bind_class(tag, '<MouseWheel>', app.smooth_scroll.wheel)
    return app.smooth_scroll
