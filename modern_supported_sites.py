"""Modern "Desteklenen siteler" tab: the sites the app downloads from.

Popular sites first, as a grid of logo tiles (left to right, top to bottom),
then every other supported site by name. Logos are Simple Icons glyphs
(CC0) in each brand's colour; a colour that would vanish on the tile is drawn
in the text colour instead. Sites without a glyph get an initials tile.

Both lists are drawn on canvases (about 950 entries: one Tk widget each would
make the window slow). The page is otherwise painted by the shared passes
(app.workspace_extra_roots), like the Pixel Art tab. Classic never imports this.
"""
import tkinter as tk
import tkinter.font as tkfont
import localized_widgets as ctk
from localization import RawText, tr

TAB = 'sites'
# Four squares: a generic "catalog" mark drawn as rectangles (no font glyph).
ICON = ('XX.XX', 'XX.XX', '.....', 'XX.XX', 'XX.XX')
TILE_W, TILE_H, GAP, LOGO = 116, 104, 12, 40
NAME_W, LINE_H = 200, 28


def palette(app):
    from modern_pixel_studio import palette as shared
    return shared(app)


def language():
    import localization
    return localization.language


def luminance(hex_color):
    value = hex_color.lstrip('#')
    channels = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def logo_color(brand_hex, background, text):
    """Brand colour, or the text colour when the brand colour would vanish."""
    if not brand_hex:
        return text
    color = '#' + brand_hex.upper()
    # 2.3: dark brand colours (Tumblr 1.7, Mixcloud 2.2) vanish on the dark tile;
    # Pinterest red (2.5) and CNN red (2.6) stay.
    return color if contrast(color, background) >= 2.3 else text


def matches(name, query):
    return not query or query.casefold() in name.casefold()


