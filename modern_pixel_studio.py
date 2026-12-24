"""Modern "Piksel Art" tab: photo -> game-ready pixel art PNG at an exact size.

A separate tab under Download and Convert in the icon rail, laid out like
Convert (design rules: .claude/skills/cut-save-studio-tasarim). Photos are
dropped or added into a queue; the selected one is previewed, "Tümünü kaydet"
saves every queued photo with the same settings. The engine is game_sprite;
Classic never imports this module.
"""
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog
import localized_widgets as ctk
from localization import Message, RawText, LocalizedError, tr

CUSTOM = 'Özel ölçü'
TAGS = {'karakter': '48×64 (karakter)', 'portre': '96×96 (portre)', 'ekran': '640×360 (ekran)'}
DEBOUNCE_MS = 150
IMAGE_TYPES = ('*.png', '*.jpg', '*.jpeg', '*.webp', '*.bmp', '*.gif', '*.tif', '*.tiff')
TAB = 'pixel'
MAX_ITEMS = 500
STATES = {'queued': 'Bekliyor', 'running': 'İşleniyor', 'done': 'Tamamlandı', 'failed': 'Hata'}
# One pixel heart: a generic "pixels" mark drawn as rectangles (no font glyph).
ICON = ('.XX.XX.', 'XXXXXXX', 'XXXXXXX', '.XXXXX.', '..XXX..', '...X...')


def preset_values():
    import game_sprite as gs
    values = [TAGS.get(tag, label) for label, _w, _h, tag in gs.PRESETS]
    return values + [CUSTOM]


def size_for(value):
    import game_sprite as gs
    for label, w, h, tag in gs.PRESETS:
        if value in (label, TAGS.get(tag)):
            return w, h
    return None


def palette(app):
    from desktop_workspace_colors import PALETTES
    return PALETTES.get(getattr(getattr(app, 'theme_transition', None), 'value', 'dark'), PALETTES['dark'])


def pin_inner(widget, background, foreground=None):
    """Paint CTk's inner Tk label(s) and keep the theme fade off them."""
    for name in ('_text_label', '_image_label'):
        label = getattr(widget, name, None)
        if label is None:
            continue
        values = {'background': background}
        if foreground is not None and name == '_text_label':
            values['foreground'] = foreground
        label.configure(**values)
        label._theme_fixed_colors = dict(values)


class RailButton(tk.Canvas):
    """Rail entry drawn as crisp rectangles in the rail's own current colours."""

    def __init__(self, master, app, command, icon=None):
        import customtkinter
        self.app = app; self.command = command; self.icon = icon or ICON
        self.scale = customtkinter.ScalingTracker.get_widget_scaling(master)
        w, h = round(48 * self.scale), round(44 * self.scale)
        super().__init__(master, width=w, height=h, highlightthickness=0, bd=0, takefocus=1, cursor='hand2')
        self.active = False; self.hover = False; self.key = None
        self.bind('<Button-1>', lambda e: self.command())
        self.bind('<Return>', lambda e: self.command()); self.bind('<space>', lambda e: self.command())
        self.bind('<Enter>', lambda e: self.set_hover(True)); self.bind('<Leave>', lambda e: self.set_hover(False))
        self.bind('<FocusIn>', lambda e: self.draw(True)); self.bind('<FocusOut>', lambda e: self.draw(True))
        # A plain Canvas is not rescaled by CustomTkinter: follow the monitor
        # scale like the CTkButtons beside it, or the icon stays 100 % sized
        # and slides to the right edge of the wider rail on a 300 % monitor.
        self._scaling_callback = self.set_scaling
        customtkinter.ScalingTracker.add_widget(self._scaling_callback, self)
        self.after(60, self.tick)
        import startup_batch
        startup_batch.drawing(self.draw)    # not a white square until the first tick

    def set_scaling(self, widget_scaling, window_scaling=None):
        if abs(widget_scaling - self.scale) < 1e-6:
            return
        self.scale = widget_scaling
        try:
            self.configure(width=round(48 * widget_scaling), height=round(44 * widget_scaling))
        except tk.TclError:
            return
        self.draw(True)

    def destroy(self):
        import customtkinter
        customtkinter.ScalingTracker.remove_widget(self._scaling_callback, self)
        super().destroy()

    def colors(self):
        rail = self.app.nav_frame
        background = rail._apply_appearance_mode(rail.cget('fg_color'))
        other = self.app.btn_nav_convert
        p = palette(self.app)
        import ui_theme as brand
        dark = getattr(getattr(self.app, 'theme_transition', None), 'value', 'dark') != 'light'
        text = (brand.DARK if dark else brand.LIGHT)['TEXT_PRIMARY']
        muted = (brand.DARK if dark else brand.LIGHT)['TEXT_SECONDARY']
        hover = other._apply_appearance_mode(other.cget('hover_color'))
        return background, (text if self.active else muted), hover, p['focus']

    def set_hover(self, on):
        self.hover = on; self.draw(True)

    def set_active(self, on):
        if self.active != on:
            self.active = on; self.draw(True)

    def draw(self, force=False):
        try:
            background, fg, hover, focus = self.colors()
        except (tk.TclError, AttributeError):
            return
        focused = self.focus_get() is self
        key = (background, fg, hover, self.hover, focused)
        if key == self.key and not force:
            return
        self.key = key
        self.configure(background=hover if self.hover else background)
        self.delete('all')
        cell = max(2, round(3 * self.scale))
        w, h = int(self.cget('width')), int(self.cget('height'))
        x0 = w - round(24 * self.scale) - (len(self.icon[0]) * cell) // 2
        y0 = (h - len(self.icon) * cell) // 2
        for row, line in enumerate(self.icon):
            for col, mark in enumerate(line):
                if mark == 'X':
                    x, y = x0 + col * cell, y0 + row * cell
                    self.create_rectangle(x, y, x + cell - 1, y + cell - 1, fill=fg, outline='')
        if focused:
            self.create_rectangle(1, 1, w - 2, h - 2, outline=focus)

    def tick(self):
        if not self.winfo_exists():
            return
        if self.winfo_ismapped():
            self.draw()
        self.after(300, self.tick)




