"""Modern "Piksel Art" tab: photo -> game-ready pixel art PNG at an exact size.

A separate tab under Download and Convert in the icon rail. The engine is
game_sprite; nothing here runs at start-up beyond building a few widgets, and
Classic never imports this module.
"""
import os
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

    def __init__(self, master, app, command):
        import customtkinter
        self.app = app; self.command = command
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
        x0 = w - round(24 * self.scale) - (len(ICON[0]) * cell) // 2
        y0 = (h - len(ICON) * cell) // 2
        for row, line in enumerate(ICON):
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


class PixelStudio:
    def __init__(self, app):
        self.app = app
        self.path = None; self.source = None; self.result = None; self.result_key = None
        self._pending = None; self._generation = 0; self._done = None
        self.build_rail()
        self.build_panel()
        self.wire_navigation()
        self.restyle()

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

    def wire_navigation(self):
        app = self.app
        original = app.sekme_degistir

        def switch(tab):
            if tab != TAB:
                self.panel.pack_forget()
                result = original(tab)
                self.button.set_active(False)
                return result
            original(TAB)
            # Same as the other tabs: the archive pane closes, the footer of
            # Convert does not belong here.
            if str(app.sag_frame) in tuple(map(str, app.paned.panes())):
                app.paned.forget(app.sag_frame)
            app.library_visible = False
            self.panel.pack(fill='both', expand=True)
            self.panel.lift()
            self.button.set_active(True)
            self.restyle()
        app.sekme_degistir = switch
        refresh = app.refresh_navigation

        def refresh_navigation():
            refresh()
            on = getattr(app, 'service_selected', None) == TAB
            import ui_theme as brand
            self.indicator.configure(fg_color=brand.NAV_ACTIVE if on else 'transparent')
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
            for delay in (0, 400, 900):
                app.after(delay, self.restyle)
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

    # ---- panel --------------------------------------------------------
    def build_panel(self):
        app = self.app
        import game_sprite as gs
        self.gs = gs
        panel = self.panel = ctk.CTkScrollableFrame(app.orta_kapsayici, fg_color='transparent', corner_radius=0)
        head = ctk.CTkFrame(panel, fg_color='transparent'); head.pack(fill='x', padx=24, pady=(12, 12))
        self.heading = ctk.CTkLabel(head, text='Piksel Art', font=ctk.CTkFont(size=26, weight='bold'), anchor='w')
        self.heading.pack(fill='x')
        self.subheading = ctk.CTkLabel(head, text='Fotoğrafı oyunda kullanılacak küçük pixel art görsele çevirir.',
                                       anchor='w', justify='left', wraplength=640)
        self.subheading._scs_muted = True
        self.subheading.pack(fill='x', pady=(4, 0))
        body = self.body = ctk.CTkFrame(panel, fg_color='transparent'); body.pack(fill='both', expand=True, padx=24, pady=(0, 24))
        body.grid_columnconfigure(0, weight=5, uniform='pixel'); body.grid_columnconfigure(1, weight=4, uniform='pixel')
        # Left: the preview, as large as the game shows it.
        left = self.left = ctk.CTkFrame(body, fg_color='transparent')
        self.preview_title = ctk.CTkLabel(left, text='Önizleme', font=ctk.CTkFont(size=18, weight='bold'), anchor='w')
        self.preview_title.pack(fill='x', pady=(0, 8))
        self.view = tk.Label(left, bd=0, highlightthickness=0, anchor='center')
        self.view.pack(fill='x', ipady=6)
        self.view_note = ctk.CTkLabel(left, text='Önizleme için bir fotoğraf seçin.', anchor='w', justify='left', wraplength=520)
        self.view_note._scs_muted = True
        self.view_note.pack(fill='x', pady=(8, 0))
        self.photo = None
        # Right: settings box.
        box = self.box = ctk.CTkFrame(body, corner_radius=12)
        box._scs_panel = True
        inner = ctk.CTkFrame(box, fg_color='transparent'); inner.pack(fill='x', padx=16, pady=16)
        self.choose = ctk.CTkButton(inner, text='Fotoğraf seç', height=40, command=self.pick)
        self.choose.pack(fill='x', padx=8, pady=(0, 6))
        self.file_label = ctk.CTkLabel(inner, text='Henüz fotoğraf seçilmedi.', anchor='w', justify='left', wraplength=300)
        self.file_label._scs_muted = True
        self.file_label.pack(fill='x', padx=8, pady=(0, 10))
        self.remove_bg = ctk.CTkCheckBox(inner, text='Arka planı sil (şeffaf)', command=self.changed)
        self.remove_bg.pack(anchor='w', padx=8, pady=(0, 2))
        self.bg_note = ctk.CTkLabel(inner, text='Düz veya sade arka planlarda en iyi sonucu verir.', anchor='w',
                                    justify='left', wraplength=300, font=ctk.CTkFont(size=12))
        self.bg_note._scs_muted = True
        self.bg_note.pack(fill='x', padx=8, pady=(0, 10))
        ctk.CTkLabel(inner, text='Hedef ölçü', anchor='w').pack(fill='x', padx=8)
        self.size = ctk.CTkOptionMenu(inner, values=preset_values(), command=lambda _v: self.size_changed())
        self.size.set(TAGS['karakter']); self.size.pack(fill='x', padx=8, pady=(2, 4))
        self.custom = ctk.CTkFrame(inner, fg_color='transparent')
        self.custom_w = ctk.CTkEntry(self.custom, width=80, placeholder_text='64')
        self.custom_h = ctk.CTkEntry(self.custom, width=80, placeholder_text='64')
        self.custom_w.pack(side='left'); ctk.CTkLabel(self.custom, text=RawText('×'), width=24).pack(side='left')
        self.custom_h.pack(side='left'); ctk.CTkLabel(self.custom, text='piksel', anchor='w').pack(side='left', padx=(8, 0))
        for entry in (self.custom_w, self.custom_h):
            entry.bind('<KeyRelease>', lambda e: self.changed(), add='+')
        self.custom_anchor = ctk.CTkFrame(inner, fg_color='transparent', height=1); self.custom_anchor.pack(fill='x')
        level = ctk.CTkFrame(inner, fg_color='transparent'); level.pack(fill='x', padx=8, pady=(10, 0))
        ctk.CTkLabel(level, text='Pixel art düzeyi', anchor='w').pack(side='left')
        self.level_value = ctk.CTkLabel(level, text=RawText('0 / 10')); self.level_value.pack(side='right')
        low, high = gs.LEVEL_RANGE
        self.level = ctk.CTkSlider(inner, from_=low, to=high, number_of_steps=high - low, command=self.level_moved)
        self.level.set(gs.DEFAULTS['level']); self.level.pack(fill='x', padx=8)
        ends = ctk.CTkFrame(inner, fg_color='transparent'); ends.pack(fill='x', padx=8, pady=(0, 8))
        for side, text in (('left', 'Ayrıntılı'), ('right', 'İri pikseller')):
            label = ctk.CTkLabel(ends, text=text, font=ctk.CTkFont(size=11)); label._scs_muted = True; label.pack(side=side)
        ctk.CTkLabel(inner, text='Renk sayısı', anchor='w').pack(fill='x', padx=8)
        self.colors = ctk.CTkOptionMenu(inner, values=[str(n) for n in gs.COLOR_CHOICES], command=lambda _v: self.changed())
        self.colors.set(str(gs.DEFAULTS['colors'])); self.colors.pack(fill='x', padx=8, pady=(2, 8))
        self.dither = ctk.CTkCheckBox(inner, text='Titreme (dither)', command=self.changed); self.dither.pack(anchor='w', padx=8, pady=3)
        self.outline = ctk.CTkCheckBox(inner, text='1 piksel dış çizgi', command=self.changed); self.outline.pack(anchor='w', padx=8, pady=3)
        self.separator = ctk.CTkFrame(inner, height=1, corner_radius=0); self.separator._scs_divider = True
        self.separator.pack(fill='x', padx=8, pady=(12, 12))
        self.output_note = ctk.CTkLabel(inner, text='', anchor='w', justify='left', wraplength=300)
        self.output_note._scs_muted = True
        self.output_note.pack(fill='x', padx=8, pady=(0, 8))
        self.save = ctk.CTkButton(inner, text='PNG olarak kaydet', height=44, command=self.save_png, state='disabled')
        self.save._scs_primary = True
        self.save.pack(fill='x', padx=8)
        self.status = ctk.CTkLabel(inner, text='', anchor='w', justify='left', wraplength=300)
        self.status.pack(fill='x', padx=8, pady=(8, 0))
        self.layout_columns(True)
        body.bind('<Configure>', self.resized, add='+')
        self.update_output_note()

    def layout_columns(self, wide):
        if getattr(self, 'wide', None) == wide:
            return
        self.wide = wide
        if wide:
            self.left.grid(row=0, column=0, sticky='new', padx=(0, 20)); self.box.grid(row=0, column=1, sticky='new')
        else:
            self.box.grid(row=0, column=0, columnspan=2, sticky='new')
            self.left.grid(row=1, column=0, columnspan=2, sticky='new', pady=(20, 0))

    def resized(self, event):
        import customtkinter
        scale = customtkinter.ScalingTracker.get_widget_scaling(self.panel)
        width = event.width / scale
        self.layout_columns(width >= 700)
        column = int(width * 5 / 9) - 20 if self.wide else int(width)
        if column != getattr(self, 'column_width', None):
            self.column_width = column
            self.view_note.configure(wraplength=max(200, column))
            self.subheading.configure(wraplength=max(240, int(width)))
            self.show()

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
                    dither=bool(self.dither.get()), outline=bool(self.outline.get()),
                    remove_background=bool(self.remove_bg.get()))

    def size_changed(self):
        if self.size.get() == CUSTOM:
            if not self.custom_w.get():
                w, h = self.result.size if self.result is not None else (64, 64)
                self.custom_w.insert(0, str(w)); self.custom_h.insert(0, str(h))
            self.custom.pack(fill='x', padx=8, pady=(2, 4), before=self.custom_anchor)
        else:
            self.custom.pack_forget()
        self.changed()

    def level_moved(self, value):
        text = f'{int(round(value))} / 10'
        if self.level_value.cget('text') != text:
            self.level_value.configure(text=RawText(text))
        self.changed()

    def update_output_note(self):
        try:
            w, h = self.target()
            text = Message('Çıktı: {0}×{1} piksel PNG', w, h)
        except (LocalizedError, TypeError):
            text = ''
        self.output_note.configure(text=text)

    # ---- source -------------------------------------------------------
    def pick(self):
        start = getattr(self.app, 'c_hedef_klasor', None) or os.path.expanduser('~')
        path = filedialog.askopenfilename(parent=self.app, initialdir=start, title=tr('Fotoğraf seç'),
                                          filetypes=[(tr('Görseller'), ' '.join(IMAGE_TYPES))])
        if path:
            self.load(path)

    def load(self, path):
        """Keep the first frame with its EXIF; game_sprite orients it."""
        from PIL import Image
        try:
            with Image.open(path) as im:
                im.seek(0)
                im.load()
                source = im.copy()
        except (OSError, ValueError, EOFError) as exc:
            self.set_status(Message('Bu dosya açılamadı: {0}', RawText(str(exc))), error=True)
            return False
        self.path = os.path.normpath(path); self.source = source; self.result = None; self.result_key = None
        self.file_label.configure(text=RawText(Path(path).name))
        self.set_status('')
        self.changed()
        return True

    # ---- render -------------------------------------------------------
    def changed(self):
        self.update_output_note()
        if self._pending is not None:
            try:
                self.panel.after_cancel(self._pending)
            except Exception:
                pass
        self._pending = self.panel.after(DEBOUNCE_MS, self.render)

    def render(self):
        self._pending = None
        if self.source is None:
            return
        try:
            options = self.options()
            self.gs.validate(**options)
        except LocalizedError as exc:
            self.set_status(exc, error=True); self.set_save(False)
            return
        self._generation += 1
        generation = self._generation
        self.set_status('İşleniyor…')
        threading.Thread(target=self.work, args=(generation, self.source, options), daemon=True).start()
        self.poll()

    def work(self, generation, source, options):
        # Worker threads never touch Tk; the main thread collects the result.
        try:
            sprite = self.gs.make_sprite(source.copy(), **options)
            error = None
        except Exception as exc:  # shown to the user, never lost in the thread
            sprite, error = None, exc
        self._done = (generation, options, sprite, error)

    def poll(self):
        done, self._done = getattr(self, '_done', None), None
        if done is not None:
            self.finished(*done)
        if done is None or done[0] != self._generation:
            try:
                self.panel.after(40, self.poll)
            except tk.TclError:
                pass

    def finished(self, generation, options, sprite, error):
        if generation != self._generation or not self.panel.winfo_exists():
            return
        if error is not None:
            self.result = None; self.set_save(False)
            self.set_status(error if isinstance(error, LocalizedError) else Message('İşlem başarısız: {0}', RawText(str(error))), error=True)
            return
        self.result = sprite; self.result_key = tuple(sorted(options.items()))
        self.set_save(True)
        self.set_status('')
        self.show()

    def preview_scale(self, sprite):
        """3x like the game when it fits; otherwise the largest whole factor that fits."""
        import customtkinter
        scale = customtkinter.ScalingTracker.get_widget_scaling(self.panel)
        room = max(120, int((getattr(self, 'column_width', 520)) * scale))
        game = self.gs.GAME_SCALE
        for factor in range(game, 0, -1):
            if sprite.width * factor <= room:
                return factor
        return 0

    def show(self):
        sprite = self.result
        if sprite is None:
            return
        from PIL import Image, ImageTk
        p = palette(self.app)
        factor = self.preview_scale(sprite)
        view = self.gs.game_preview(sprite, max(1, factor), colors=(p['neutralhover'], p['canvas']))
        if factor == 0:
            import customtkinter
            room = max(120, int(getattr(self, 'column_width', 520) * customtkinter.ScalingTracker.get_widget_scaling(self.panel)))
            ratio = room / view.width
            view = view.resize((room, max(1, round(view.height * ratio))), Image.Resampling.NEAREST)
        self.photo = ImageTk.PhotoImage(view, master=self.view)
        self.view.configure(image=self.photo)
        game = self.gs.GAME_SCALE
        if factor == game:
            note = Message('Oyundaki gibi: {0}× büyütme, keskin pikseller (oyun ekranı 640×360, ekranda {0} kat büyütülür).', game)
        elif factor >= 1:
            note = Message('Sığması için {0}× gösteriliyor; oyunda {1}× büyütülür.', factor, game)
        else:
            note = Message('Sığması için küçültülmüş gösteriliyor; oyunda {0}× büyütülür.', game)
        self.view_note.configure(text=note)

    # ---- save ---------------------------------------------------------
    def save_png(self):
        if self.result is None or self.path is None:
            return
        try:
            options = self.options()
        except LocalizedError as exc:
            self.set_status(exc, error=True); return
        sprite = self.result
        if self.result_key != tuple(sorted(options.items())):
            sprite = self.gs.make_sprite(self.source.copy(), **options)
        w, h = sprite.size
        folder = getattr(self.app, 'c_hedef_klasor', None) or str(Path(self.path).parent)
        name = f'{Path(self.path).stem}_{w}x{h}.png'
        target = filedialog.asksaveasfilename(parent=self.app, initialdir=folder, initialfile=name,
                                              defaultextension='.png', filetypes=[('PNG', '*.png')],
                                              title=tr('PNG olarak kaydet'))
        if not target:
            return
        if Path(target).suffix.lower() != '.png':
            target += '.png'
        try:
            self.gs.save_png(sprite, target)
        except OSError as exc:
            self.set_status(Message('Kaydedilemedi: {0}', RawText(str(exc))), error=True); return
        self.set_status(Message('Kaydedildi: {0}', RawText(os.path.normpath(target))))

    def set_save(self, on):
        state = 'normal' if on else 'disabled'
        if str(self.save.cget('state')) != state:
            self.save.configure(state=state)
            self.restyle_save()

    def restyle_save(self):
        p = palette(self.app)
        on = str(self.save.cget('state')) != 'disabled'
        bg = p['panel']
        fill = p['action'] if on else p['disabled']
        self.save.configure(fg_color=fill, hover_color=p['hover'],
                            text_color=p['onprimary'], text_color_disabled=p['disabled_text'],
                            border_width=0, bg_color=bg)
        pin_inner(self.save, fill, p['onprimary'] if on else p['disabled_text'])
        self.save._theme_fixed_colors = dict(fg_color=fill, bg_color=bg, text_color=p['onprimary'],
                                             hover_color=p['hover'], text_color_disabled=p['disabled_text'])

    def set_status(self, text, error=False):
        self.status.configure(text=text)
        self.status._scs_error = error
        self.restyle_status()

    # ---- theme / language ----------------------------------------------
    def restyle_status(self):
        p = palette(self.app)
        import ui_theme as brand
        color = p['muted']
        dark = getattr(getattr(self.app, 'theme_transition', None), 'value', 'dark') != 'light'
        if getattr(self.status, '_scs_error', False):
            color = (brand.DARK if dark else brand.LIGHT)['DANGER_RED']
        self.status.configure(text_color=color)

    def restyle(self):
        try:
            p = palette(self.app)
            panel = self.panel
            panel.configure(fg_color=p['canvas'])
            tk.Frame.configure(panel, background=p['canvas'])
            panel._parent_canvas.configure(background=p['canvas'])
            panel._parent_frame.configure(fg_color=p['canvas'], bg_color=p['canvas'])
            panel._scrollbar.configure(fg_color=p['canvas'], bg_color=p['canvas'], button_color=p['divider'], button_hover_color=p['controlborder'])

            def visit(widget, bg):
                for child in widget.winfo_children():
                    child_bg = bg
                    if isinstance(child, ctk.CTkButton):
                        if getattr(child, '_scs_primary', False):
                            self.restyle_save()
                        else:
                            child.configure(fg_color=p['neutralhover'], hover_color=p['selection'], text_color=p['text'],
                                            text_color_disabled=p['muted'], border_width=1, border_color=p['controlborder'], bg_color=bg)
                            pin_inner(child, p['neutralhover'], p['text'])
                            child._theme_fixed_colors = dict(fg_color=p['neutralhover'], hover_color=p['selection'], text_color=p['text'],
                                                             text_color_disabled=p['muted'], border_color=p['controlborder'], bg_color=bg)
                    elif isinstance(child, ctk.CTkOptionMenu):
                        values = dict(fg_color=p['neutralhover'], button_color=p['neutralhover'], button_hover_color=p['selection'],
                                      text_color=p['text'], dropdown_fg_color=p['panel'], dropdown_hover_color=p['selection'],
                                      dropdown_text_color=p['text'], bg_color=bg)
                        child.configure(**values)
                        pin_inner(child, p['neutralhover'], p['text'])
                        child._theme_fixed_colors = values
                    elif isinstance(child, ctk.CTkCheckBox):
                        child.configure(bg_color=bg, text_color=p['text'], fg_color=p['action'], hover_color=p['hover'],
                                        checkmark_color=p['onprimary'], border_color=p['controlborder'])
                    elif isinstance(child, ctk.CTkSlider):
                        child.configure(bg_color=bg, fg_color=p['divider'], progress_color=p['muted'],
                                        button_color=p['text'], button_hover_color=p['muted'])
                    elif isinstance(child, ctk.CTkEntry):
                        child.configure(bg_color=bg, fg_color=p['panel'], text_color=p['text'],
                                        placeholder_text_color=p['muted'], border_color=p['controlborder'])
                    elif isinstance(child, ctk.CTkLabel):
                        if child is not self.status:
                            child.configure(text_color=p['muted' if getattr(child, '_scs_muted', False) else 'text'], bg_color=bg)
                        else:
                            child.configure(bg_color=bg)
                    elif isinstance(child, ctk.CTkFrame):
                        if getattr(child, '_scs_divider', False):
                            child.configure(fg_color=p['divider'], bg_color=bg)
                        elif getattr(child, '_scs_panel', False):
                            child.configure(fg_color=p['panel'], bg_color=bg); child_bg = p['panel']
                        else:
                            child.configure(fg_color='transparent', bg_color=bg)
                    elif child is self.view:
                        child.configure(background=bg)
                    # The theme fade repaints CTk's inner labels itself; a full
                    # redraw puts the text back on the control's own colour.
                    if hasattr(child, '_draw') and not isinstance(child, ctk.CTkFrame):
                        try:
                            child._draw(no_color_updates=False)
                        except TypeError:
                            child._draw()
                    # Only containers: CTk controls own their inner Tk labels.
                    if isinstance(child, ctk.CTkFrame):
                        visit(child, child_bg)
            visit(panel, p['canvas'])
            self.restyle_status()
            if self.result is not None:
                self.show()
        except Exception:  # never break the theme switch; keep the reason for tests
            import traceback
            self.restyle_error = traceback.format_exc()

    def refresh_language(self):
        self.update_output_note()
        if self.result is not None:
            self.show()


def install(app):
    if getattr(app, 'pixel_studio', None) is None:
        app.pixel_studio = PixelStudio(app)
    return app.pixel_studio