class SitesTab:
    def __init__(self, app):
        from supported_sites import catalog
        self.app = app
        self.data = catalog()
        self.images = {}; self.paint_key = None; self.query = ''
        self.build_rail(); self.build_panel(); self.wire_navigation()
        roots = list(getattr(app, 'workspace_extra_roots', ()))
        app.workspace_extra_roots = roots + [self.panel]
        self.refresh_language()
        self.panel.after(400, self.tick)

    # ---- rail ---------------------------------------------------------
    def build_rail(self):
        from modern_pixel_studio import RailButton
        app = self.app
        after = getattr(getattr(app, 'pixel_studio', None), 'rail', None) or app.f_nav_conv
        self.rail = ctk.CTkFrame(app.nav_frame, fg_color='transparent', width=54, height=46)
        self.rail.pack(fill='x', pady=4, after=after)
        self.indicator = ctk.CTkFrame(self.rail, width=3, height=24, fg_color='transparent', corner_radius=2)
        self.indicator.place(x=0, y=11)
        self.button = RailButton(self.rail, app, self.open_tab, icon=ICON)
        self.button.pack(side='right')
        from ui_tooltip import Tooltip
        self.tooltip = Tooltip(self.button, lambda: tr('Desteklenen siteler'))

    def open_tab(self):
        polish = getattr(self.app, 'ui_polish', None)
        (getattr(polish, 'curtained', None) or self.app.sekme_degistir)(TAB)

    def shown(self):
        return getattr(self.app, 'service_selected', None) == TAB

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
            if str(app.sag_frame) in tuple(map(str, app.paned.panes())):
                app.paned.forget(app.sag_frame)
            app.library_visible = False
            self.panel.pack(side='top', fill='both', expand=True)
            self.panel.lift()
            self.button.set_active(True)
            self.repaint()
        app.sekme_degistir = switch
        refresh = app.refresh_navigation

        def refresh_navigation():
            refresh(); self.paint_indicator()
        app.refresh_navigation = refresh_navigation
        help = getattr(app, 'navigation_help', None)
        if help is not None:
            try:
                help.attach(self.button, 'Desteklenen siteler')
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
        wanted = palette(self.app)['text'] if self.shown() else 'transparent'
        if str(self.indicator.cget('fg_color')) != wanted:
            self.indicator.configure(fg_color=wanted)

    # ---- page ---------------------------------------------------------
    def build_panel(self):
        import ui_theme as brand
        app = self.app
        panel = self.panel = ctk.CTkScrollableFrame(app.orta_kapsayici, fg_color=brand.BACKGROUND, corner_radius=0)
        panel._workspace_root_canvas = True
        self.heading = ctk.CTkLabel(panel, text='Desteklenen siteler', anchor='w', font=ctk.CTkFont(size=26, weight='bold'))
        self.heading.pack(fill='x', padx=24, pady=(16, 8))
        self.search = ctk.CTkEntry(panel, height=38, width=360, placeholder_text='Site ara')
        self.search.pack(anchor='w', padx=24, pady=(0, 4))
        self.search.bind('<KeyRelease>', lambda e: self.filter(), add='+')
        self.popular_title = ctk.CTkLabel(panel, text='Popüler', anchor='w', font=ctk.CTkFont(size=18, weight='bold'))
        self.popular_title.pack(fill='x', padx=24, pady=(16, 12))
        self.popular = tk.Canvas(panel, highlightthickness=0, bd=0, height=10)
        self.popular.pack(fill='x', padx=24)
        self.others_title = ctk.CTkLabel(panel, text='', anchor='w', font=ctk.CTkFont(size=18, weight='bold'))
        self.others_title.pack(fill='x', padx=24, pady=(24, 12))
        self.others = tk.Canvas(panel, highlightthickness=0, bd=0, height=10)
        self.others.pack(fill='x', padx=24)
        # The final width arrives after the padding: draw for it at once, not
        # at the next periodic check (the grid jumped 0.4 s after opening).
        self.others.bind('<Configure>', lambda e: self.panel.after_idle(self.repaint), add='+')
        self.note = ctk.CTkLabel(panel, text='', anchor='w', justify='left', text_color=brand.TEXT_SECONDARY,
                                 font=ctk.CTkFont(size=13))
        self.note.pack(fill='x', padx=24, pady=(20, 24))
        panel._parent_canvas.bind('<Configure>', self.resized, add='+')

    def scale(self):
        import customtkinter
        return customtkinter.ScalingTracker.get_widget_scaling(self.panel)

    def resized(self, event):
        width = event.width / self.scale()
        from desktop_ui_wave2 import CONTENT_WIDTH
        pad = max(24, int((width - CONTENT_WIDTH) / 2) // 4 * 4)
        if pad != getattr(self, '_pad', None):
            self._pad = pad
            for widget in (self.heading, self.search, self.popular_title, self.popular, self.others_title, self.others, self.note):
                widget.pack_configure(padx=pad)
        key = round((width - 2 * pad) / 4)
        if key != getattr(self, '_width_key', None):
            self._width_key = key
            self.panel.after_idle(self.repaint)

    def filter(self):
        query = self.search.get().strip()
        if query != self.query:
            self.query = query
            self.draw()

    # ---- drawing ------------------------------------------------------
    def fonts(self, s):
        families = set(tkfont.families(self.panel))
        family = 'Source Sans 3' if 'Source Sans 3' in families else 'Segoe UI'
        return (tkfont.Font(root=self.panel, family=family, size=-round(14 * s)),
                tkfont.Font(root=self.panel, family=family, size=-round(17 * s), weight='bold'))

    def logo(self, slug, color, size):
        key = (slug, color, size)
        if key not in self.images:
            from PIL import Image, ImageTk
            from supported_sites import logo_path
            with Image.open(logo_path(slug)) as source:
                mask = source.convert('RGBA').getchannel('A')
            mask.thumbnail((size, size), Image.LANCZOS)
            image = Image.new('RGBA', mask.size, color); image.putalpha(mask)
            self.images[key] = ImageTk.PhotoImage(image, master=self.panel)
        return self.images[key]

    def fit(self, text, font, width):
        if font.measure(text) <= width:
            return text
        while text and font.measure(text + '…') > width:
            text = text[:-1]
        return text + '…'

    def rounded(self, canvas, x0, y0, x1, y1, r, fill):
        points = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1,
                  x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
        canvas.create_polygon(points, smooth=True, fill=fill, outline='')

    def draw(self):
        try:
            width = self.others.winfo_width()
        except tk.TclError:
            return
        if width < 50:
            return
        from supported_sites import initials
        p = palette(self.app); s = self.scale()
        self.paint_key = self.look()
        regular, bold = self.fonts(s)
        popular = [site for site in self.data['popular'] if matches(site['name'], self.query)]
        others = [name for name in self.data['others'] if matches(name, self.query)]

        # Popular: logo tiles, row by row.
        c = self.popular; c.delete('all'); c.configure(background=p['canvas'])
        gap = round(GAP * s); tile_h = round(TILE_H * s)
        columns = max(1, (width + gap) // (round(TILE_W * s) + gap))
        tile_w = (width - (columns - 1) * gap) / columns
        logo = round(LOGO * s)
        for i, site in enumerate(popular):
            row, col = divmod(i, columns)
            x0 = col * (tile_w + gap); y0 = row * (tile_h + gap)
            self.rounded(c, x0, y0, x0 + tile_w, y0 + tile_h, round(12 * s), p['panel'])
            cx = x0 + tile_w / 2; cy = y0 + round(14 * s) + logo / 2
            if site['slug']:
                c.create_image(cx, cy, image=self.logo(site['slug'], logo_color(site['hex'], p['panel'], p['text']), logo))
            else:
                self.rounded(c, cx - logo / 2, cy - logo / 2, cx + logo / 2, cy + logo / 2, round(10 * s), p['neutralhover'])
                c.create_text(cx, cy, text=initials(site['name']), fill=p['text'], font=bold)
            c.create_text(cx, y0 + tile_h - round(22 * s), text=self.fit(site['name'], regular, tile_w - round(16 * s)),
                          fill=p['text'], font=regular)
        rows = -(-len(popular) // columns)
        c.configure(height=max(1, rows * tile_h + max(0, rows - 1) * gap))
        packed = bool(self.popular.winfo_manager())
        if popular and not packed:
            pad = getattr(self, '_pad', 24)
            self.popular_title.pack(fill='x', padx=pad, pady=(16, 12), before=self.others_title)
            self.popular.pack(fill='x', padx=pad, before=self.others_title)
        elif not popular and packed:
            self.popular_title.pack_forget(); self.popular.pack_forget()

        # Everything else: names, row by row.
        c = self.others; c.delete('all'); c.configure(background=p['canvas'])
        line = round(LINE_H * s)
        columns = max(1, width // round(NAME_W * s))
        col_w = width / columns
        for i, name in enumerate(others):
            row, col = divmod(i, columns)
            c.create_text(col * col_w, row * line + line / 2, text=self.fit(name, regular, col_w - round(12 * s)),
                          anchor='w', fill=p['text'], font=regular)
        rows = -(-len(others) // columns)
        if not others and not popular:
            c.create_text(0, line / 2, text=str(tr('Sonuç yok')), anchor='w', fill=p['muted'], font=regular)
            rows = 1
        c.configure(height=max(1, rows * line))
        self.others_title.configure(text=RawText(f"{tr('Diğer siteler')} ({len(others)})"))

    # ---- refresh ------------------------------------------------------
    def look(self):
        """Everything the drawing depends on; the same look is not drawn twice."""
        p = palette(self.app)
        return (p['canvas'], p['panel'], p['text'], self.others.winfo_width(), self.query, self.scale(), language())

    def repaint(self):
        self.paint_indicator()
        if self.shown() and self.look() != self.paint_key:
            self.draw()

    def tick(self):
        """Light 400 ms check: redraw only when the theme or width changed."""
        try:
            if not self.panel.winfo_exists():
                return
        except tk.TclError:
            return
        self.refresh_if_changed()
        self.panel.after(400, self.tick)

    def refresh_if_changed(self):
        """Also run by window_transition, so a new window size is not redrawn once more later."""
        if self.panel.winfo_ismapped():
            self.paint_indicator()
            if self.look() != self.paint_key:
                self.draw()
        elif self.indicator.cget('fg_color') != 'transparent':
            self.paint_indicator()

    def refresh_language(self):
        self.note.configure(text=RawText(str(tr('Logolar sahiplerinin ticari markalarıdır. Simgeler: Simple Icons (CC0).'))))
        self.draw()


def install(app):
    if getattr(app, 'sites_tab', None) is None:
        app.sites_tab = SitesTab(app)
    return app.sites_tab
