"""Interface polish, wave 2: layout of the Download and Convert pages.

Installed by desktop_ui_polish.Polish; presentation only (no media logic).
"""
import tkinter as tk
from weakref import WeakSet
import localized_widgets as ctk
import localization
from localization import RawText, tr

# One content width for every page, so titles share the same left edge.
CONTENT_WIDTH = 1040
DROP_SOURCE = 'Dosyayı buraya sürükleyin'


def arrow_picture(size, color, background):
    """Download-to-bar arrow, anti-aliased on the given background (grey-scale, no tint)."""
    from PIL import Image, ImageDraw
    k = 4; s = size * k
    im = Image.new('RGB', (s, s), background); d = ImageDraw.Draw(im)
    w = 2 * k; mid = s // 2
    d.line([(mid, 2 * k), (mid, s - 7 * k)], fill=color, width=w)
    d.line([(mid - 6 * k, s - 13 * k), (mid, s - 7 * k), (mid + 6 * k, s - 13 * k)], fill=color, width=w, joint='curve')
    d.line([(4 * k, s - 2 * k), (s - 4 * k, s - 2 * k)], fill=color, width=w)
    return im.resize((size, size), Image.Resampling.LANCZOS)


class DropArrow(tk.Canvas):
    """Arrow drawn on the drop zone's own current colours; follows theme changes."""
    shown = WeakSet()

    def __init__(self, preview):
        import customtkinter
        self.size = round(22 * customtkinter.ScalingTracker.get_widget_scaling(preview))
        super().__init__(preview, width=self.size, height=self.size, highlightthickness=0, bd=0)
        self.preview = preview; self.key = None; self.photo = None
        DropArrow.shown.add(self)
        self.after(50, self.tick)

    def colors(self):
        p = self.preview
        background = p._apply_appearance_mode(p.cget('fg_color'))
        if background == 'transparent':
            background = p._apply_appearance_mode(p.cget('bg_color'))
        return p._apply_appearance_mode(p.cget('text_color')), background

    def tick(self):
        if not self.winfo_exists():
            return
        self.refresh()
        self.after(300, self.tick)

    def refresh(self):
        try:
            key = self.colors()
        except Exception:
            key = None
        if key and key != self.key and self.winfo_ismapped():
            from PIL import ImageTk
            self.key = key
            self.configure(background=key[1])
            self.photo = ImageTk.PhotoImage(arrow_picture(self.size, *key), master=self)
            self.delete('all'); self.create_image(0, 0, image=self.photo, anchor='nw')


def L(tr_text, en_text):
    from desktop_ui_copy import text
    return text(tr_text, en_text)