class RemoveMark(tk.Canvas):
    """Queue row "remove" mark: two drawn strokes, never a font glyph."""

    def __init__(self, master, command, scale):
        self.size = max(16, round(20 * scale))
        super().__init__(master, width=self.size, height=self.size, highlightthickness=0, bd=0,
                         cursor='hand2', takefocus=1)
        self.command = command; self.key = None; self.hover = False; self.colors = None
        self.bind('<Button-1>', lambda e: self.command())
        self.bind('<Return>', lambda e: self.command()); self.bind('<space>', lambda e: self.command())
        self.bind('<Enter>', lambda e: self.set_hover(True)); self.bind('<Leave>', lambda e: self.set_hover(False))

    def set_hover(self, on):
        self.hover = on
        if self.colors:
            self.paint(*self.colors)

    def paint(self, background, color, hover_background):
        self.colors = (background, color, hover_background)
        key = (background, color, hover_background, self.hover)
        if key == self.key:
            return
        self.key = key
        self.configure(background=hover_background if self.hover else background)
        self.delete('all')
        m = round(self.size * 0.3); n = self.size - m; width = max(1, round(self.size / 12))
        self.create_line(m, m, n, n, fill=color, width=width)
        self.create_line(m, n, n, m, fill=color, width=width)


class Item:
    def __init__(self, path):
        self.path = path; self.state = 'queued'; self.message = ''; self.output = None; self.row = None


def shorten(text, limit):
    text = str(text)
    if len(text) <= limit:
        return text
    keep = (limit - 1) // 2
    return text[:keep] + '…' + text[-keep:]


def image_paths(paths):
    """Files and folders (searched recursively) -> image files, plus how many were skipped."""
    found, skipped = [], 0
    suffixes = {pattern[1:] for pattern in IMAGE_TYPES}
    for value in paths:
        path = Path(value)
        if path.is_dir():
            for root, _dirs, files in os.walk(path):
                for name in sorted(files):
                    child = Path(root) / name
                    if child.suffix.lower() in suffixes:
                        found.append(child)
                    else:
                        skipped += 1
        elif path.is_file() and path.suffix.lower() in suffixes:
            found.append(path)
        else:
            skipped += 1
    return [os.path.normpath(str(p)) for p in found], skipped


def open_image(path):
    """First frame with its EXIF kept; game_sprite orients it."""
    from PIL import Image
    with Image.open(path) as im:
        im.seek(0)
        im.load()
        return im.copy()


