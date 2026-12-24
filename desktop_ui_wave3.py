"""Interface polish, wave 3: start page, settings drawer, header, small fixes.

Installed by desktop_ui_polish.Polish; presentation only.
"""
import tkinter as tk
import localized_widgets as ctk
import localization
from localization import RawText

HEADER_TITLE_SIZE = 20


def brand_surface():
    import ui_theme
    return ui_theme.SURFACE
DRAWER_ACTION_HEIGHT = 40


def L(tr_text, en_text):
    from desktop_ui_copy import text
    return RawText(text(tr_text, en_text))


class Wave3:
    def __init__(self, polish):
        self.polish = polish
        self.app = polish.app
        self.ws = polish.ws
        self.panel = polish.panel
        self.texts = []
        self.compact_header()
        self.settings_drawer()
        self.upscale_still()
        self.channel_window()
        self.home_cards()
        self.back_link()

    def remember(self, widget, tr_text, en_text):
        self.texts.append((widget, tr_text, en_text))
        return widget

    # 15 -- slimmer product header (80 px -> ~62 px) --------------------------
    def compact_header(self):
        brand = getattr(self.app, 'workspace_brand', None)
        if brand is None:
            return
        try:
            brand.title.configure(font=ctk.CTkFont(size=HEADER_TITLE_SIZE, weight='bold'))
            brand.title.pack_configure(pady=(10, 0))
            brand.subtitle.pack_configure(pady=(0, 8))
        except tk.TclError:
            pass

    # 12 -- settings drawer below the header, Esc closes it -------------------
    def header_height(self):
        brand = getattr(self.app, 'workspace_brand', None)
        try:
            return brand.frame.winfo_height() if brand is not None else 0
        except tk.TclError:
            return 0

    def settings_drawer(self):
        app = self.app
        original = app.toggle_settings

        kept = {}

        def toggle():
            drawer = getattr(app, 'settings_drawer', None)
            if drawer is not None:
                # Closing: keep the built drawer (building it takes ~3 s) and
                # show it again next time if nothing it displays has changed.
                try:
                    drawer.grid_remove()
                    app.settings_drawer = None
                    app.btn_settings.configure(fg_color='transparent')
                    kept['drawer'], kept['inputs'] = drawer, self.drawer_inputs()
                    return None
                except tk.TclError:
                    kept.clear()
                    return original()
            old = kept.pop('drawer', None)
            if old is not None:
                try:
                    if old.winfo_exists() and kept.get('inputs') == self.drawer_inputs():
                        app.settings_drawer = old
                        old.grid()
                        app.btn_settings.configure(fg_color=brand_surface())
                        self.fill_view(old)
                        return None
                    old._scs_stale = True
                    app.after(600, lambda: self.dispose(old))
                except tk.TclError:
                    pass
            result = original()
            drawer = getattr(app, 'settings_drawer', None)
            if drawer is not None:
                # Beside the page, not over it: its own grid column at the
                # window's right edge, so the open tab narrows and moves left
                # (it was placed over the page and covered ~375 px of it).
                drawer.place_forget()
                app.grid_columnconfigure(2, weight=0)
                drawer.grid(row=0, column=2, rowspan=2, sticky='ns')
                self.style_drawer(drawer)
                close = self.drawer_close_button(drawer)
                if close is not None:
                    close.configure(command=clicked)
                if self.lazy_drawer:
                    self.fill_lazily(drawer)
            return result

        def drop_kept():
            """A theme or language change makes the kept drawer stale; painting
            its hidden controls made a theme change ~5 s slower."""
            old = kept.pop('drawer', None)
            kept.clear()
            if old is not None:
                # Destroying its ~600 parts took a third of the theme change:
                # the passes skip it from now on, it goes in small slices.
                old._scs_stale = True
                app.after(600, lambda: self.dispose(old))
        for name in ('apply_theme', 'change_language'):
            method = getattr(app, name, None)
            if callable(method):
                def wrapped(*args, _method=method, **kwargs):
                    drop_kept()
                    return _method(*args, **kwargs)
                setattr(app, name, wrapped)

        def ready():
            old = kept.get('drawer')
            return old is not None and kept.get('inputs') == self.drawer_inputs()
        self.drawer_ready, self.drawer_toggle = ready, toggle

        def clicked():
            # Built, placed, moved below the header and restyled: filmed as
            # six half-drawn drawers. Done under a still picture instead.
            # Only here: a drawer opened by code is complete when it returns.
            self.lazy_drawer = True
            try:
                # The pointer is on '×': its picture is kept, without the highlight.
                drawer = getattr(app, 'settings_drawer', None)
                close = self.drawer_close_button(drawer) if drawer is not None else None
                if close is not None:
                    close._on_leave()
                    app.update_idletasks()
                return self.polish.frozen(toggle, area='window', min_s=self.polish.QUICK_MIN_S, fade_ms=120, drawer=True)
            finally:
                self.lazy_drawer = False
        app.toggle_settings = toggle
        try:
            app.btn_settings.configure(command=clicked)
        except tk.TclError:
            pass

        def escape(event=None):
            if getattr(app, 'settings_drawer', None) is not None:
                clicked()
                return 'break'
        app.bind('<Escape>', escape, add='+')

    lazy_drawer = False
    open_mark = staticmethod(brand_surface)

    def fill_lazily(self, drawer):
        """What the open drawer shows now; the rows further down follow in slices."""
        from edit_shortcuts import ShortcutPreferences
        from widget_slices import LazyColumn

        def pages(widget):
            for child in widget.children.values():
                if isinstance(child, ctk.CTkScrollableFrame):
                    yield child
                else:
                    yield from pages(child)
        drawer._scs_pages = list(pages(drawer))
        for page in drawer._scs_pages:
            rows = [child.rows for child in page.children.values() if isinstance(child, ShortcutPreferences)]
            LazyColumn(self.app, page, rows)

    def fill_view(self, drawer):
        """Built in a smaller window, it may show rows now that are not there yet."""
        waiting = [page for page in getattr(drawer, '_scs_pages', ()) if hasattr(page, '_scs_fill')]
        if waiting:
            self.app.update_idletasks()
            for page in waiting:
                page._scs_fill()

    def dispose(self, root, parts=None):
        """Destroy an unmapped widget tree a few controls at a time."""
        import time
        try:
            if parts is None:
                parts, stack = [], [root]
                while stack:
                    widget = stack.pop()
                    inner = [c for c in widget.winfo_children() if hasattr(c, '_draw') or type(c) is tk.Frame]
                    if inner:
                        stack.extend(inner)
                    elif widget is not root:
                        parts.append(widget)
            end = time.perf_counter() + 0.01
            while parts and time.perf_counter() < end:
                parts.pop().destroy()
            if parts:
                self.app.after(12, lambda: self.dispose(root, parts))
            else:
                root.destroy()
        except tk.TclError:
            pass  # the app was closed meanwhile

    def drawer_inputs(self):
        """Everything the drawer shows that can change while it is closed."""
        import os
        import localization
        app = self.app
        files = []
        try:
            import StudioPro
            from platform_compat import modern_preference_file
            for path in (StudioPro.SETTINGS_FILE, modern_preference_file('mascot.json')):
                try:
                    stat = os.stat(path)
                    files.append((str(path), stat.st_size, stat.st_mtime_ns))
                except OSError:
                    files.append((str(path), None))
        except Exception:
            files.append(None)

        def value(name):
            item = getattr(app, name, None)
            try:
                return item.get() if hasattr(item, 'get') else item
            except Exception:
                return None
        return (tuple(files), localization.language,
                getattr(getattr(app, 'theme_transition', None), 'value', None),
                value('hedef_klasor'), value('c_hedef_klasor'), value('cookie_dosyasi'), value('cookie_enabled'),
                value('image_metadata'), value('image_lossless'),
                app.nav_frame._get_widget_scaling() if hasattr(app, 'nav_frame') else None)

    @staticmethod
    def drawer_close_button(drawer):
        """The drawer's own '×' (first row)."""
        for row in drawer.winfo_children():
            for widget in row.winfo_children():
                if isinstance(widget, ctk.CTkButton) and str(getattr(widget, '_source_text', {}).get('text', '')) in ('×', '×'):
                    return widget
        return None

    def style_drawer(self, drawer):
        """Settings: 'Kaydet' is the one filled pill; other actions read as
        left-aligned text actions with a chevron instead of centred plain text."""
        def walk(widget):
            for child in widget.winfo_children():
                yield child
                yield from walk(child)
        for widget in walk(drawer):
            if not isinstance(widget, ctk.CTkButton):
                continue
            source = str(getattr(widget, '_source_text', {}).get('text', ''))
            try:
                if source == 'Kaydet':
                    widget._scs_role = 'filled'
                    self.polish.styled.add(widget)
                    widget.configure(height=40, corner_radius=20, border_width=0)
                elif source in ('×', '×'):
                    continue
                elif widget.winfo_manager() == 'pack' and widget.pack_info().get('fill') in ('x', 'both'):
                    # One height for every full-width action (sections were
                    # added over time with 28, 34 and default 36 px).
                    if int(widget.cget('height')) != DRAWER_ACTION_HEIGHT:
                        widget.configure(height=DRAWER_ACTION_HEIGHT)
                    from desktop_ui_polish import STYLE
                    if STYLE == 'text' and source[:1] not in ('▸', '▾'):
                        # Boxless actions need a chevron to read as clickable;
                        # the outlined box (default) already does.
                        widget.configure(anchor='w')
                        self.polish.decorate(widget, '›')
                else:
                    # A button beside a field (Uygula, Temizle…) takes the
                    # field's height so the row reads as one line.
                    field = next((w for w in widget.master.winfo_children()
                                  if isinstance(w, (ctk.CTkEntry, ctk.CTkComboBox, ctk.CTkOptionMenu))), None)
                    if field is not None:
                        height = int(field.cget('height'))
                        if int(widget.cget('height')) != height:
                            widget.configure(height=height)
            except tk.TclError:
                pass
        try:
            self.polish.style_buttons()
            self.polish.round_fields()
            self.ws.colors.apply()
        except tk.TclError:
            pass

    # 14 -- start page: two clear destinations with the rail's emblems --------
    def home_cards(self):
        ws = self.ws
        children = ws.home.winfo_children()
        if not children:
            return
        old = children[0]
        old.pack_forget()  # kept alive: other layers reference its widgets
        page = ctk.CTkFrame(ws.home, fg_color='transparent')
        page.pack(fill='both', expand=True, padx=32, pady=24)
        self.page = page
        title = ctk.CTkLabel(page, text='Çalışma masası', anchor='w',
                             font=ctk.CTkFont(size=26, weight='bold'))
        title.pack(fill='x', pady=(0, 6))
        hint = ctk.CTkLabel(page, text=L('Ne yapmak istiyorsunuz?', 'What would you like to do?'),
                            anchor='w', font=ctk.CTkFont(size=14))
        hint.pack(fill='x', pady=(0, 24))
        self.remember(hint, 'Ne yapmak istiyorsunuz?', 'What would you like to do?')
        row = ctk.CTkFrame(page, fg_color='transparent')
        row.pack(fill='x')
        row.grid_columnconfigure((0, 1), weight=1, uniform='cards')
        self.cards = []
        items = (
            ('⤓', 'Bağlantıdan indir',
             ('YouTube, TikTok, Instagram… bağlantısını yapıştırın', 'Paste a YouTube, TikTok, Instagram… link'),
             lambda: self.polish.curtained('indir')),
            ('⇄', 'Dosya dönüştür',
             ('Video, ses ve fotoğraf · MP4 · MP3 · PNG …', 'Video, audio and photo · MP4 · MP3 · PNG …'),
             lambda: self.polish.curtained('convert')),
        )
        for column, (glyph, heading, (tr_detail, en_detail), action) in enumerate(items):
            card = ctk.CTkFrame(row, corner_radius=20, border_width=1)
            card._workspace_surface = 'panel'
            card.grid(row=0, column=column, sticky='nsew', padx=(0, 16) if column == 0 else (16, 0))
            icon = ctk.CTkLabel(card, text=RawText(glyph), anchor='w', font=ctk.CTkFont(size=34))
            icon.pack(fill='x', padx=28, pady=(26, 6))
            name = ctk.CTkLabel(card, text=heading, anchor='w', font=ctk.CTkFont(size=19, weight='bold'))
            name.pack(fill='x', padx=28)
            detail = ctk.CTkLabel(card, text=L(tr_detail, en_detail), anchor='w', justify='left',
                                  wraplength=360, font=ctk.CTkFont(size=13))
            detail.pack(fill='x', padx=28, pady=(6, 28))
            self.remember(detail, tr_detail, en_detail)
            self.clickable(card, action)
            self.cards.append(card)
        drop = ctk.CTkLabel(page, text=L('İpucu: Dosyayı pencereye sürükleyip bırakarak da dönüştürebilirsiniz.',
                                         'Tip: you can also drop a file onto the window to convert it.'),
                            anchor='w', font=ctk.CTkFont(size=13))
        drop.pack(fill='x', pady=(24, 0))
        self.remember(drop, 'İpucu: Dosyayı pencereye sürükleyip bırakarak da dönüştürebilirsiniz.',
                      'Tip: you can also drop a file onto the window to convert it.')

    def clickable(self, card, action):
        """Whole card is the target: mouse, Enter/Space, visible focus ring."""
        def widgets(widget):
            yield widget
            for child in widget.winfo_children():
                yield from widgets(child)
        for widget in widgets(card):
            try:
                widget.configure(cursor='hand2')
            except tk.TclError:
                pass
            from click_release import bind_click
            bind_click(widget, action, card)
        canvas = getattr(card, '_canvas', None)
        if canvas is not None:
            canvas.configure(takefocus=1)
            canvas.bind('<Return>', lambda event: action())
            canvas.bind('<space>', lambda event: action())
        card._scs_card = True

    def sync_cards(self):
        from desktop_ui_polish import palette
        p = palette(self.app)
        for card in getattr(self, 'cards', []):
            try:
                hovered = card.winfo_containing(card.winfo_pointerx(), card.winfo_pointery())
                inside = False
                while hovered is not None:
                    if hovered is card:
                        inside = True
                        break
                    hovered = getattr(hovered, 'master', None)
                border = p['text'] if inside or card.focus_get() is getattr(card, '_canvas', None) else p['divider']
                if card.cget('border_color') != border:
                    card.configure(border_color=border)
            except (tk.TclError, KeyError):
                pass

    # 16 -- "Başlangıç" as a back link at the top-left of Convert -------------
    def back_link(self):
        link = getattr(self.ws, 'home_link', None)
        if link is None:
            return
        try:
            link.pack_configure(anchor='w')
            link.configure(anchor='w', width=10, command=lambda: self.polish.curtained('home'))
            self.polish.decorate(link, '←')
        except tk.TclError:
            pass

    # Channel window (channel_panel.py): same colour and button language as
    # the workspace. Layout (cover, cards, bottom bar) is left as designed.
    def channel_window(self):
        try:
            import channel_panel
        except ImportError:
            return
        original = channel_panel.open_channel

        def open_channel(app):
            result = original(app)
            window = getattr(app, 'channel_window', None)
            if window is not None:
                self.style_channel(window)
            return result
        channel_panel.open_channel = open_channel

    def style_channel(self, window):
        from desktop_ui_polish import palette, STYLE
        import ui_theme as brand
        p = palette(self.app)
        primaries = {getattr(window, 'start', None), getattr(window, 'inspect', None)}
        blues = {str(c).lower() for c in (brand.BRAND_BLUE, getattr(brand, 'PRIMARY_ACTION', ''),
                                          brand.DARK.get('BRAND_BLUE', ''), brand.LIGHT.get('BRAND_BLUE', ''))}
        seen = getattr(window, '_scs_styled', None)
        if seen is None:
            seen = window._scs_styled = {}
        theme = getattr(getattr(self.app, 'theme_transition', None), 'value', 'dark')

        def walk(widget):
            for child in widget.winfo_children():
                yield child
                yield from walk(child)
        try:
            if seen.get(window) != theme:
                window.configure(fg_color=p['canvas'])
                seen[window] = theme
        except tk.TclError:
            pass
        for widget in walk(window):
            if seen.get(widget) == theme:
                continue
            seen[widget] = theme
            try:
                if isinstance(widget, ctk.CTkButton):
                    if widget in primaries:
                        height = int(widget.cget('height') or 40)
                        widget.configure(fg_color=p['action'], hover_color=p['hover'], text_color=p['onprimary'],
                                         text_color_disabled=p['disabled_text'], corner_radius=max(8, height // 2),
                                         border_width=0)
                    elif str(widget.cget('fg_color')) == 'transparent':
                        # Text links ("Tümünü seç") in the body colour, not blue.
                        if str(widget.cget('text_color')).lower() in blues:
                            widget.configure(text_color=p['text'])
                        widget.configure(hover=True, hover_color=p['neutralhover'])
                    else:
                        height = int(widget.cget('height') or 34)
                        widget.configure(fg_color='transparent', hover_color=p['neutralhover'], text_color=p['text'],
                                         border_width=1 if STYLE == 'box' else 0, border_color=p['divider'],
                                         corner_radius=max(8, height // 2))
                elif isinstance(widget, ctk.CTkCheckBox):
                    widget.configure(fg_color=p['action'], hover_color=p['hover'], checkmark_color=p['onprimary'],
                                     border_color=p['controlborder'], text_color=p['text'])
                elif isinstance(widget, ctk.CTkEntry):
                    widget.configure(fg_color=p['panel'], border_color=p['controlborder'], text_color=p['text'])
                elif isinstance(widget, ctk.CTkProgressBar):
                    widget.configure(progress_color=p['action'], fg_color=p['divider'])
            except (tk.TclError, ValueError):
                pass

    def sync_channel(self):
        window = getattr(self.app, 'channel_window', None)
        try:
            if window is not None and window.winfo_exists():
                self.style_channel(window)  # new cards / theme changes
        except tk.TclError:
            pass

    def upscale_still(self):
        """Fill the (aspect-matched) preview: small sources such as 320x240
        were shown at native size inside a large black frame."""
        panel = self.panel
        if not hasattr(panel, 'resize_still'):
            return

        def resize_still():
            image = getattr(panel, 'display_image', None)
            still = getattr(panel, 'still', None)
            if image is None or still is None or not still.winfo_exists():
                return
            try:
                from PIL import Image, ImageTk
                box_w = max(1, panel.surface.winfo_width()); box_h = max(1, panel.surface.winfo_height())
                scale = min(box_w / image.width, box_h / image.height)
                size = (max(1, int(image.width * scale)), max(1, int(image.height * scale)))
                panel.still_image = ImageTk.PhotoImage(image.resize(size, Image.Resampling.LANCZOS))
                still.configure(image=panel.still_image, text='')
            except (tk.TclError, ValueError, ZeroDivisionError):
                pass
        panel.resize_still = resize_still

    # 19 -- the source's cover instead of a black box while frames load ------
    def sync_cover_still(self):
        panel = self.panel
        if not getattr(panel, 'cut_mode', False) or getattr(panel, 'player', None) is not None:
            return
        if getattr(panel, 'display_image', None) is not None:
            return
        source = getattr(getattr(panel, 'outputs_ui', None), 'source', None)
        if not source or getattr(self, '_cover_for', None) == source:
            return
        try:
            from PIL import Image, ImageOps
            with Image.open(source) as original:
                panel.display_image = ImageOps.exif_transpose(original).convert('RGB')
            self._cover_for = source
            still = getattr(panel, 'still', None)
            if still is not None and not still.winfo_manager():
                still.place(relx=0, rely=0, relwidth=1, relheight=1)
            panel.resize_still()
        except (OSError, ValueError, tk.TclError, AttributeError):
            pass

    def sync_texts(self):
        for widget, tr_text, en_text in self.texts:
            try:
                wanted = str(L(tr_text, en_text))
                if str(widget.cget('text')) != wanted:
                    widget.configure(text=RawText(wanted))
            except tk.TclError:
                pass

    def tick(self):
        self.sync_cards()
        self.sync_texts()
        self.sync_cover_still()
        self.sync_channel()