class Wave2:
    def __init__(self, polish):
        self.polish = polish
        self.app = polish.app
        self.ws = polish.ws
        self.panel = polish.panel
        self.details_open = False
        self.size_details()
        self.drop_zone()
        self.extra_outputs()

    # 3 -- one-line size summary, technical details on demand ------------
    def size_details(self):
        label = getattr(self.panel, 'size_info', None)
        if label is None or not hasattr(label, '_display_text'):
            return
        original = label._display_text

        def display(value):
            text = original(value)
            if not isinstance(text, str) or not text.strip():
                return text
            first, _, rest = text.partition('\n')
            if not rest.strip():
                return text
            if self.details_open:
                return text + '\n' + L('▴ Ayrıntıları gizle', '▴ Hide details')
            return first + '   ' + L('▾ Ayrıntılar', '▾ Details')
        label._display_text = display
        label.configure(cursor='hand2')

        def toggle(event=None):
            self.details_open = not self.details_open
            label.refresh_language()
        from click_release import bind_click
        bind_click(label, toggle, label)
        for child in label.winfo_children():
            bind_click(child, toggle, label)
        label.refresh_language()

    # 4 -- the cover area only takes room when there is a cover ----------
    def sync_cover(self):
        outputs = getattr(self.panel, 'outputs_ui', None)
        if outputs is None:
            return
        preview = outputs.cover_preview
        has_image = outputs.photo is not None
        managed = bool(preview.winfo_manager())
        if has_image and not managed:
            preview.pack(padx=12, pady=6, before=outputs.cover_hint)
        elif not has_image and managed:
            preview.pack_forget()

    # 5 -- a visible drop target in both themes -----------------------------
    def drop_zone(self):
        preview = getattr(self.ws, 'preview', None)
        if preview is None:
            return
        # 'media' painted it #181818 in both themes: invisible on dark,
        # a black slab on light. A raised panel reads as a target in both.
        preview._workspace_surface = 'neutralhover'
        preview.configure(corner_radius=16)
        if not hasattr(preview, '_display_text'):
            return
        original = preview._display_text
        # The '⤓' glyph is missing from the UI font: Windows drew it from a
        # fallback font as a 1 px stroke that ClearType tinted blue or orange.
        # A drawn icon stays white (dark theme) or black (light theme).
        arrow = DropArrow(preview)

        def display(value):
            text = original(value)
            if value == DROP_SOURCE or text == tr(DROP_SOURCE):
                arrow.place(relx=.5, rely=.5, y=-30, anchor='center')
                return '\n\n' + str(text) + '\n' + L('veya aşağıdan Dosya seç', 'or choose a file below')
            arrow.place_forget()
            return text
        preview._display_text = display
        preview.refresh_language()

    # 8 -- same content width and left edge on every page ---------------------
    def sync_widths(self):
        app, ws = self.app, self.ws
        self.panel.max_width = CONTENT_WIDTH
        convert = app.panel_convert
        try:
            scale = convert._get_widget_scaling()
        except AttributeError:
            scale = 1
        # Padding is cached (pack_info reports DPI-scaled pixels, so comparing
        # against it would re-pack on every pass at 125 %/150 %).
        width = convert.winfo_width() / scale
        if width > 1:
            pad = max(24, int((width - CONTENT_WIDTH) / 2) // 4 * 4)
            if getattr(self, '_convert_pad', None) != pad:
                self._convert_pad = pad
                for widget in (ws.heading, ws.subheading, ws.columns, getattr(ws, 'home_link', None)):
                    # Only page widgets: a heading inside the fixed left column
                    # already follows the columns' left edge.
                    if widget is not None and widget.winfo_manager() == 'pack' and widget.master is convert:
                        widget.pack_configure(padx=pad)
        # The visible start page body (wave 3 replaces the original one).
        home_body = next((c for c in ws.home.winfo_children() if c.winfo_manager() == 'pack'), None)
        if home_body is not None and ws.home.winfo_width() > 1 and home_body.winfo_manager() == 'pack':
            pad = max(32, int((ws.home.winfo_width() / scale - CONTENT_WIDTH) / 2) // 4 * 4)
            if getattr(self, '_home_pad', None) != (str(home_body), pad):
                self._home_pad = (str(home_body), pad)
                home_body.pack_configure(padx=pad)

    # 13 -- vertical crop, cover and subtitles under one heading -------------
    def extra_outputs(self):
        outputs = getattr(self.panel, 'outputs_ui', None)
        box = getattr(outputs, 'vertical_box', None) if outputs else None
        if box is None:
            return
        heading = ctk.CTkLabel(outputs.frame, text=RawText(L('Ek çıktılar', 'Extra outputs')),
                               anchor='w', font=ctk.CTkFont(size=15, weight='bold'))
        tk.Pack.pack_configure(heading, fill='x', pady=(18, 6), before=box)
        heading._scs_tr = ('Ek çıktılar', 'Extra outputs')
        self.extra_heading = heading

    def sync_texts(self):
        heading = getattr(self, 'extra_heading', None)
        if heading is not None:
            wanted = L(*heading._scs_tr)
            if str(heading.cget('text')) != wanted:
                heading.configure(text=RawText(wanted))

    def sync_drop_zone(self):
        """The colour pass never paints CTkLabel backgrounds; do it here."""
        preview = getattr(self.ws, 'preview', None)
        if preview is None:
            return
        # The colour pass asks for these too, so the two never repaint in turns.
        preview._workspace_media_colors = self.drop_zone_colors
        colour, text = self.drop_zone_colors()
        if preview.cget('fg_color') != colour:
            preview.configure(fg_color=colour)
        if preview.cget('text_color') != text:
            preview.configure(text_color=text)

    def drop_zone_colors(self):
        from desktop_ui_polish import palette
        p = palette(self.app)
        has_image = bool(getattr(self.ws, 'photo', None)) and bool(self.app.secili_donusturulecek_dosya)
        return (p['media'], p['muted']) if has_image else (p['neutralhover'], p['text'])

    def sync_subtitle_list(self):
        """Tk Listbox (download_extras_ui) in the panel's colours."""
        extras = getattr(self.panel, 'extras', None)
        box = getattr(extras, 'lang_list', None)
        if box is None:
            return
        from desktop_ui_polish import palette
        p = palette(self.app)
        wanted = dict(bg=p['panel'], fg=p['text'], selectbackground=p['selection'],
                      selectforeground=p['text'], highlightthickness=0, borderwidth=0,
                      font='{Segoe UI} 11')
        try:
            current = {k: box.cget(k) for k in wanted}
            changed = {k: v for k, v in wanted.items() if str(current[k]) != str(v)}
            if changed:
                box.configure(**changed)
            holder = box.master
            if str(holder.cget('bg')) != p['panel']:
                holder.configure(bg=p['panel'])
            self.subtitle_scrollbar(box, holder, p)
            self.subtitle_filter_caption(extras, p)
            self.extras_texts(extras)
        except tk.TclError:
            pass

    def subtitle_scrollbar(self, box, holder, p):
        """Windows draws tk.Scrollbar white in every theme; use the CTk one."""
        bar = getattr(self, 'sub_scroll', None)
        if bar is None:
            for child in holder.winfo_children():
                if isinstance(child, tk.Scrollbar):
                    child.pack_forget()
            bar = ctk.CTkScrollbar(holder, command=box.yview, width=12)
            box.configure(yscrollcommand=bar.set)
            tk.Pack.pack_configure(bar, side='right', fill='y')
            self.sub_scroll = bar
        colors = dict(fg_color=p['panel'], button_color=p['divider'], button_hover_color=p['controlborder'])
        changed = {k: v for k, v in colors.items() if str(bar.cget(k)) != v}
        if changed:
            bar.configure(**changed)

    def extras_texts(self, extras):
        """download_extras_ui builds its labels once as RawText, so a later
        language change left 'Altyazılar (.srt)' etc. in the start language."""
        from download_extras_ui import t
        pairs = getattr(self, 'extras_pairs', None)
        if pairs is None:
            pairs = [(getattr(extras, name, None), key) for name, key in (
                ('strip_label', 'strip'), ('hq_button', 'hq_frame'), ('chapter_button', 'chapters'),
                ('sponsor_button', 'sponsor'), ('subs_button', 'subs_download'))]
            # Section titles have no attribute: find them by their text now
            # (first pass runs at start-up, in the language they were built in).
            for frame, key in ((extras.subs, 'subs'), (extras.ready, 'ready_cuts')):
                start = str(t(key))
                pairs += [(w, key) for w in frame.winfo_children()
                          if isinstance(w, ctk.CTkLabel) and str(w.cget('text')) == start]
            self.extras_pairs = pairs = [(w, k) for w, k in pairs if w is not None]
        for widget, key in pairs:
            wanted = str(t(key))
            if str(widget.cget('text')) != wanted:
                widget.configure(text=RawText(wanted))

    def subtitle_filter_caption(self, extras, p):
        """CTkEntry hides its placeholder when it has a textvariable, so the
        language search box looked empty: name it with a caption above."""
        caption = getattr(self, 'sub_filter_caption', None)
        if caption is None:
            entry = next((w for w in extras.subs.winfo_children() if isinstance(w, ctk.CTkEntry)), None)
            if entry is None:
                return
            caption = ctk.CTkLabel(extras.subs, text='', anchor='w', font=ctk.CTkFont(size=13))
            tk.Pack.pack_configure(caption, fill='x', padx=12, pady=(2, 0), before=entry)
            self.sub_filter_caption = caption
            # The colour pass tells muted from body text by a label's first colour.
            import ui_theme as brand
            self.ws.colors.original_text[caption] = brand.TEXT_SECONDARY
        from download_extras_ui import t
        wanted = str(t('subs_filter'))
        if str(caption.cget('text')) != wanted:
            caption.configure(text=RawText(wanted))
        if str(caption.cget('text_color')) != p['muted']:
            caption.configure(text_color=p['muted'])

    def tick(self):
        self.sync_drop_zone()
        self.sync_subtitle_list()
        self.sync_cover()
        self.sync_widths()
        self.sync_texts()