class PixelStudio:
    """Pixel Art page in the design language of Download and Convert.

    The page is painted by the same passes as the other pages (see
    app.workspace_extra_roots), so nothing here picks colours or fonts itself.
    """

    def __init__(self, app):
        self.app = app
        self.items = []; self.selected = None
        self.result = None; self.result_key = None
        self.events = queue.SimpleQueue(); self._pending = None; self._generation = 0
        self.running = False; self.cancel_event = threading.Event()
        self.folder = None; self.photo = None; self.paint_key = None
        import game_sprite as gs
        self.gs = gs
        self.build_rail()
        self.build_panel()
        self.build_footer()
        self.wire_navigation()
        roots = list(getattr(app, 'workspace_extra_roots', ()))
        app.workspace_extra_roots = roots + [self.panel, self.footer]
        self.attach_drop()
        self.refresh_language()
        self.panel.after(80, self.poll)
        self.panel.after(400, self.tick)

    # ---- rail ---------------------------------------------------------
    def build_rail(self):
        app = self.app
        self.rail = ctk.CTkFrame(app.nav_frame, fg_color='transparent', width=54, height=46)
        self.rail.pack(fill='x', pady=4, after=app.f_nav_conv)
        self.indicator = ctk.CTkFrame(self.rail, width=3, height=24, fg_color='transparent', corner_radius=2)
        self.indicator.place(x=0, y=11)
        self.button = RailButton(self.rail, app, lambda: self.open_tab())
        self.button.pack(side='right')
        from ui_tooltip import Tooltip
        self.tooltip = Tooltip(self.button, lambda: tr('Piksel Art'))

    def open_tab(self):
        polish = getattr(self.app, 'ui_polish', None)
        switch = getattr(polish, 'curtained', None)
        (switch or self.app.sekme_degistir)(TAB)

    def shown(self):
        return getattr(self.app, 'service_selected', None) == TAB

    def wire_navigation(self):
        app = self.app
        original = app.sekme_degistir

        def switch(tab):
            if tab != TAB:
                self.footer.pack_forget()
                self.panel.pack_forget()
                result = original(tab)
                self.button.set_active(False)
                return result
            original(TAB)
            # Same as the other tabs: the archive pane closes.
            if str(app.sag_frame) in tuple(map(str, app.paned.panes())):
                app.paned.forget(app.sag_frame)
            app.library_visible = False
            # Footer first: the scrolled page takes the rest (as on Convert).
            self.footer.pack(side='bottom', fill='x')
            self.panel.pack(side='top', fill='both', expand=True)
            self.panel.lift(); self.footer.lift()
            self.button.set_active(True)
            self.repaint()
        app.sekme_degistir = switch
        refresh = app.refresh_navigation

        def refresh_navigation():
            refresh()
            self.paint_indicator()
        app.refresh_navigation = refresh_navigation
        help = getattr(app, 'navigation_help', None)
        if help is not None:
            try:
                help.attach(self.button, 'Piksel Art')
            except Exception:
                pass
        theme = app.apply_theme

        def apply_theme(value, initial=False):
            result = theme(value, initial=initial)
            self.repaint()      # with the rest of the window, not on a later timer
            return result
        app.apply_theme = apply_theme
        language = app.change_language

        def change_language(value):
            result = language(value)
            self.refresh_language()
            return result
        app.change_language = change_language
        if getattr(app.language_menu, 'callback', None) is not None:
            app.language_menu.callback = change_language

    def paint_indicator(self):
        # White in dark theme, black in light theme, like the other rail markers.
        wanted = palette(self.app)['text'] if self.shown() else 'transparent'
        if str(self.indicator.cget('fg_color')) != wanted:
            self.indicator.configure(fg_color=wanted)

    # ---- page ---------------------------------------------------------
    def build_panel(self):
        app = self.app; gs = self.gs
        import ui_theme as brand
        muted = brand.TEXT_SECONDARY
        panel = self.panel = ctk.CTkScrollableFrame(app.orta_kapsayici, fg_color=brand.BACKGROUND, corner_radius=0)
        panel._workspace_root_canvas = True
        self.heading = ctk.CTkLabel(panel, text='Piksel Art', anchor='w', font=ctk.CTkFont(size=26, weight='bold'))
        self.heading.pack(fill='x', padx=24, pady=(16, 8))
        columns = self.columns = ctk.CTkFrame(panel, fg_color='transparent')
        columns.pack(fill='both', expand=True, padx=24, pady=(0, 24))
        columns.grid_columnconfigure(0, weight=5, uniform='pixel'); columns.grid_columnconfigure(1, weight=4, uniform='pixel')

        # Left: source, drop zone that becomes the preview, and the queue.
        source = self.source = ctk.CTkFrame(columns, fg_color='transparent', corner_radius=0)
        ctk.CTkLabel(source, text='Kaynak', anchor='w', font=ctk.CTkFont(size=18, weight='bold')).pack(fill='x', pady=(16, 12))
        zone = self.zone = ctk.CTkFrame(source, height=280, corner_radius=16, fg_color=brand.SURFACE_RAISED, border_width=0)
        zone._workspace_surface = 'neutralhover'
        zone.pack(fill='x', pady=(0, 12)); zone.pack_propagate(False)
        self.hint = ctk.CTkLabel(zone, text='', justify='center')
        self.hint.place(relx=.5, rely=.5, anchor='center', relwidth=.9, relheight=.8)
        from desktop_ui_wave2 import DropArrow
        self.arrow = DropArrow(self.hint)
        self.arrow.place(relx=.5, rely=.5, y=-30, anchor='center')
        self.view = tk.Label(zone, bd=0, highlightthickness=0, cursor='arrow')
        actions = ctk.CTkFrame(source, fg_color='transparent'); actions.pack(fill='x', pady=(0, 8))
        self.choose = ctk.CTkButton(actions, text='Fotoğraf ekle', height=40, command=self.pick)
        self.choose.pack(side='left')
        self.clear = ctk.CTkButton(actions, text='Kuyruğu temizle', height=40, command=self.clear_queue)
        self.list = ctk.CTkFrame(source, fg_color='transparent', corner_radius=0)
        self.list.pack(fill='x')

        # Right: output settings box.
        box = self.box = ctk.CTkFrame(columns, corner_radius=12, fg_color=brand.SURFACE)
        box._workspace_surface = 'panel'
        ctk.CTkLabel(box, text='Çıktı ayarları', anchor='w', font=ctk.CTkFont(size=18, weight='bold')).pack(fill='x', padx=20, pady=(18, 12))
        inner = ctk.CTkFrame(box, fg_color='transparent'); inner.pack(fill='x', padx=16, pady=(0, 18))
        ctk.CTkLabel(inner, text='Hedef ölçü', anchor='w', text_color=muted).pack(fill='x', padx=8)
        self.size = ctk.CTkOptionMenu(inner, values=preset_values(), height=38, command=lambda _v: self.size_changed())
        self.size.set(TAGS['karakter']); self.size.pack(fill='x', padx=8, pady=(4, 12))
        self.custom = ctk.CTkFrame(inner, fg_color='transparent')
        self.custom_w = ctk.CTkEntry(self.custom, width=90, height=38, placeholder_text='64')
        self.custom_h = ctk.CTkEntry(self.custom, width=90, height=38, placeholder_text='64')
        self.custom_w.pack(side='left'); ctk.CTkLabel(self.custom, text=RawText('×'), width=24).pack(side='left')
        self.custom_h.pack(side='left'); ctk.CTkLabel(self.custom, text='piksel', anchor='w', text_color=muted).pack(side='left', padx=(8, 0))
        for entry in (self.custom_w, self.custom_h):
            entry.bind('<KeyRelease>', lambda e: self.changed(), add='+')
        self.custom_anchor = ctk.CTkFrame(inner, fg_color='transparent', height=1); self.custom_anchor.pack(fill='x')
        level = ctk.CTkFrame(inner, fg_color='transparent'); level.pack(fill='x', padx=8)
        ctk.CTkLabel(level, text='Pixel art düzeyi', anchor='w', text_color=muted).pack(side='left')
        self.level_value = ctk.CTkLabel(level, text=RawText('0 / 10')); self.level_value.pack(side='right')
        low, high = gs.LEVEL_RANGE
        self.level = ctk.CTkSlider(inner, from_=low, to=high, number_of_steps=high - low, command=self.level_moved)
        self.level.set(gs.DEFAULTS['level']); self.level.pack(fill='x', padx=8, pady=(6, 14))
        ctk.CTkLabel(inner, text='Renk sayısı', anchor='w', text_color=muted).pack(fill='x', padx=8)
        self.colors = ctk.CTkOptionMenu(inner, values=[str(n) for n in gs.COLOR_CHOICES], height=38, command=lambda _v: self.changed())
        self.colors.set(str(gs.DEFAULTS['colors'])); self.colors.pack(fill='x', padx=8, pady=(4, 12))
        self.dither = ctk.CTkCheckBox(inner, text='Titreme (dither)', command=self.changed); self.dither.pack(anchor='w', padx=8, pady=4)
        self.outline = ctk.CTkCheckBox(inner, text='1 piksel dış çizgi', command=self.changed); self.outline.pack(anchor='w', padx=8, pady=4)
        separator = ctk.CTkFrame(inner, height=1, corner_radius=0, fg_color=brand.SEPARATION)
        separator._workspace_surface = 'divider'
        separator.pack(fill='x', padx=8, pady=16)
        self.folder_button = ctk.CTkButton(inner, text='Çıktı klasörünü seç', height=36, command=self.pick_folder)
        self.folder_button.pack(anchor='w', padx=8)
        self.folder_label = ctk.CTkLabel(inner, text='', anchor='w', justify='left', text_color=muted, font=ctk.CTkFont(size=13))
        self.folder_label.pack(fill='x', padx=8, pady=(6, 0))
        self.layout_columns(True)
        panel._parent_canvas.bind('<Configure>', self.resized, add='+')

    def build_footer(self):
        import ui_theme as brand
        from desktop_design_preview import accessible
        footer = self.footer = ctk.CTkFrame(self.app.orta_kapsayici, corner_radius=0, fg_color=brand.SURFACE)
        footer._workspace_surface = 'panel'
        footer.grid_columnconfigure(0, weight=1)
        self.status = ctk.CTkLabel(footer, text='', anchor='w', text_color=brand.TEXT_SECONDARY)
        self.status.grid(row=0, column=0, sticky='ew', padx=24, pady=(12, 0))
        self.metric = ctk.CTkLabel(footer, text='', anchor='e', text_color=brand.TEXT_SECONDARY)
        self.metric.grid(row=0, column=1, sticky='e', padx=24, pady=(12, 0))
        self.progress = ctk.CTkProgressBar(footer, height=4)
        self.progress.set(0)
        self.progress.grid(row=1, column=0, columnspan=2, sticky='ew', padx=24, pady=(8, 12))
        self.cancel = ctk.CTkButton(footer, text='İşlemi iptal et', height=40, command=self.cancel_run, state='disabled')
        self.cancel.grid(row=2, column=0, sticky='w', padx=24, pady=(0, 12))
        self.save = ctk.CTkButton(footer, text='Tümünü kaydet', height=40, width=350, command=self.save_all, state='disabled')
        self.save._workspace_primary = True
        self.save.grid(row=2, column=1, sticky='e', padx=24, pady=(0, 12))
        accessible(self.save); accessible(self.cancel)

    def attach_drop(self):
        from native_drop import attach
        self.drop = attach(self.zone, self.add_paths, self.status)
        if self.drop is None:
            return
        for widget in (self.panel, self.panel._parent_canvas, self.footer):
            try:
                self.drop.register(widget)
            except tk.TclError:
                pass

        # Monochrome drop highlight (FileDrop's own uses the old blue).
        def highlight(on):
            p = palette(self.app)
            self.zone.configure(border_width=2 if on else 0, border_color=p['focus'] if on else p['neutralhover'])
            return 'copy'
        self.drop.highlight = highlight

    def layout_columns(self, wide):
        if getattr(self, 'wide', None) == wide:
            return
        self.wide = wide
        if wide:
            self.source.grid(row=0, column=0, columnspan=1, sticky='new', padx=(0, 20), pady=0)
            self.box.grid(row=0, column=1, columnspan=1, sticky='new', pady=(16, 0))
        else:
            self.source.grid(row=0, column=0, columnspan=2, sticky='new', padx=0, pady=0)
            self.box.grid(row=1, column=0, columnspan=2, sticky='new', pady=(20, 0))

    def scale(self):
        import customtkinter
        return customtkinter.ScalingTracker.get_widget_scaling(self.panel)

    def resized(self, event):
        width = event.width / self.scale()
        from desktop_ui_wave2 import CONTENT_WIDTH
        pad = max(24, int((width - CONTENT_WIDTH) / 2) // 4 * 4)
        if pad != getattr(self, '_pad', None):
            self._pad = pad
            self.heading.pack_configure(padx=pad); self.columns.pack_configure(padx=pad)
        content = width - 2 * pad
        self.layout_columns(content >= (760 if getattr(self, 'wide', True) else 820))
        if round(content / 8) != getattr(self, '_content_key', None):
            self._content_key = round(content / 8)
            self.panel.after_idle(self.show)

    # ---- settings -----------------------------------------------------
    def target(self):
        value = self.size.get()
        if value == CUSTOM:
            try:
                return int(self.custom_w.get().strip()), int(self.custom_h.get().strip())
            except ValueError:
                low, high = self.gs.SIZE_RANGE
                raise LocalizedError('Ölçü {0}–{1} piksel arasında olmalı.', low, high)
        return size_for(value)

    def options(self):
        w, h = self.target()
        return dict(width=w, height=h, level=int(round(self.level.get())), colors=int(self.colors.get()),
                    dither=bool(self.dither.get()), outline=bool(self.outline.get()))

    def size_changed(self):
        if self.size.get() == CUSTOM:
            if not self.custom_w.get():
                w, h = self.result.size if self.result is not None else (64, 64)
                self.custom_w.insert(0, str(w)); self.custom_h.insert(0, str(h))
            self.custom.pack(fill='x', padx=8, pady=(0, 12), before=self.custom_anchor)
        else:
            self.custom.pack_forget()
        self.changed()

    def level_moved(self, value):
        text = f'{int(round(value))} / 10'
        if self.level_value.cget('text') != text:
            self.level_value.configure(text=RawText(text))
        self.changed()

    def output_folder(self, item=None):
        folder = self.folder or getattr(self.app, 'c_hedef_klasor', None)
        if not folder and item is not None:
            folder = str(Path(item.path).parent)
        return folder or os.path.expanduser('~')

    def pick_folder(self):
        folder = filedialog.askdirectory(parent=self.app, initialdir=self.output_folder(), title=tr('Çıktı klasörünü seç'))
        if folder:
            self.folder = os.path.normpath(folder)
            self.refresh_folder()

    def refresh_folder(self):
        text = RawText(shorten(os.path.normpath(self.output_folder(self.items[0] if self.items else None)), 56))
        if str(self.folder_label.cget('text')) != str(text):
            self.folder_label.configure(text=text)

    # ---- queue --------------------------------------------------------
    def pick(self):
        start = (str(Path(self.items[-1].path).parent) if self.items else None) or getattr(self.app, 'c_hedef_klasor', None) or os.path.expanduser('~')
        paths = filedialog.askopenfilenames(parent=self.app, initialdir=start, title=tr('Fotoğraf ekle'),
                                            filetypes=[(tr('Görseller'), ' '.join(IMAGE_TYPES))])
        if paths:
            self.add_paths(list(paths))

    def in_one_step(self, change):
        """The queue rows and the preview they lead to appear together."""
        polish = getattr(self.app, 'ui_polish', None)
        if polish is None or getattr(polish.ws, 'tab', None) != TAB or polish.switching:
            return change()

        def complete():
            result = change()
            if self._pending is not None:
                self.panel.after_cancel(self._pending)
                self.render()
                if self.option_error is None:
                    try:    # usually ready in a few milliseconds
                        event = self.events.get(timeout=0.35)
                        getattr(self, 'on_' + event[0])(*event[1:])
                    except queue.Empty:
                        pass    # poll() shows it when it is there
            return result
        return polish.frozen(complete)

    def add_paths(self, paths):
        return self.in_one_step(lambda: self._add_paths(paths))

    def _add_paths(self, paths):
        found, skipped = image_paths(paths)
        known = {item.path for item in self.items}
        added = []
        for path in found:
            if path in known or len(self.items) >= MAX_ITEMS:
                continue
            known.add(path)
            item = Item(path); self.items.append(item); added.append(item)
            self.build_row(item)
        if added and (self.selected is None or self.selected not in self.items):
            self.select(added[0])
        if skipped:
            self.set_status(Message('{0} fotoğraf eklendi, {1} dosya görsel olmadığı için atlandı.', len(added), skipped))
        elif added:
            self.set_status(Message('{0} fotoğraf eklendi.', len(added)))
        elif found:
            self.set_status('Bu fotoğraflar zaten kuyrukta.')
        self.sync()
        return bool(added)

    def load(self, path):
        """One photo (kept for callers of the old single-photo page)."""
        self.add_paths([path])
        wanted = os.path.normpath(str(path))
        for item in self.items:
            if item.path == wanted:
                self.select(item)
                return True
        return False

    def build_row(self, item):
        row = ctk.CTkFrame(self.list, corner_radius=8, border_width=1, height=40, fg_color=palette(self.app)['panel'])
        row._workspace_surface = 'panel'
        row.pack(fill='x', pady=2); row.pack_propagate(False)
        import ui_theme as brand
        name = ctk.CTkLabel(row, text=RawText(shorten(Path(item.path).name, 52)), anchor='w')
        state = ctk.CTkLabel(row, text=STATES[item.state], anchor='e', text_color=brand.TEXT_SECONDARY)
        remove = RemoveMark(row, lambda: self.remove(item), self.scale())
        remove.pack(side='right', padx=(4, 10))
        state.pack(side='right', padx=(8, 4))
        name.pack(side='left', fill='x', expand=True, padx=(12, 0))
        for widget in (row, name, state):
            widget.bind('<Button-1>', lambda e: self.select(item), add='+')
            for part in ('_canvas', '_text_label'):
                inner = getattr(widget, part, None)
                if inner is not None:
                    inner.bind('<Button-1>', lambda e: self.select(item), add='+')
        item.row = (row, name, state, remove)
        if getattr(self, 'drop', None) is not None:
            try:
                self.drop.register(row)
            except tk.TclError:
                pass
        self.paint_key = None

    def remove(self, item):
        return self.in_one_step(lambda: self._remove(item))

    def _remove(self, item):
        if self.running or item not in self.items:
            return
        index = self.items.index(item)
        self.items.remove(item)
        if item.row:
            item.row[0].destroy()
        if self.selected is item:
            self.selected = None
            if self.items:
                self.select(self.items[min(index, len(self.items) - 1)])
            else:
                self.result = None; self.result_key = None; self.show()
        self.sync()

    def clear_queue(self):
        return self.in_one_step(self._clear_queue)

    def _clear_queue(self):
        if self.running:
            return
        for item in list(self.items):
            if item.row:
                item.row[0].destroy()
        self.items = []; self.selected = None; self.result = None; self.result_key = None
        self.progress.set(0); self.metric.configure(text='')
        self.set_status('')
        self.show(); self.sync()

    def select(self, item):
        if item not in self.items:
            return
        if self.selected is not item:
            self.selected = item; self.result = None; self.result_key = None
            self.paint_key = None
            self.paint_rows()
            self.changed(reset=False)

    def set_state(self, item, state, message=''):
        item.state = state; item.message = message
        if item.row and item.row[2].winfo_exists():
            item.row[2].configure(text=STATES[state])
            self.paint_key = None

    # ---- render -------------------------------------------------------
    def changed(self, reset=True):
        if reset and not self.running:
            for item in self.items:
                if item.state in ('done', 'failed'):
                    self.set_state(item, 'queued')
        self.sync()
        if self._pending is not None:
            try:
                self.panel.after_cancel(self._pending)
            except Exception:
                pass
        self._pending = self.panel.after(DEBOUNCE_MS, self.render)

    def render(self):
        self._pending = None
        item = self.selected
        if item is None:
            return
        try:
            options = self.options()
            self.gs.validate(**options)
        except LocalizedError as exc:
            self.set_status(exc, error=True); self.sync()
            return
        self.option_error = None
        self._generation += 1
        threading.Thread(target=self.preview_work, args=(self._generation, item, options), daemon=True).start()

    def preview_work(self, generation, item, options):
        # Worker threads never touch Tk; poll() collects the result.
        try:
            sprite, error = self.gs.make_sprite(open_image(item.path), **options), None
        except Exception as exc:
            sprite, error = None, exc
        self.events.put(('preview', generation, item, options, sprite, error))

    def poll(self):
        try:
            if not self.panel.winfo_exists():
                return
        except tk.TclError:
            return
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            getattr(self, 'on_' + event[0])(*event[1:])
        self.panel.after(80, self.poll)

    def on_preview(self, generation, item, options, sprite, error):
        if generation != self._generation or item is not self.selected:
            return
        if error is not None:
            self.result = None
            self.set_status(error if isinstance(error, LocalizedError) else Message('Bu dosya açılamadı: {0}', RawText(str(error))), error=True)
        else:
            self.result = sprite; self.result_key = tuple(sorted(options.items()))
            if getattr(self.status, '_scs_error', False):
                self.set_status('')
        self.show(); self.sync()

    def preview_scale(self, sprite, room):
        game = self.gs.GAME_SCALE * max(1, round(self.scale()))
        for factor in range(game, 0, -1):
            if sprite.width * factor <= room[0] and sprite.height * factor <= room[1]:
                return factor
        return 0

    def show(self):
        sprite = self.result
        scale = self.scale()
        if sprite is None:
            self.view.place_forget()
            if self.selected is None:
                self.zone.configure(height=280)
                self.hint.place(relx=.5, rely=.5, anchor='center', relwidth=.9, relheight=.8)
            return
        from PIL import Image, ImageTk
        p = palette(self.app)
        width = max(160, int(self.zone.winfo_width() or 400 * scale) - round(32 * scale))
        room = (width, round(420 * scale))
        factor = self.preview_scale(sprite, room)
        view = self.gs.game_preview(sprite, max(1, factor), colors=(p['selection'], p['neutralhover']))
        if factor == 0:
            ratio = min(room[0] / view.width, room[1] / view.height)
            view = view.resize((max(1, round(view.width * ratio)), max(1, round(view.height * ratio))), Image.Resampling.NEAREST)
        self.photo = ImageTk.PhotoImage(view, master=self.view)
        self.view.configure(image=self.photo, background=p['neutralhover'])
        self.hint.place_forget()
        self.view.place(relx=.5, rely=.5, anchor='center')
        height = max(160, round(view.height / scale) + 32)
        if int(self.zone.cget('height')) != height:
            self.zone.configure(height=height)

    # ---- save ---------------------------------------------------------
    def pending(self):
        return [item for item in self.items if item.state != 'done']

    def save_all(self):
        if self.running:
            return
        try:
            options = self.options(); self.gs.validate(**options)
        except LocalizedError as exc:
            self.set_status(exc, error=True); return
        jobs = self.pending()
        if not jobs:
            return
        folder = self.output_folder(jobs[0])
        self.running = True; self.cancel_event.clear()
        self.progress.set(0)
        self.set_status(Message('Kaydediliyor {0}/{1}', 0, len(jobs)))
        self.sync()
        threading.Thread(target=self.save_work, args=(jobs, options, folder), daemon=True).start()

    def save_work(self, jobs, options, folder):
        from download_extras_ui import unique
        saved = failed = 0
        for index, item in enumerate(jobs):
            if self.cancel_event.is_set():
                break
            self.events.put(('state', item, 'running', '', index, len(jobs)))
            try:
                sprite = self.gs.make_sprite(open_image(item.path), **options)
                w, h = sprite.size
                os.makedirs(folder, exist_ok=True)
                target = unique(folder, f'{Path(item.path).stem}_{w}x{h}.png')
                self.gs.save_png(sprite, str(target))
                item.output = str(target); saved += 1
                self.events.put(('state', item, 'done', str(target), index + 1, len(jobs)))
            except Exception as exc:  # one bad photo never stops the queue
                failed += 1
                text = str(tr(exc.args[0])) if isinstance(exc, LocalizedError) and exc.args else str(exc)
                self.events.put(('state', item, 'failed', text, index + 1, len(jobs)))
        self.events.put(('finished', saved, failed, self.cancel_event.is_set(), folder))

    def on_state(self, item, state, message, done, total):
        self.set_state(item, state, message)
        self.progress.set(done / total if total else 0)
        self.metric.configure(text=RawText(f'{done}/{total}'))
        if state == 'running':
            self.set_status(Message('Kaydediliyor {0}/{1}', done + 1, total))

    def on_finished(self, saved, failed, cancelled, folder):
        self.running = False
        if cancelled:
            self.set_status(Message('İptal edildi. {0} fotoğraf kaydedildi.', saved))
        elif failed:
            self.set_status(Message('{0} fotoğraf kaydedildi, {1} fotoğrafta hata var.', saved, failed), error=True)
        else:
            self.set_status(Message('Kaydedildi: {0} fotoğraf → {1}', saved, RawText(shorten(os.path.normpath(folder), 60))))
        self.sync()

    def cancel_run(self):
        if self.running:
            self.cancel_event.set()
            self.set_status('İptal ediliyor…')

    def save_png(self):
        """Old single-photo entry point: saves the queue."""
        self.save_all()

    # ---- state / paint -------------------------------------------------
    def set_status(self, text, error=False):
        import ui_theme as brand
        self.status._scs_error = error
        self.status.configure(text=text, text_color=brand.DANGER_RED if error else brand.TEXT_SECONDARY)

    def sync(self):
        """Buttons follow the queue; called on changes, never on a timer."""
        count = len(self.pending())
        try:
            self.gs.validate(**self.options())
            valid = True
        except (LocalizedError, TypeError):
            valid = False
        text = Message('Tümünü kaydet ({0})', count) if count else Message('Tümünü kaydet')
        if str(tr(text)) != str(tr(getattr(self, '_save_text', ''))):
            self._save_text = text
            self.save.configure(text=text)
        state = 'normal' if count and valid and not self.running else 'disabled'
        if str(self.save.cget('state')) != state:
            self.save.configure(state=state)
        state = 'normal' if self.running else 'disabled'
        if str(self.cancel.cget('state')) != state:
            self.cancel.configure(state=state)
        has = bool(self.items)
        if has and not self.clear.winfo_manager():
            self.clear.pack(side='left', padx=(8, 0))
        elif not has and self.clear.winfo_manager():
            self.clear.pack_forget()
        if not has:
            self.show()
        self.refresh_folder()
        self.paint_rows()

    def paint_rows(self):
        p = palette(self.app)
        key = (tuple(p.items()), id(self.selected), len(self.items))
        if key == self.paint_key:
            return
        self.paint_key = key
        import ui_theme as brand
        for item in self.items:
            if not item.row:
                continue
            row, name, state, remove = item.row
            selected = item is self.selected
            role = 'selection' if selected else 'panel'
            fill = p[role]
            if row._workspace_surface != role or str(row.cget('fg_color')) != fill:
                row._workspace_surface = role
                row.configure(fg_color=fill)
            border = p['controlborder'] if selected else fill
            if str(row.cget('border_color')) != border:
                row.configure(border_color=border)
            color = brand.DANGER_RED if item.state == 'failed' else brand.TEXT_SECONDARY
            if str(state.cget('text_color')) != str(color):
                state.configure(text_color=color)
            remove.paint(fill, p['muted'], p['neutralhover'] if not selected else p['divider'])

    def repaint(self):
        self.paint_key = None
        self.paint_indicator()
        self.paint_rows()
        if self.result is not None:
            self.show()

    def tick(self):
        """Light 400 ms check: only reconfigures what changed (theme fade)."""
        try:
            if not self.panel.winfo_exists():
                return
        except tk.TclError:
            return
        self.refresh_if_changed()
        self.panel.after(400, self.tick)

    def refresh_if_changed(self):
        if self.panel.winfo_ismapped():
            self.paint_indicator(); self.paint_rows()
            p = palette(self.app)
            if self.result is not None and getattr(self, '_preview_palette', None) != p['neutralhover']:
                self._preview_palette = p['neutralhover']
                self.show()
        elif self.indicator.cget('fg_color') != 'transparent':
            self.paint_indicator()

    def refresh_language(self):
        hint = '\n\n' + str(tr('Fotoğrafları buraya sürükleyin')) + '\n' + str(tr('veya aşağıdan Fotoğraf ekle'))
        self.hint.configure(text=RawText(hint))
        self._save_text = None
        for item in self.items:
            if item.row:
                item.row[2].configure(text=STATES[item.state])
        self.sync()


def install(app):
    if getattr(app, 'pixel_studio', None) is None:
        app.pixel_studio = PixelStudio(app)
    return app.pixel_studio
