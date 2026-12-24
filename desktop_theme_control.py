"""Prototype-only native theme button; retains the existing settings adapter."""
import tkinter as tk
import ui_theme as brand
from localization import RawText, tr
from ui_tooltip import Tooltip


class ThemeButton(tk.Button):
    def __init__(self, parent, command, value=0):
        self.value = value
        self.callback = command
        super().__init__(parent, command=self.toggle, takefocus=True,
                         font=('Segoe UI Symbol', 17), relief='flat', bd=0,
                         highlightthickness=2, cursor='hand2')
        self.bind('<Return>', self.activate)
        self.help = Tooltip(self, self.next_action)
        self.bind('<FocusIn>', self.help.schedule, add='+')
        self.bind('<FocusOut>', self.help.hide, add='+')
        self.draw()

    def next_action(self):
        return RawText('→ ' + tr('Koyu' if self.value else 'Açık'))

    def activate(self, event=None):
        self.invoke()
        return 'break'

    def toggle(self):
        self.value = 1 - self.value
        self.callback()

    def get(self): return self.value
    def select(self): self.value = 1; self.draw()
    def deselect(self): self.value = 0; self.draw()

    def transition(self, progress, value):
        self.value = int(value == 'light')
        self.draw()

    def draw(self):
        # Rail uses its unchanged brand surfaces, independently of workspace.
        self.configure(text='☼' if self.value else '◐',
                       background=brand.SURFACE, foreground=brand.TEXT_PRIMARY,
                       activebackground=brand.SEPARATION, activeforeground=brand.TEXT_PRIMARY,
                       highlightbackground=brand.BACKGROUND, highlightcolor=brand.FOCUS)


# Logical (unscaled) geometry, multiplied by the current CustomTkinter widget
# scaling. tk.Button.place() takes raw pixels, so fixed numbers let the
# CTk-scaled caption grow over the button at high DPI.
BUTTON_Y = 24
BUTTON_WIDTH = 32
BUTTON_HEIGHT = 36
BUTTON_FONT_PX = 23            # ~17 pt at 96 DPI, the original size
AREA_MIN_WIDTH = 50            # rail column is 54 wide; padx=2 on each side


def _scaling(widget):
    try:
        return float(widget._get_widget_scaling())
    except Exception:
        return 1.0


def _layout(app):
    area = app.theme_area
    button = app.theme_switch
    caption = getattr(app, 'theme_caption', None)
    if not isinstance(button, ThemeButton):
        return
    scale = _scaling(area)
    top = round(BUTTON_Y * scale)
    try:
        if caption is not None and caption.winfo_ismapped():
            top = max(top, caption.winfo_y() + caption.winfo_height() + round(2 * scale))
    except tk.TclError:
        return
    key = (scale, top)
    if getattr(button, '_scs_layout', None) == key:
        return
    button._scs_layout = key
    button.configure(font=('Segoe UI Symbol', -round(BUTTON_FONT_PX * scale)))
    button.place(relx=.5, y=top, anchor='n', width=round(BUTTON_WIDTH * scale),
                 height=round(BUTTON_HEIGHT * scale))


def install_theme_button(app):
    old = app.theme_switch
    value = old.get()
    # Keep the original allocation in logical units (CTk scales it once and
    # rescales it on DPI changes); widen only up to the rail column so the
    # adjacent rail controls do not move but longer captions get room.
    area = app.theme_area
    # No update_idletasks() here: it laid out the whole half-built window
    # (~1.5 s). Beta.14 rested at the caption's and old switch's own size when
    # the window was laid out already or started light, else at the minimum.
    scale = _scaling(area)
    natural = [area.winfo_reqwidth(), area.winfo_reqheight()]
    caption = getattr(getattr(app, 'theme_caption', None), '_label', None)
    if value and caption is not None:
        natural = [max(natural[0], caption.winfo_reqwidth(), old.winfo_reqwidth()),
                   max(natural[1], caption.winfo_reqheight() + old.winfo_reqheight())]
    width = max(round(natural[0] / scale), AREA_MIN_WIDTH)
    height = max(round(natural[1] / scale), BUTTON_Y + BUTTON_HEIGHT + 2)
    old.pack_forget()
    area.configure(width=width, height=height)
    area.pack_propagate(False)
    app.theme_switch = ThemeButton(area, app.change_theme, value)
    app._prototype_original_theme_switch = old
    _layout(app)
    # DPI change (window moved to another monitor) or caption font change.
    area.bind('<Configure>', lambda e: _layout(app), add='+')
    caption = getattr(app, 'theme_caption', None)
    if caption is not None:
        caption.bind('<Configure>', lambda e: _layout(app), add='+')
