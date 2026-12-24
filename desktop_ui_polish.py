"""Modern interface polish (waves 1-3 of the 2026-12-12 UI review).

A presentation layer over the existing workspace: it never replaces media
logic, never touches Classic and keeps the user-approved rail look.

Button system
  primary    one per screen, filled pill (shape only; colours stay owned by
             WorkspaceColors)
  secondary  SCS_BUTTON_STYLE=box (default, user choice 2026-12-12): thin
             outlined rounded box.  SCS_BUTTON_STYLE=text: no box, icon + label.
  tabs       Whole/Cuts become an underlined segmented control.
"""
import os
import time
import tkinter as tk
import tkinter.font as tkfont
import customtkinter
import localized_widgets as ctk
import localization
import startup_batch
from localization import RawText
from ui_tooltip import Tooltip
from widget_tree import children

STYLE = os.environ.get('SCS_BUTTON_STYLE', 'box').strip().lower()
if STYLE not in ('text', 'box'):
    STYLE = 'box'

# Leading glyphs give text-only buttons an affordance without a box.
ICONS = {
    'folder': '\U0001F5C0', 'cancel': '✕', 'paste': '⎘',
    'new_output': '+', 'add': '+', 'new_range': '+', 'recover': '↺',
    'preview_cut': '▶', 'all_join': '⧉', 'all_separate': '☰',
}


THEME_CAPTION_SIZE = 9
THEME_CAPTION_MIN = 6


def L(tr_text, en_text):
    """New copy: Turkish source, translated by desktop_ui_copy for every UI language."""
    from desktop_ui_copy import text
    return RawText(text(tr_text, en_text))


def raw_pack(widget, **options):
    """pack() without CTk recording it.

    CTk replays a widget's last geometry call on every DPI/scaling change; a
    recorded before=<widget now hidden> then raised "isn't packed".
    """
    tk.Pack.pack_configure(widget, **options)


def palette(app):
    from desktop_workspace_colors import PALETTES
    return PALETTES[getattr(getattr(app, 'theme_transition', None), 'value', 'dark')]


class Polish:
    def __init__(self, app):
        self.l_texts = []
        self.caption_fonts = {}
        self.caption_fit = {}
        self.app = app
        self.ws = app.design_workspace
        self.panel = app.public_url_panel
        self.styled = set()
        self.tooltips = {}
        self.install_colors_hook()
        self.wave1()
        if 'wave2' not in self.skip:
            from desktop_ui_wave2 import Wave2
            self.wave2 = Wave2(self)
        if 'wave3' not in self.skip:
            from desktop_ui_wave3 import Wave3
            self.wave3 = Wave3(self)
        self.tick()

    # ---- colours -------------------------------------------------------
    def install_colors_hook(self):
        """Let the periodic colour pass honour outlined/underlined roles.

        WorkspaceColors.fix only reconfigures changed values, so substituting
        the role colour here keeps the pass idle (no redraw ping-pong).
        """
        colors = self.ws.colors
        original = colors.fix
        app = self.app

        def fix(widget, **values):
            role = getattr(widget, '_scs_role', None)
            if role in ('secondary', 'tab') and isinstance(widget, ctk.CTkButton):
                p = palette(app)
                if 'fg_color' in values:
                    values['fg_color'] = 'transparent'
                if 'hover_color' in values:
                    values['hover_color'] = p['neutralhover']
                if 'border_color' in values:
                    outlined = role == 'secondary' and STYLE == 'box'
                    values['border_color'] = p['divider'] if outlined else values['border_color']
                if role == 'tab' and 'text_color' in values:
                    values['text_color'] = p['text'] if getattr(widget, '_workspace_selected', False) else p['muted']
            elif role in ('play', 'filled') and isinstance(widget, ctk.CTkButton):
                # The transport's one emphasised control: a filled circle.
                p = palette(app)
                if 'fg_color' in values:
                    values['fg_color'] = p['disabled'] if widget.cget('state') == 'disabled' else p['action']
                if 'hover_color' in values:
                    values['hover_color'] = p['hover']
                if 'text_color' in values:
                    values['text_color'] = p['onprimary']
                if 'text_color_disabled' in values:
                    values['text_color_disabled'] = p['disabled_text']
            elif role == 'chip' and isinstance(widget, ctk.CTkButton):
                # Format chip: selected = raised with a bright outline, others quiet.
                p = palette(app)
                on = bool(getattr(widget, '_scs_var', None) and widget._scs_var.get())
                if 'fg_color' in values:
                    values['fg_color'] = p['selection'] if on else 'transparent'
                if 'hover_color' in values:
                    values['hover_color'] = p['neutralhover']
                if 'text_color' in values:
                    values['text_color'] = p['text'] if on else p['muted']
                if 'border_color' in values:
                    values['border_color'] = p['text'] if on else p['divider']
            return original(widget, **values)
        colors.fix = fix

    # ---- buttons -------------------------------------------------------
    def primary_set(self):
        app, ws, panel = self.app, self.ws, self.panel
        return {ws.primary_action, app.btn_donustur_baslat, ws.execution_footer.start,
                panel.start_button, app.btn_tumunu_baslat}

    def roots(self):
        app = self.app
        roots = [self.ws.home, app.panel_convert, self.panel, self.ws.execution_footer]
        if getattr(app, 'convert_left', None) is not None:
            roots.append(app.convert_left)  # Convert's left column, beside the scrolled page
        drawer = getattr(app, 'settings_drawer', None)
        if drawer is not None:
            roots.append(drawer)
        # Archive buttons were the last plain-text buttons; visit the pane only
        # while it is shown (its cards are built only then).
        archive = getattr(app, 'sag_frame', None)
        if archive is not None and archive.winfo_ismapped():
            roots.append(archive)
        roots.extend(getattr(app, 'workspace_extra_roots', ()))
        return [r for r in roots if r is not None]

    def style_buttons(self):
        primary = self.primary_set()
        tabs = set(self.panel.tab_buttons)
        keys = {w: k for w, k in getattr(self.panel, 'text_widgets', [])}
        nav = self.app.nav_frame

        def inside(widget, root):
            while widget is not None:
                if widget is root:
                    return True
                widget = widget.master
            return False

        def visit(widget):
            for child in children(widget):
                visit(child)
            if not isinstance(widget, ctk.CTkButton) or widget in self.styled:
                return
            if inside(widget, nav):
                return
            self.styled.add(widget)
            if widget in primary or getattr(widget, '_workspace_primary', False):
                height = int(widget.cget('height') or 44)
                widget._scs_role = 'primary'
                widget.configure(corner_radius=max(8, height // 2))
                return
            if widget in tabs or getattr(widget, '_scs_role', None) in ('play', 'filled', 'transport', 'chip'):
                return  # handled by tabs() / transport()
            widget._scs_role = 'secondary'
            radius = 10 if STYLE == 'box' else 16
            widget.configure(fg_color='transparent', corner_radius=radius,
                             border_width=1 if STYLE == 'box' else 0, hover=True)
            icon = ICONS.get(keys.get(widget))
            self.decorate(widget, icon if STYLE == 'text' else None)
        for root in self.roots():
            visit(root)

    # Turkish legacy labels in Title Case; every other control uses sentence case.
    SENTENCE_CASE_TR = {
        'Çıktı Klasörünü Seç': 'Çıktı klasörünü seç',
        'İşlemi İptal Et': 'İşlemi iptal et',
    }

    def round_fields(self):
        """Fields and menus share the rounded (pill) language of the buttons."""
        nav = self.app.nav_frame
        done = getattr(self, 'rounded', None)
        if not isinstance(done, dict):
            done = self.rounded = {}

        def visit(widget):
            for child in children(widget):
                visit(child)
            if widget is nav:
                return
            if isinstance(widget, (ctk.CTkEntry, ctk.CTkOptionMenu, ctk.CTkComboBox)):
                # Re-round when a later layer changes the height (the convert
                # resolution menu grew to 38 px after being rounded for 28).
                try:
                    height = int(widget.cget('height') or 36)
                except (tk.TclError, ValueError):
                    return
                if done.get(widget) == height:
                    return
                done[widget] = height
                try:
                    widget.configure(corner_radius=max(8, height // 2))
                except tk.TclError:
                    pass
        for root in self.roots():
            visit(root)

    def decorate(self, widget, icon=None):
        """Add a glyph / Turkish sentence case at the widget's display step.

        Legacy loops rewrite these labels every few hundred ms; decorating the
        text afterwards made the width flip on every pass. Hooking
        _display_text keeps the localisation source and is idempotent.
        """
        changed = bool(icon) and getattr(widget, '_scs_icon', None) != icon
        if icon:
            widget._scs_icon = icon
        if getattr(widget, '_scs_decorated', False) or not hasattr(widget, '_display_text'):
            if changed and hasattr(widget, 'refresh_language'):
                try:
                    widget.refresh_language()
                except (tk.TclError, AttributeError):
                    pass
            return
        original = widget._display_text
        table = self.SENTENCE_CASE_TR

        def display(value):
            shown_text = original(value)
            if isinstance(shown_text, str):
                if localization.language == 'tr':
                    shown_text = table.get(shown_text, shown_text)
                glyph = getattr(widget, '_scs_icon', None)
                if glyph and shown_text and not shown_text.startswith(glyph):
                    shown_text = glyph + '  ' + shown_text
            return shown_text
        widget._display_text = display
        widget._scs_decorated = True
        try:
            widget.refresh_language()
        except (tk.TclError, AttributeError):
            pass

    def icons(self):
        """Language changes re-run every widget's display step; nothing to poll."""
        for widget in list(self.styled):
            if widget.winfo_exists() and getattr(widget, '_scs_role', None) == 'secondary':
                self.decorate(widget)

    def tabs(self):
        panel = self.panel
        group = panel.tab_buttons[0].master
        group._workspace_surface = 'transparent'
        group.configure(fg_color='transparent', corner_radius=0)
        self.tab_bars = []
        for index, button in enumerate(panel.tab_buttons):
            button._scs_role = 'tab'
            button.configure(corner_radius=6, border_width=0, height=38)
            bar = tk.Frame(group, height=2, bd=0, highlightthickness=0)
            bar.grid(row=1, column=index, sticky='ew', padx=10)
            self.tab_bars.append(bar)
            # The shared focus handler restores a 1 px box on the selected
            # segment at FocusOut; the underline replaces that box here.
            button._canvas.bind('<FocusOut>', lambda event: self.sync_tabs(), add='+')
        original = panel.switch_mode

        def switch_mode(cut):
            result = original(cut)
            self.sync_tabs()
            return result
        panel.switch_mode = switch_mode
        self.sync_tabs()

    def sync_tabs(self):
        p = palette(self.app)
        for index, (button, bar) in enumerate(zip(self.panel.tab_buttons, self.tab_bars)):
            selected = index == int(self.panel.cut_mode)
            colour = p['text'] if selected else p['divider']
            if str(bar.cget('background')) != colour:
                bar.configure(background=colour)
            # Selection is colour + underline only: toggling the font weight
            # fought the typography pass and resized the tabs every ~0.6 s.
            if int(button.cget('border_width')) == 1:
                button.configure(border_width=0)

    # ---- wave 1 --------------------------------------------------------
    # Uniform media glyphs (Segoe UI Symbol carries all of them on Windows).
    # Plain arrows/triangles: the media-control emoji (U+23EE...) render as
    # boxed glyphs in Windows fonts.
    TRANSPORT = ('⇤', '−1 s', '◂', '▶', '▸', '+1 s', '⇥', '♪')

    def transport(self):
        """One tidy player bar: equal glyphs, a filled play circle, mute apart."""
        panel = self.panel
        bar = getattr(panel, 'controls', None)
        buttons = getattr(panel, 'nav_buttons', [])
        if bar is None or len(buttons) != len(self.TRANSPORT):
            return
        bar._workspace_surface = 'panel'
        bar.configure(corner_radius=24)
        bar.pack_configure(pady=(14, 10), ipadx=6, ipady=4)
        glyph = ctk.CTkFont(family='Segoe UI', size=17)
        seconds = ctk.CTkFont(size=13, weight='bold')
        for index, (button, symbol) in enumerate(zip(buttons, self.TRANSPORT)):
            self.styled.add(button)
            if index == 3:
                button._scs_role = 'play'
                button.configure(text=RawText(symbol), width=46, height=46, corner_radius=23,
                                 font=ctk.CTkFont(family='Segoe UI', size=17), border_width=0)
            elif index in (1, 5):
                # Jump buttons show the user's chosen step (seek_preferences:
                # "−5s"/"+5s"); keep their text, restyle only.
                button._scs_role = 'secondary'
                button.configure(width=52, height=40, corner_radius=20, fg_color='transparent',
                                 border_width=0, font=seconds)
            else:
                button._scs_role = 'secondary'
                button.configure(text=RawText(symbol), width=40, height=40,
                                 corner_radius=20, fg_color='transparent', border_width=0,
                                 font=glyph)
        self.transport_buttons = buttons

    def sync_transport(self):
        # Mute is a different kind of control; panel.layout re-grids with
        # padx=4 on every resize, so restore the gap cheaply here.
        buttons = getattr(self, 'transport_buttons', None)
        if buttons and buttons[-1].winfo_manager() == 'grid':
            if str(buttons[-1].grid_info().get('padx')) not in ('18 4', '(18, 4)'):
                buttons[-1].grid_configure(padx=(18, 4))

    FORMAT_GROUPS = (
        (('Video', 'Video'), ('MP4', 'MOV', 'MKV', 'WebM')),
        (('Ses', 'Audio'), ('MP3', 'WAV', 'FLAC', 'AAC')),
        (('Hareketli görsel', 'Animated image'), ('GIF', 'WEBP')),
    )

    def format_chips(self):
        """Replace the 10-checkbox grid with grouped toggle chips.

        The chips drive the very same BooleanVars, so planning, audio-only
        preselection and saved choices are unchanged.
        """
        outputs = getattr(self.panel, 'outputs_ui', None)
        if outputs is None:
            return
        choices = outputs.choices
        frame = ctk.CTkFrame(outputs.frame, fg_color='transparent')
        raw_pack(frame, fill='x', pady=(4, 12), before=choices)
        choices.pack_forget()
        self.chips = {}
        self.chip_labels = []
        from desktop_url_panel import text as panel_text
        heading = ctk.CTkLabel(frame, text=panel_text('outputs'), anchor='w',
                               font=ctk.CTkFont(size=15, weight='bold'))
        heading.pack(fill='x', pady=(0, 8))
        self.chip_heading = heading
        for (tr_name, en_name), formats in self.FORMAT_GROUPS:
            row = ctk.CTkFrame(frame, fg_color='transparent')
            row.pack(fill='x', pady=3)
            caption = ctk.CTkLabel(row, text=L(tr_name, en_name), width=130, anchor='w',
                                   font=ctk.CTkFont(size=13))
            caption.pack(side='left')
            caption._scs_tr = (tr_name, en_name)
            self.chip_labels.append(caption)
            for fmt in formats:
                var = outputs.selected.get(fmt)
                if var is None:
                    continue
                chip = ctk.CTkButton(row, text=RawText(fmt), width=78, height=32, corner_radius=16,
                                     border_width=1, fg_color='transparent',
                                     font=ctk.CTkFont(size=13, weight='bold'),
                                     command=lambda f=fmt: self.toggle_format(f))
                chip.pack(side='left', padx=(0, 8))
                chip._scs_role = 'chip'
                chip._scs_var = var
                chip._scs_format = fmt
                self.styled.add(chip)
                self.chips[fmt] = chip
        self.sync_chips()

    def toggle_format(self, fmt):
        outputs = self.panel.outputs_ui
        var = outputs.selected[fmt]
        # At least one output must stay selected; the planner needs a target.
        if var.get() and sum(v.get() for v in outputs.selected.values()) <= 1:
            return
        var.set(not var.get())
        box = outputs.boxes.get(fmt)
        if box is not None and getattr(box, '_command', None):
            box._command()
        else:
            outputs.layout()
        self.sync_chips()
        self.ws.colors.apply()

    def sync_chips(self):
        for fmt, chip in getattr(self, 'chips', {}).items():
            on = chip._scs_var.get()
            label = fmt  # selection is shown by fill + outline, no tick (user choice)
            if str(chip.cget('text')) != label:
                chip.configure(text=RawText(label))
            state = 'normal' if str(self.panel.outputs_ui.boxes[fmt].cget('state')) != 'disabled' else 'disabled'
            if str(chip.cget('state')) != state:
                chip.configure(state=state)
        for caption in getattr(self, 'chip_labels', []):
            wanted = str(L(*caption._scs_tr))
            if str(caption.cget('text')) != wanted:
                caption.configure(text=RawText(wanted))
        heading = getattr(self, 'chip_heading', None)
        if heading is not None:
            # Built once with the language of that moment; follow later changes.
            from desktop_url_panel import text as panel_text
            wanted = str(panel_text('outputs'))
            if str(heading.cget('text')) != wanted:
                heading.configure(text=RawText(wanted))

    # ---- tab switch curtain --------------------------------------------
    CURTAIN_POLL_MS = 30
    CURTAIN_MIN_S = 0.28  # painting the new page takes ~250 ms behind the picture
    CURTAIN_MAX_S = 0.5

    def tab_curtain(self):
        """Hide the half-built page while a tab is switched.

        Filming a switch to Convert showed five partial frames in ~270 ms
        (blank area, one column, half-drawn boxes). The switch now runs under
        a still picture of the old page (frozen); the finished page appears
        at once. The in-window cover is only the fallback without a picture.
        """
        app = self.app
        self.curtain = tk.Frame(app, bd=0, highlightthickness=0)
        self.curtain_state = None
        self.switching = self.steadying = self.warming = self.collecting = False

        def original(tab):
            return app.sekme_degistir(tab)

        def switch(tab):
            """Only for switches the user clicks (rail, start cards, back link).

            Programmatic switches (startup, tests, other layers) stay direct:
            the cover costs ~0.4 s per switch and a 31-language test run
            switches hundreds of times.
            """
            same = getattr(self.ws, 'tab', None) == ('convert' if tab == 'edit' else tab)
            if same:
                return original(tab)
            return self.frozen(lambda: original(tab), page='convert' if tab == 'edit' else tab)
        self.curtained = switch
        app.after(2500, self.warm_pages)
        app.after(1200, self.prebuild)
        for button, tab in ((app.btn_nav_indir, 'indir'), (app.btn_nav_convert, 'convert')):
            try:
                button.configure(command=lambda tab=tab: self.curtained(tab))
            except tk.TclError:
                pass

    PICTURE_ALPHA = 0.999  # 254/255: the picture window stays a layered window

    # Small toggles (a section opening, Whole/Cuts) repaint far less than a
    # whole page; they settle sooner behind the picture.
    QUICK_MIN_S = 0.1

    def frozen(self, action, area='content', min_s=None, fade_ms=0, page=None, drawer=False):
        """Run a visible change under a still picture of the window (Windows).

        page: the tab this change opens. Its picture from the last visit is
        shown at once (a few ms after the click) while the real page is laid
        out and painted underneath; without one (first visit, other size,
        theme or language) the old page stays until the new one is ready.
        drawer: the settings open or close; both states have a picture too.
        """
        picture = self.native_picture()
        if picture is None:
            return self.frozen_tk(action, area=area, min_s=min_s, fade_ms=fade_ms)
        app = self.app
        try:
            mapped = app.winfo_ismapped()
        except tk.TclError:
            mapped = False
        if self.switching or not mapped:
            return action()
        self.switching = True
        self.watch_maps()
        started = time.perf_counter()
        rail = mark = left = None
        try:
            if area == 'content':
                box = self.content_box(False)
            else:
                box = self.beside_rail() if drawer else (0, 0, app.winfo_width(), app.winfo_height())
            shot = picture.capture(box)
            shown = shot
            if page is not None and shot is not None:
                look, leaving = self.page_look(box), getattr(self.ws, 'tab', None)
                self.page_pictures[leaving] = (look, shot, self.changes.stamp())
                known = self.page_pictures.get(page)
                # Opening a page closes the archive pane. A page that changed
                # while it was closed is never shown as it was.
                if (known is not None and known[0] == self.page_look(box, archive=False)
                        and not self.changes.changed(page, known[2])):
                    shown = known[1]
                    mark = lambda: self.mark_rail(page)
                else:
                    mark = None
                rail = self.hold_rail(box[0])
            elif drawer and shot is not None:
                opening = getattr(app, 'settings_drawer', None) is None
                tab = self.ws.tab
                left = self.drawer_pictures[not opening, tab] = [self.drawer_look(box), shot, None, None]
                known = self.drawer_pictures.get((opening, tab))
                if (known is not None and known[0] == left[0] and (not opening or self.wave3.drawer_ready())
                        and self.drawer_picture_fits(known, tab)):
                    shown, fade_ms = known[1], 0
                    mark = lambda: self.mark_settings(opening)
                rail = self.hold_rail(box[0])
            if shown is not None:
                # The rail's old picture leaves in the refresh that brings the page's.
                picture.show(shown, box, through=shown is not shot, before=mark, other=rail if mark else None)
                if mark:
                    rail = None
            pictured = time.perf_counter()
            held = self.hold_painting(box[1]) if shown is not None else ()
            self.collecting = startup_batch.collect()
            try:
                return action()
            finally:
                try:
                    acted = time.perf_counter()
                    self.flush_repaint()
                    self.settle_page(held)
                    self.last_settle.update(picture_ms=round((pictured - started) * 1000),
                                            action_ms=round((acted - pictured) * 1000))
                except tk.TclError:
                    pass  # the window was closed meanwhile
        finally:
            self.switching = False
            if left is not None:
                if getattr(app, 'settings_drawer', None) is not None:
                    self.changes.watch('drawer', app.settings_drawer)
                left[2:] = self.changes.stamp(), self.page_checksum()   # what follows is a real change
            if fade_ms > 0:
                self.fade_picture(picture, fade_ms)
            picture.hide(rail)
            self.pack_pictures()

    def mark_rail(self, page):
        """The rail marks the new page in the same frame as its picture."""
        import ui_theme as brand
        app = self.app
        app.service_selected = page
        app.refresh_navigation()
        for button, tab in ((app.btn_nav_indir, 'indir'), (app.btn_nav_convert, 'convert')):
            color = brand.TEXT_PRIMARY if tab == page else brand.TEXT_SECONDARY
            if button.cget('text_color') != color:
                button.configure(text_color=color)
        for name, tab in (('pixel_studio', 'pixel'), ('sites_tab', 'sites')):
            section = getattr(app, name, None)
            if section is not None:
                section.button.set_active(tab == page)
        self.pump(0.1)      # painted by the time the picture appears

    def mark_settings(self, opened):
        self.app.btn_settings.configure(fg_color=self.wave3.open_mark() if opened else 'transparent')
        self.pump(0.03)

    def page_checksum(self):
        """What the window shows right of the rail, without the open drawer."""
        x, y, width, height = self.beside_rail()
        drawer = getattr(self.app, 'settings_drawer', None)
        if drawer is not None and drawer.winfo_ismapped():
            width = drawer.winfo_x() - x
        shot = self.native_picture().capture((x, y, width, height)) if width > 0 else None
        return shot and shot.checksum()

    def drawer_picture_fits(self, known, tab):
        """The page still is as it was when the change that hid the picture ended."""
        stamp = self.changes.stamp()
        if known[2] is None:
            return False
        if getattr(self.app, 'settings_drawer', None) is None and self.changes.changed('drawer', known[2]):
            return False    # a line in the closed drawer has news
        if self.changes.changed(tab, known[2]):
            # Touched, but maybe not to look different.
            if known[3] is None or known[3] != self.page_checksum():
                return False
            known[2] = stamp
        return True

    def beside_rail(self):
        edge = self.app.nav_frame.winfo_width()
        return edge, 0, self.app.winfo_width() - edge, self.app.winfo_height()

    def drawer_look(self, box):
        app = self.app
        return (box, getattr(self.ws, 'tab', None), palette(app)['canvas'], localization.language,
                app._get_window_scaling(), bool(getattr(app, 'library_visible', False)))

    def hold_rail(self, width):
        """No picture of the new page: the rail changes with the page, not before.

        Its own click-through picture; the next click still reaches the rail.
        """
        box = (0, 0, width, self.app.winfo_height())
        shot = self.rail_picture.capture(box) if width > 0 else None
        if shot is not None and self.rail_picture.show(shot, box, through=True):
            return self.rail_picture
        return None

    def page_look(self, box, archive=None):
        """Pictures of pages are only valid for the same size and appearance."""
        app = self.app
        if archive is None:
            archive = bool(getattr(app, 'library_visible', False))
        return (box, palette(app)['canvas'], localization.language, app._get_window_scaling(), archive,
                getattr(app, 'settings_drawer', None) is not None)

    # ---- pages prepared while nobody is using the app -------------------
    PAGES = ('convert', 'pixel', 'sites', 'indir')
    WARM_EVERY_MS = 700
    WARM_IDLE_S = 1.5
    WARM_POINTER_IDLE_S = 3.0   # while the pointer rests on the window
    WARM_DRAWER_IDLE_S = 4.0

    def prebuild(self, waiting=None):
        """Create the native windows of closed pages and sections, a few per turn.

        Windows makes them when a part is first shown, ~3 ms each: a third to
        half of every first opening. Unmapped, one by one, nobody notices.
        """
        try:
            if waiting is None:
                waiting = [self.app.paned]
            end = time.perf_counter() + 0.012
            while waiting and time.perf_counter() < end:
                widget = waiting.pop()
                if widget.winfo_exists() and not isinstance(widget, (tk.Menu, tk.Toplevel)):
                    if not self.switching:
                        widget.winfo_id()
                    waiting.extend(widget.children.values())
            if waiting:
                self.app.after(25, lambda: self.prebuild(waiting))
        except tk.TclError:
            pass  # closed meanwhile

    def warm_pages(self):
        """Have a picture of every page ready, also for its first visit.

        A page never opened at this size/theme/language needs its full layout
        and paint before it can be shown. With no input for a moment, one
        such page is opened, drawn and closed again under a picture of the
        unchanged window (nothing visible happens), so the click finds it.
        """
        try:
            if not self.app.winfo_exists():
                return
            page = self.cold_page()
            if page is not None:
                self.warm_page(page)
            elif self.pages_ready and self.cold_drawer():
                self.warm_drawer()
        except tk.TclError:
            pass
        except Exception as exc:
            self.last_warm_error = repr(exc)
            return
        try:
            self.app.after(self.WARM_EVERY_MS, self.warm_pages)
        except tk.TclError:
            pass

    def cold_drawer(self):
        """The settings drawer takes the longest to build: have it built too."""
        import page_picture
        ready = getattr(getattr(self, 'wave3', None), 'drawer_ready', None)
        if (ready is None or page_picture.seconds_since_input() < self.WARM_DRAWER_IDLE_S or not self.at_rest()):
            return False
        if not ready():
            return self.first_try(('drawer', self.wave3.drawer_inputs()))
        # Built: is there a picture of it beside the open page as it is now?
        tab, box = self.ws.tab, self.beside_rail()
        look, known = self.drawer_look(box), self.drawer_pictures.get((True, tab))
        if known is not None and known[0] == look and self.drawer_picture_fits(known, tab):
            return False
        return self.first_try(('drawer', look, self.page_checksum()))

    def again(self, page):
        """A closed page changed: prepare it anew, ever more rarely if it goes on."""
        now = time.monotonic()
        waits = self.warm_again = getattr(self, 'warm_again', {})
        after, wait = waits.get(page, (0, 2.0))
        if now < after:
            return False
        if now > after + 60:
            wait = 2.0
        waits[page] = (now + wait, min(wait * 3, 60.0))
        return True

    def first_try(self, what):
        """Never prepare the same thing again and again if it does not stick."""
        tries = self.warm_tries = getattr(self, 'warm_tries', {})
        if len(tries) > 200:
            tries.clear()
        tries[what] = tries.get(what, 0) + 1
        return tries[what] <= 2

    def warm_drawer(self):
        """Built, laid out and closed again under a picture; painted in idle slices."""
        toggle, self._warm_look = self.wave3.drawer_toggle, None

        def build(held):
            # The rows in view; the others follow when it is opened.
            from page_picture import input_waiting
            app = self.app
            self.wave3.lazy_drawer = True
            before = None
            try:
                box = self.beside_rail()
                closed = self.page_checksum()
                toggle()
                self.changes.watch('drawer', app.settings_drawer)
                self.pump(self.SETTLE_MAX_S)
                if not input_waiting():
                    # Its picture, too: the click then shows it at once.
                    self.settle_page(held)
                    if not input_waiting():
                        shot = self.native_picture().capture(box)
                        before = shot and [self.drawer_look(box), shot, None, closed]
                    held[:] = self.hold_painting()
                    self.collecting = startup_batch.collect()
                toggle()
                if before:
                    self.pump(self.SETTLE_MAX_S)
                    self.lay_out()
                    before[2] = self.changes.stamp()
                    self.drawer_pictures[True, self.ws.tab] = before
            finally:
                self.wave3.lazy_drawer = False
            self.same_page = getattr(self.app, 'settings_drawer', None) is None
        self.under_picture(build)

    def at_rest(self):
        """Nothing is running, open or half done that a prepared page could disturb."""
        app = self.app
        cat = getattr(app, 'mascot', None)
        if getattr(cat, 'visible', False) and getattr(cat, 'mode', None) not in ('sleep', 'sit', 'idle', 'laydown'):
            return False  # it would stop in mid-step for that moment
        rail_tip = getattr(app, 'navigation_help', None)
        if any(tip is not None and (tip.timer or tip.window)
               for tip in (Tooltip.latest, rail_tip if getattr(rail_tip, 'shown', None) else None)):
            return False  # leaving the page for a moment would take the tip away
        return not (self.switching or self.native_picture() is None
                    or getattr(self.ws, 'tab', None) not in self.PAGES
                    or app.state() not in ('normal', 'zoomed') or not app.winfo_viewable()
                    or float(app.attributes('-alpha')) < 0.99 or app.grab_current() is not None
                    or getattr(app, 'settings_drawer', None) is not None
                    or str(app.sag_frame) in tuple(map(str, app.paned.panes()))
                    or getattr(getattr(app, 'theme_transition', None), 'running', False)
                    or self.busy() or str(app.btn_donustur_baslat.cget('state')) == 'disabled'
                    or (self.ws.tab == 'indir' and self.panel.metadata is not None))

    pages_ready = False     # nothing left to prepare: the drawer's turn

    def cold_page(self):
        import page_picture
        self.pages_ready = False
        if page_picture.seconds_since_input() < self.WARM_IDLE_S or not self.at_rest():
            return None
        if page_picture.seconds_since_input() < self.WARM_POINTER_IDLE_S:
            x, y = self.app.winfo_pointerxy()
            left, top = self.app.winfo_rootx(), self.app.winfo_rooty()
            if left <= x < left + self.app.winfo_width() and top <= y < top + self.app.winfo_height():
                return None     # about to be used: not now
        current = self.ws.tab
        look = self.page_look(self.content_box(False))
        if look != getattr(self, '_warm_look', None):
            self._warm_look = look  # let a new size or theme settle first
            return None
        for page in self.PAGES:
            if page == current:
                continue
            if self.page_pictures.get(page, (None,))[0] != look:
                if self.first_try((page, look)):
                    return page
            elif (time.monotonic() - self.changes.at[page] > 1.0
                    and self.changes.changed(page, self.page_pictures[page][2])
                    and self.again(page)):
                return page
        self.pages_ready = True
        return None

    def warm_page(self, page):
        app, current = self.app, self.ws.tab

        def visit(held):
            from page_picture import input_waiting
            app.sekme_degistir(page)
            # Laid out first, painted after: input can end it in between.
            self.pump(self.SETTLE_MAX_S)
            if not input_waiting():
                self.restyle_page()
                self.pump(self.SETTLE_MAX_S)
            if input_waiting():
                if self.ws.tab == page:
                    app.sekme_degistir(current)
                    self.same_page = True
                return
            self.settle_page(held)
            box = self.content_box(False)
            # Somebody is back: return to their page before handling the click.
            if self.ws.tab != page:
                return  # they opened another page meanwhile
            shot = None if input_waiting() else self.native_picture().capture(box)
            if shot is not None:
                self.page_pictures[page] = (self.page_look(box), shot, self.changes.stamp())
            held[:] = self.hold_painting()
            self.collecting = startup_batch.collect()
            app.sekme_degistir(current)
            self.same_page = True
        self.under_picture(visit)

    def under_picture(self, change):
        """Run `change`, which ends where it began, without anything visible."""
        app, picture = self.app, self.native_picture()
        focus = app.focus_get()
        whole = (0, 0, app.winfo_width(), app.winfo_height())
        shot = picture.capture(whole)
        if shot is None or not picture.show(shot, whole):
            return
        self.switching = self.warming = True
        self.same_page = False
        places = self.places()
        self.watch_maps()
        held = self.hold_painting()
        self.collecting = startup_batch.collect()
        try:
            change(held)
        finally:
            # Back where it was: a click that waited gets the right control.
            self.warming = False
            app.update_idletasks()
            picture.let_through(True)
            if self.same_page:
                # The page that was open is back, unchanged: its pixels are put
                # back instead of painting it again (300-400 ms).
                self.pump(self.SETTLE_MAX_S)
                if self.collecting:
                    self.collecting = False
                    startup_batch.paint_collected(app)
                self.release_painting(held, repaint=False)
                if self.places() != places:
                    self.release_painting(held)
                    self.pump(self.SETTLE_MAX_S)
                elif not shot.restore(app.winfo_id()):
                    self.release_painting(held)
            else:
                self.settle_page(held)
            self.switching = False
            self.mapped_frozen = []
            picture.hide()
            self.pack_pictures()
        if focus is not None and focus.winfo_exists() and app.focus_get() is not focus:
            focus.focus_set()

    def steady(self, widget, action):
        """A small move inside `widget` (a scroll step), shown when painted.

        Windows moves the old pixels at once and the page paints the strip
        that came into view later: the row at the edge showed twice (filmed:
        30-250 ms). The old picture stays over the area for that moment.
        """
        app, picture = self.app, self.native_picture()
        if (picture is None or self.switching or self.steadying or picture.shot is not None
                or widget.winfo_toplevel() is not app or not widget.winfo_viewable()):
            return action()
        box = (widget.winfo_rootx() - app.winfo_rootx(), widget.winfo_rooty() - app.winfo_rooty(),
               widget.winfo_width(), widget.winfo_height())
        shot = picture.capture(box)
        if shot is None or not picture.show(shot, box):
            return action()
        self.steadying = True
        try:
            result = action()
            self.pump(0.5)
            return result
        finally:
            self.steadying = False
            if picture.shot is shot:
                picture.hide()

    def pack_pictures(self, delay_ms=400):
        """Compress the page pictures once the change is over, one per turn."""
        def pack():
            if self.switching:
                return      # the next change packs them
            shown = self.native_picture().shot
            for shot in [entry[1] for entry in (*self.page_pictures.values(), *self.drawer_pictures.values())]:
                if shot.bitmap and shot is not shown:
                    shot.pack()
                    self.app.after(30, pack)
                    return
        self.app.after(delay_ms, pack)

    def native_picture(self):
        if not hasattr(self, '_native_picture'):
            import page_picture
            self._native_picture = page_picture.PagePicture(self.app) if page_picture.SUPPORTED else None
            self.rail_picture = page_picture.PagePicture(self.app) if page_picture.SUPPORTED else None
            self.page_pictures = {}         # tab -> (look, picture, stamp)
            self.drawer_pictures = {}       # (settings open?, tab) -> [look, picture, stamp]
            if self._native_picture is not None:
                self.watch_changes()
        return self._native_picture

    def watch_changes(self):
        import page_changes
        app = self.app
        pixel, sites = getattr(app, 'pixel_studio', None), getattr(app, 'sites_tab', None)
        self.changes = page_changes.install({
            'indir': (app.panel_indir, getattr(app, 'public_url_panel', None)),
            'convert': (app.panel_convert, getattr(app, 'convert_left', None),
                        getattr(self.ws, 'execution_footer', None)),
            'pixel': (getattr(pixel, 'panel', None), getattr(pixel, 'footer', None)),
            'sites': (getattr(sites, 'panel', None),)})

    @staticmethod
    def fade_picture(picture, fade_ms):
        start = time.perf_counter()
        while True:
            t = (time.perf_counter() - start) * 1000 / fade_ms
            if t >= 1:
                return
            picture.fade(1.0 - t * t * (3 - 2 * t))
            time.sleep(0.008)

    def pump(self, limit_s):
        """Layout and paint events only, until none is left.

        update() also runs timers: with the page's own periodic checks due
        again and again it did not return for seconds (measured 1-4 s, once
        minutes) while the window stood still.
        """
        end = time.perf_counter() + limit_s
        dooneevent = self.app.tk.dooneevent
        if self.warming:
            from page_picture import input_waiting
        # DONT_WAIT | WINDOW_EVENTS | IDLE_EVENTS
        while not (self.warming and input_waiting()) and dooneevent(2 | 4 | 32):
            if time.perf_counter() > end:
                return False
        return True

    # The picture is only taken away over a finished page; this bound is for
    # a page that never comes to rest, not a target.
    SETTLE_MAX_S = 3.0

    def hold_painting(self, top=0):
        """No painting right of the rail until the page is laid out.

        top: where the picture starts. The brand header above it is not
        covered: held, Windows cleared it to black (filmed on 'Gelişmiş').

        The page was painted twice: half laid out, then finished. The rail
        stays live: its highlight answers the click at once.
        """
        import ctypes
        held = []
        for child in self.app.winfo_children():
            if child is self.app.nav_frame or child.winfo_class() == 'Toplevel' or not child.winfo_ismapped():
                continue
            if child.winfo_y() + child.winfo_height() <= top:
                continue
            hwnd = child.winfo_id()
            ctypes.windll.user32.SendMessageW(hwnd, 0x000B, 0, 0)  # WM_SETREDRAW off
            held.append((child, hwnd))
        return held

    @staticmethod
    def release_painting(held, repaint=True):
        import ctypes
        user32 = ctypes.windll.user32
        for child, hwnd in held:
            try:
                if not child.winfo_exists():
                    continue
                shown = child.winfo_ismapped()
            except tk.TclError:
                continue
            user32.SendMessageW(hwnd, 0x000B, 1, 0)  # sets WS_VISIBLE again
            if not shown:
                user32.ShowWindow(hwnd, 0)  # hidden by the change itself
            elif repaint:
                user32.RedrawWindow(hwnd, None, None, 0x0001 | 0x0080)  # INVALIDATE | ALLCHILDREN
        # What a held part uncovered belongs to the window behind it, which
        # was not told: a strip of the old page stayed beside the drawer.
        if held and repaint:
            try:
                user32.RedrawWindow(held[0][0].winfo_toplevel().winfo_id(), None, None, 0x0001 | 0x0040)  # NOCHILDREN
            except tk.TclError:
                pass

    def settle_page(self, held=()):
        """Lay out, restyle and paint the changed page behind the picture."""
        start = time.perf_counter()
        try:
            self.pump(self.SETTLE_MAX_S)
            laid = time.perf_counter()
            self.lay_out()
            passed = time.perf_counter()
        finally:
            if self.collecting:
                self.collecting = False
                startup_batch.paint_collected(self.app)
            self.release_painting(held)
        if not held:
            self.paint_mapped()
        self.pump(self.SETTLE_MAX_S)
        # For measurements (development/check_transition_glitches_hidden.py).
        self.last_settle = {'loop_ms': round((laid - start) * 1000), 'passes_ms': round((passed - laid) * 1000),
                            'final_ms': round((time.perf_counter() - passed) * 1000)}

    def lay_out(self):
        for _ in range(4):
            self.resized_frozen = 0
            self.restyle_page()
            self.pump(self.SETTLE_MAX_S)
            if not self.resized_frozen:
                break  # the styling moved nothing: the final layout

    def places(self):
        """Where everything on the open page is; equal means nothing moved."""
        call, split = self.app.tk.call, self.app.tk.splitlist
        out, stack = {}, [str(self.app.paned)]
        while stack:
            path = stack.pop()
            if call('winfo', 'ismapped', path):
                out[path] = call('winfo', 'geometry', path)
                stack.extend(split(call('winfo', 'children', path)))
        return out

    def restyle_page(self):
        split = getattr(self.app, 'convert_split_scroll', None)
        if split is not None:
            split.update()
        for name in ('conversion_resize', 'conversion_pixel_art'):
            section = getattr(self.app, name, None)
            if section is not None:
                section.refresh()
        from desktop_ui_wave2 import DropArrow
        for arrow in list(DropArrow.shown):
            if arrow.winfo_exists():
                arrow.refresh()
        # The periodic cosmetic passes (colours, type, button fit) run now on
        # the settled page, so nothing restyles after the picture is lifted.
        self.ws.colors.apply()
        self.ws.typography.apply()
        try:
            from desktop_download_copy import fit_controls
            fit_controls(self.ws)
        except Exception:
            pass
        self.settle_once()
        self.ws.colors.apply()
        self.redraw_drawn()

    def redraw_drawn(self):
        """Self-drawn parts take the final colours now, not at their next tick.

        They copy the colour of what lies around them, so they come last.
        """
        from desktop_ui_wave2 import DropArrow
        for arrow in list(DropArrow.shown):
            if arrow.winfo_exists():
                arrow.refresh()
        for name in ('pixel_studio', 'sites_tab'):
            page = getattr(self.app, name, None)
            if page is not None:
                page.button.draw()
                page.refresh_if_changed()

    def frozen_tk(self, action, area='content', min_s=None, fade_ms=0):
        """Run a visible change under a still picture of the window.

        Every large change was filmed drawing in stages: a tab paints its new
        page in ~250 ms, the settings drawer is built and then restyled, a
        theme change repaints widget by widget (white boxes, inverted labels).
        The picture lies over the window in a separate top-level window, so
        the window underneath lays out *and paints* completely (a cover
        inside the window would stop it from painting); then the picture is
        removed at once, or faded out (theme). area: 'content' (right of the
        rail, below the header) or 'window'. Only for user actions: tests and
        programmatic calls use the actions directly.
        """
        app = self.app
        try:
            mapped = app.winfo_ismapped()
        except tk.TclError:
            mapped = False
        if getattr(self, 'picture_pending', False):
            # Called from the event turn that paints the picture: running now
            # would show the change before the picture is up. It runs under
            # the same picture as soon as that is shown.
            self.deferred.append(action)
            return None
        if self.switching or not mapped:
            return action()
        self.switching = True
        box = self.content_box() if area == 'content' else self.window_box()
        self.picture_pending = True
        self.deferred = []
        self.watch_maps()
        try:
            snapshot = self.snapshot(box)
        finally:
            self.picture_pending = False
        if snapshot is None and area == 'content':
            self.cover()
        try:
            result = action()
            while self.deferred:
                self.deferred.pop(0)()
            return result
        finally:
            try:
                self.flush_repaint()
                self.settle_now(cover=snapshot is None and area == 'content', min_s=min_s)
                if snapshot is not None:
                    self.paint_all()
            finally:
                self.switching = False
                if snapshot is not None:
                    self.fade_out(snapshot, fade_ms)
                    try:
                        snapshot.destroy()
                    except tk.TclError:
                        pass
                try:
                    self.curtain.place_forget()
                except tk.TclError:
                    pass

    def watch_maps(self):
        """Remember controls that appear (are mapped) while frozen."""
        self.mapped_frozen = []
        if getattr(self, '_map_binding', None) is None:
            def mapped(event):
                if self.switching and isinstance(getattr(event, 'widget', None), tk.Misc):
                    self.mapped_frozen.append(event.widget)
            self._map_binding = self.app.bind_all('<Map>', mapped, add='+')
            self.resized_frozen = 0

            def resized(event):
                self.resized_frozen += 1
            self.app.bind_all('<Configure>', resized, add='+')

    def paint_all(self):
        """Paint the controls that appeared under the picture before it goes.

        A control mapped while the picture lay over it was sometimes never
        painted (filmed: Pixel Art's disabled 'Tümünü kaydet' showed a black
        box where its text belongs, until something else repainted it).
        Only those controls (topmost ones; children come along): repainting
        the whole window added 3-7 s to a theme change. Invalidate only: no
        RDW_ERASE (that flashed columns black).
        """
        if self.paint_mapped():
            self.app.update()

    def paint_mapped(self):
        widgets = getattr(self, 'mapped_frozen', None) or []
        self.mapped_frozen = []
        if os.name != 'nt' or not widgets:
            return
        roots, seen = [], set()
        for widget in widgets:
            try:
                if not widget.winfo_exists() or not widget.winfo_ismapped():
                    continue
                name = str(widget)
            except tk.TclError:
                continue
            if name not in seen:
                seen.add(name)
                roots.append((name, widget))
        names = {name for name, _ in roots}
        roots = [w for name, w in roots if not any(name.startswith(other + '.') for other in names)]
        try:
            import ctypes
            user32 = ctypes.windll.user32
            for widget in roots:
                user32.RedrawWindow(widget.winfo_id(), None, None, 0x0001 | 0x0080)  # INVALIDATE | ALLCHILDREN
            return True
        except Exception:
            pass

    def flush_repaint(self):
        """A repaint queued by modern_repaint runs now, behind the picture."""
        pending = getattr(self.app, '_repaint_after', None)
        if pending is None:
            return
        try:
            self.app.after_cancel(pending)
        except tk.TclError:
            pass
        self.app._repaint_after = None
        try:
            from modern_repaint import repaint_now
            repaint_now(self.app)
        except Exception:
            pass

    def window_box(self):
        self.app.update_idletasks()
        return 0, 0, max(1, self.app.winfo_width()), max(1, self.app.winfo_height())

    def fade_out(self, top, fade_ms):
        """Let the new picture show through the old one (theme change)."""
        if fade_ms <= 0:
            return
        import time
        start = time.perf_counter()
        try:
            while True:
                t = (time.perf_counter() - start) * 1000 / fade_ms
                if t >= 1:
                    break
                top.attributes('-alpha', max(0.0, self.PICTURE_ALPHA * (1.0 - t * t * (3 - 2 * t))))
                top.update_idletasks()
                time.sleep(0.012)
        except tk.TclError:
            pass

    def snapshot(self, box=None):
        """Freeze the window (or part of it) as a picture in a window on top.

        Painting a new page takes ~250 ms however it is scheduled. A separate
        top-level window does not clip the main window, so the new state is
        fully laid out *and painted* behind the picture, then shown at once.
        Painting under a sibling cover, or with WM_SETREDRAW, either never
        happened until uncovering or mixed old and new pages.
        """
        try:
            from PIL import ImageTk
            x, y, w, h = box or self.content_box()
            rx, ry = self.app.winfo_rootx() + x, self.app.winfo_rooty() + y
            image = self.window_pixels(x, y, w, h, rx, ry)
            top = self.picture_window()
            photo = ImageTk.PhotoImage(image, master=top)
            top._label.configure(image=photo)
            top._label.image = photo
            top.geometry(f'{w}x{h}+{rx}+{ry}')
            # Shown fully transparent until its picture is painted: a window
            # appears before its first paint, and that frame was black.
            top.attributes('-alpha', 0.0)
            top.deiconify()
            if self.app_topmost():
                top.attributes('-topmost', True)  # above the main window even if it is topmost
            top.lift()
            top.update_idletasks()
            top.update()
            # Not 1.0: Tk then drops the layered style, which throws the
            # painted picture away and showed one black frame.
            top.attributes('-alpha', self.PICTURE_ALPHA)
            top.update_idletasks()
            self.keep_mascot_on_top()
            return top
        except Exception as exc:
            # Fall back to the in-window cover, but leave a trace for debugging.
            self.last_snapshot_error = repr(exc)
            return None

    def window_pixels(self, x, y, w, h, rx, ry):
        """The window's own pixels; a screen grab only if that is unavailable."""
        image = None
        try:
            from freeze_frame import grab
            image = grab(self.app, x, y, w, h)
        except Exception as exc:
            self.last_snapshot_error = repr(exc)
        if image is None:
            from PIL import ImageGrab
            image = ImageGrab.grab(bbox=(rx, ry, rx + w, ry + h), all_screens=True)
        return image

    def app_topmost(self):
        try:
            return bool(int(self.app.attributes('-topmost')))
        except (tk.TclError, ValueError):
            return False

    def keep_mascot_on_top(self):
        """The cat walks on the window; the picture must not hide it."""
        top = getattr(getattr(self.app, 'mascot', None), 'top', None)
        try:
            if top is not None and top.winfo_ismapped():
                top.lift()
        except tk.TclError:
            pass

    def picture_window(self):
        """One reusable borderless window, with Windows open/close animations off.

        A fresh Toplevel fades in; during the fade the half-built page showed
        through and the window looked dimmed.
        """
        top = getattr(self, '_picture', None)
        if top is not None and top.winfo_exists():
            return top
        top = tk.Toplevel(self.app)
        top._background_helper = True  # never blocks closing the app (window_lifecycle)
        top.withdraw()
        top.overrideredirect(True)
        top.transient(self.app)
        top._label = tk.Label(top, bd=0, highlightthickness=0)
        top._label.pack()
        top.update_idletasks()
        if os.name == 'nt':
            try:
                import ctypes
                hwnd = ctypes.windll.user32.GetParent(top.winfo_id()) or top.winfo_id()
                value = ctypes.c_int(1)  # DWMWA_TRANSITIONS_FORCEDISABLED = 3
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 3, ctypes.byref(value), ctypes.sizeof(value))
            except (AttributeError, OSError):
                pass
        # Hide instead of destroying so the next switch reuses it without animation.
        def hide():
            try:
                top.attributes('-topmost', False)
                top.withdraw()
                top._label.configure(image='')
                top._label.image = None
            except tk.TclError:
                pass
        top.destroy = hide
        self._picture = top
        return top

    def settle_now(self, cover=True, min_s=None):
        """Run the event loop behind the cover until the page stops changing.

        CTk widgets keep drawing for several event-loop turns after geometry
        settles, so an after()-based check lifted the cover too early.
        """
        import time
        from window_reveal import _layout
        start = time.monotonic()
        try:
            self._settle_loop(cover, start, _layout, self.CURTAIN_MIN_S if min_s is None else min_s)
        except tk.TclError:
            # The window was closed during the switch (the X button is handled
            # inside update()); nothing left to restyle.
            return

    def _settle_loop(self, cover, start, _layout, min_s=None):
        min_s = self.CURTAIN_MIN_S if min_s is None else min_s
        # A small toggle settles in fewer turns than a whole page.
        needed = 2 if min_s < self.CURTAIN_MIN_S else 4
        last = None; stable = 0
        self.layout_ms = 0.0
        while True:
            # tk.PanedWindow restacks its panes above siblings whenever it
            # re-arranges them, which put the half-built page over the cover.
            if cover:
                self.curtain.lift()
            self.app.update()
            if not self.app.winfo_exists():
                return
            if cover:
                self.curtain.lift()
            measured = time.monotonic()
            current = _layout(self.app)
            self.layout_ms += (time.monotonic() - measured) * 1000
            stable = stable + 1 if current == last else 0
            last = current
            waited = time.monotonic() - start
            if (stable >= needed and waited >= min_s) or waited >= self.CURTAIN_MAX_S:
                break
            time.sleep(0.015)
        looped = time.monotonic()
        # The periodic cosmetic passes (colours, type, button fit) run now on
        # the settled page, so nothing restyles after the picture is lifted.
        self.ws.colors.apply()
        self.ws.typography.apply()
        try:
            from desktop_download_copy import fit_controls
            fit_controls(self.ws)
        except Exception:
            pass
        self.settle_once()
        self.ws.colors.apply()
        passed = time.monotonic()
        for _ in range(3 if needed > 2 else 2):
            if cover:
                self.curtain.lift()
            self.app.update()
            time.sleep(0.02)
        # For measurements (development/check_transition_glitches_hidden.py).
        self.last_settle = {'loop_ms': round((looped - start) * 1000), 'layout_ms': round(self.layout_ms), 'passes_ms': round((passed - looped) * 1000),
                            'final_ms': round((time.monotonic() - passed) * 1000)}

    def content_box(self, flush=True):
        app = self.app
        if flush:
            app.update_idletasks()
        x = self.app.nav_frame.winfo_width()
        bbox = app.grid_bbox(column=1, row=1)
        y = bbox[1] if bbox and bbox[3] > 0 else 0
        return x, y, max(1, app.winfo_width() - x), max(1, app.winfo_height() - y)

    def cover(self):
        x, y, w, h = self.content_box()
        self.curtain.configure(background=palette(self.app)['canvas'])
        self.curtain.place(x=x, y=y, width=w, height=h)
        self.curtain.lift()
        self.curtain.update_idletasks()

    def settle_curtain(self):
        import time
        from window_reveal import _layout
        state = self.curtain_state
        if state is None:
            return
        now = time.monotonic()
        state['start'] = state['start'] or now
        try:
            self.app.update_idletasks()
            current = _layout(self.app)
        except tk.TclError:
            return
        state['stable'] = state['stable'] + 1 if current == state['last'] else 0
        state['last'] = current
        waited = now - state['start']
        if (state['stable'] >= 2 and waited >= self.CURTAIN_MIN_S) or waited >= self.CURTAIN_MAX_S:
            self.curtain_state = None
            try:
                self.ws.colors.apply()
                self.app.update_idletasks()
            except tk.TclError:
                pass
            self.curtain.place_forget()
        else:
            self.app.after(self.CURTAIN_POLL_MS, self.settle_curtain)

    # ---- media frames follow the source aspect ratio -------------------
    def aspect_frames(self):
        """Preview (Cuts) and convert source areas take the video's own shape.

        Both were fixed 16:9-ish boxes, so a square or vertical video sat in
        a wide black frame. The panel's layout() keeps re-setting the
        preview height; intercept that call on the surface itself.
        """
        panel = self.panel
        surface = panel.surface
        original = surface.configure

        def configure(cnf=None, **kw):
            if 'height' in kw:
                size = self.preview_size()
                if size:
                    kw['height'] = size[1]
                    kw['width'] = size[0]
            return original(cnf, **kw)
        surface.configure = configure
        surface.config = configure
        try:
            surface.pack_configure(fill='none', anchor='center')
        except tk.TclError:
            pass

    @staticmethod
    def fit(ratio, width, max_height, min_height=120):
        """Largest (w, h) with w/h == ratio inside width x max_height."""
        if not ratio or width <= 0:
            return None
        height = width / ratio
        if height > max_height:
            height = max_height
            width = height * ratio
        return max(80, int(width)), max(min_height, int(height))

    def download_ratio(self):
        metadata = self.panel.metadata or {}
        best = None
        for fmt in metadata.get('formats') or []:
            w, h = fmt.get('width'), fmt.get('height')
            try:
                w, h = int(w or 0), int(h or 0)
            except (TypeError, ValueError):
                continue
            if w > 0 and h > 0 and (best is None or w * h > best[0] * best[1]):
                best = (w, h)
        return best[0] / best[1] if best else None

    def preview_size(self):
        panel = self.panel
        ratio = self.download_ratio() or 16 / 9
        # Measure the scroll body, never the viewer: the viewer's width follows
        # the surface it contains, so sizing the surface from it oscillated by
        # a pixel at 125 %/150 % scaling and never let the layout settle.
        try:
            width = panel.body.winfo_width() - 40
        except tk.TclError:
            return None
        if width <= 1:
            return None
        width = width // 8 * 8
        large = getattr(panel, 'large_preview', False)
        return self.fit(ratio, width, 560 if large else 380)

    def sync_preview_aspect(self):
        size = self.preview_size()
        surface = self.panel.surface
        if not size:
            return
        try:
            if (int(surface.cget('width')), int(surface.cget('height'))) != size:
                surface.configure(height=size[1])
            if hasattr(self.panel, 'resize_still'):
                still = getattr(self.panel, 'still', None)
                if still is not None and getattr(self, '_still_size', None) != size:
                    self._still_size = size
                    self.panel.after_idle(self.panel.resize_still)
        except tk.TclError:
            pass

    def sync_source_aspect(self):
        """Convert: the drop/preview box takes the chosen file's shape."""
        preview = getattr(self.ws, 'preview', None)
        if preview is None or not preview.winfo_exists():
            return
        meta = getattr(self.app, 'conversion_source_metadata', None) or {}
        try:
            ratio = float(meta.get('width')) / float(meta.get('height'))
        except (TypeError, ValueError, ZeroDivisionError):
            ratio = None
        scaling = preview._get_widget_scaling()
        # The grid column, not the source frame: the frame's width follows its
        # content, so sizing the content from it fed back (1 px ping-pong at
        # 125 %/150 % scaling kept the layout manager busy forever).
        try:
            slot = getattr(self.ws, 'source_slot', self.ws.source)
            column = self.ws.columns.grid_bbox(column=int(slot.grid_info().get('column', 0)), row=0)
            available = (column[2] - 20 * scaling) / scaling if column and column[2] > 0 else 0
        except (tk.TclError, ValueError):
            available = 0
        if available <= 1:
            return
        if ratio and self.app.secili_donusturulecek_dosya:
            # Once a file is chosen a compact thumbnail is enough (was 380 px tall);
            # the space below holds the pixel art preview.
            size = self.fit(ratio, int(available // 8 * 8), 180)
            wanted = ('none', size[0], size[1])
        elif self.app.secili_donusturulecek_dosya:
            wanted = ('x', None, 180)  # chosen file, shape not known yet: still compact
        else:
            wanted = ('x', None, 280)  # empty drop target keeps its wide shape
        previous = getattr(self, '_source_shape', None)
        if previous == wanted or (previous and previous[0] == wanted[0] == 'none'
                                  and abs(previous[1] - wanted[1]) <= 8 and abs(previous[2] - wanted[2]) <= 8):
            return
        self._source_shape = wanted
        fill, width, height = wanted
        try:
            if width is None:
                preview.configure(height=int(height))
            else:
                preview.configure(width=int(width), height=int(height))
            preview.pack_configure(fill=fill, anchor='center')
        except tk.TclError:
            pass

    def wave1(self):
        # SCS_UI_POLISH_SKIP=name,name lets a developer bisect a problem.
        skip = {s.strip() for s in os.environ.get('SCS_UI_POLISH_SKIP', '').split(',') if s.strip()}
        for name in ('tab_curtain', 'aspect_frames', 'style_buttons', 'round_fields', 'format_chips', 'page_title',
                     'transport', 'tabs', 'footer', 'link_row', 'progress_after_inspect',
                     'rail_tooltips', 'folder_click', 'dropdowns', 'convert_actions'):
            if name not in skip:
                getattr(self, name)()
        self.skip = skip

    def page_title(self):
        """'Video indir' was 22 pt while the other page titles are 26 pt."""
        for widget, key in getattr(self.panel, 'text_widgets', []):
            if key == 'title':
                try:
                    widget.configure(font=ctk.CTkFont(size=26, weight='bold'))
                except tk.TclError:
                    pass

    def footer(self):
        """Folder left · (Cancel while busy) · Start right, as the only pill."""
        panel = self.panel
        actions = panel.start_button.master
        buttons = {k: w for w, k in panel.text_widgets if w.master is actions}
        self.folder_button = buttons.get('folder')
        self.cancel_button = buttons.get('cancel')
        actions.grid_columnconfigure(0, weight=1)
        actions.grid_columnconfigure((1, 2), weight=0)
        if self.folder_button:
            self.folder_button.grid_configure(row=0, column=0, sticky='w', padx=0)
        if self.cancel_button:
            self.cancel_button.grid_configure(row=0, column=1, sticky='e', padx=(8, 8))
        panel.start_button.grid_configure(row=0, column=2, sticky='e', padx=0)
        panel.start_button.configure(width=220)

    def busy(self):
        panel = self.panel
        job = getattr(panel, 'asset_job', None)
        return bool(panel.operation) or bool(job and not job.done.is_set())

    def sync_footer(self):
        if not self.cancel_button:
            return
        busy = self.busy()
        shown = bool(self.cancel_button.winfo_manager())
        if busy and not shown:
            self.cancel_button.grid()
        elif not busy and shown:
            self.cancel_button.grid_remove()

    def link_row(self):
        """Visible label above the URL field and a Paste action beside it.

        CTkEntry hides placeholder_text when a textvariable is attached, so the
        field had no visible prompt at all.
        """
        panel = self.panel
        entry = panel.entry
        info = entry.pack_info()
        info.pop('in', None)
        self.link_caption = ctk.CTkLabel(panel.body, text=L('Video bağlantısı', 'Video link'),
                                         anchor='w', font=ctk.CTkFont(size=13, weight='bold'))
        self.link_caption._scs_tr = ('Video bağlantısı', 'Video link')
        self.l_texts.append(self.link_caption)
        raw_pack(self.link_caption, fill='x', pady=(0, 6), before=entry)
        row = ctk.CTkFrame(panel.body, fg_color='transparent')
        raw_pack(row, fill='x', pady=info.get('pady', (0, 12)), before=entry)
        row.grid_columnconfigure(0, weight=1)
        entry.pack_forget()
        entry.pack(in_=row, side='left', fill='x', expand=True)
        entry.lift(row)
        self.paste_button = ctk.CTkButton(row, text=L('Yapıştır', 'Paste'), width=110, height=42,
                                          command=self.paste)
        self.paste_button._scs_tr = ('Yapıştır', 'Paste')
        self.l_texts.append(self.paste_button)
        self.paste_button.pack(side='left', padx=(8, 0))
        self.decorate(self.paste_button, ICONS['paste'] if STYLE == 'text' else None)
        # Resolve: the link is already being read in the background since it was
        # pasted, so the result usually appears the moment this is pressed.
        self.resolve_button = ctk.CTkButton(row, text=L('Çözümle', 'Resolve'), width=110, height=42,
                                            command=panel.resolve_now)
        self.resolve_button._scs_tr = ('Çözümle', 'Resolve')
        self.l_texts.append(self.resolve_button)
        self.resolve_button.pack(side='left', padx=(8, 0))
        self.link_row_frame = row

    def paste(self):
        try:
            value = self.app.clipboard_get().strip()
        except tk.TclError:
            return
        if value:
            self.panel.url.set(value.splitlines()[0][:2048])
            self.panel.entry.icursor('end')

    def progress_after_inspect(self):
        """Inspecting a link or preparing its preview is not a download: no full bar."""
        panel = self.panel
        original = panel.poll

        def poll():
            before = panel.operation
            result = original()
            if before in ('inspect', 'prepare') and panel.operation is None:
                panel.progress.set(0)
            return result
        panel.poll = poll

    def rail_tooltips(self):
        app = self.app
        from desktop_url_panel import text as panel_text
        items = [
            (app.btn_nav_indir, lambda: panel_text('title')),
            (app.btn_nav_convert, lambda: L('Dosya dönüştür', 'Convert file')),
            (app.btn_settings, lambda: L('Ayarlar', 'Settings')),
            (app.language_menu, lambda: L('Arayüz dili', 'Interface language')),
        ]
        toggle = getattr(app, 'library_toggle', None)
        if toggle is not None:
            items.append((toggle, lambda: L('Arşiv', 'Archive')))
        for widget, text in items:
            if widget is not None and widget not in self.tooltips:
                self.tooltips[widget] = Tooltip(widget, text)

    def folder_click(self):
        panel = self.panel
        label = panel.folder_label

        def open_folder(event=None):
            try:
                os.startfile(str(panel.folder))  # noqa: S606 - user's own output folder
            except OSError:
                pass
        label.configure(cursor='hand2')
        from click_release import bind_click
        bind_click(label, open_folder)  # on release, not when a drag starts on it

    def convert_actions(self):
        """File and folder pickers read as actions: glyph, left aligned."""
        app = self.app
        pairs = ((getattr(app, 'frame_dosya_secim', None), '\U0001F5CE'),
                 (getattr(app, 'frame_c_klasor', None), ICONS['folder']))
        for frame, icon in pairs:
            if frame is None:
                continue
            for child in frame.winfo_children():
                if isinstance(child, ctk.CTkButton):
                    self.decorate(child, icon if STYLE == 'text' else None)
                    child.configure(anchor='w')
                    if child.winfo_manager() == 'pack':
                        child.pack_configure(anchor='w', fill='none')

    def hide_empty_labels(self):
        """Empty status lines left dark gaps; show them only with content.

        A line that comes or goes moves everything below it: filmed as five
        half-moved pages with rows drawn twice, so it happens in one step.
        """
        panel = self.panel

        def wrong(name):
            widget = getattr(panel, name, None)
            if widget is None:
                return False
            has_text = bool(str(widget.cget('text')).strip())
            managed = widget.winfo_manager() == 'pack'
            return (managed and not has_text) or (has_text and not managed and hasattr(widget, '_scs_pack'))
        if not any(map(wrong, ('size_info', 'result_label'))):
            return
        if panel.winfo_viewable() and not self.switching and not startup_batch.collecting():
            self.frozen(self.place_status_lines, min_s=self.QUICK_MIN_S)
        else:
            self.place_status_lines()

    def place_status_lines(self):
        panel = self.panel
        for name in ('size_info', 'result_label'):
            widget = getattr(panel, name, None)
            if widget is None:
                continue
            has_text = bool(str(widget.cget('text')).strip())
            managed = widget.winfo_manager() == 'pack'
            if managed and not has_text:
                info = widget.pack_info()
                parent = info.get('in', widget.master)
                slaves = parent.pack_slaves()
                index = slaves.index(widget)
                anchor = slaves[index + 1] if index + 1 < len(slaves) else None
                info.pop('in', None)
                widget._scs_pack = (info, anchor)
                widget.pack_forget()
            elif has_text and not managed and hasattr(widget, '_scs_pack'):
                info, anchor = widget._scs_pack
                if anchor is not None and anchor.winfo_exists() and anchor.winfo_manager() == 'pack':
                    raw_pack(widget, before=anchor, **info)
                else:
                    raw_pack(widget, **info)

    def dropdowns(self):
        """Convert: resolution preset matches the other menus; help left-aligned."""
        resize = getattr(self.app, 'conversion_resize', None)
        if resize is None:
            return
        try:
            resize.preset.configure(height=38, corner_radius=19)  # pill, like the other menus
            resize.info.configure(anchor='w', justify='left')
            # The caption sat flush against the frame's rounded top edge and
            # was clipped; give it the same rhythm as "Hedef format" above.
            caption = next(c for c in resize.winfo_children() if isinstance(c, ctk.CTkLabel))
            caption.pack_configure(pady=(8, 6))
            caption.configure(anchor='w')
            self.resize_caption = caption
            # Its own (translatable) text, restored outside Turkish.
            self.resize_caption_source = getattr(caption, '_source_text', {}).get('text', caption.cget('text'))
            resize.info.pack_configure(pady=(6, 4))
            # Same type and muted tone as "Dönüştürülecek kategori"/"Hedef
            # format" (size 12, TEXT_SECONDARY). The colour pass decides
            # muted vs. body text from a label's first colour, so record it.
            import ui_theme as brand
            for label in (caption, resize.info):
                label.configure(font=ctk.CTkFont(size=12), text_color=brand.TEXT_SECONDARY)
                self.ws.colors.original_text[label] = brand.TEXT_SECONDARY
        except (AttributeError, StopIteration, tk.TclError):
            pass

    def sync_resize_caption(self):
        """'Çözünürlük — küçült / büyüt' -> 'Çözünürlük', like its sibling labels."""
        caption = getattr(self, 'resize_caption', None)
        if caption is None or not caption.winfo_exists():
            return
        if localization.language == 'tr':
            if str(caption.cget('text')) != 'Çözünürlük':
                caption.configure(text=RawText('Çözünürlük'))
        else:
            # The Turkish shortening is a RawText and would stay after a
            # language change; give the label its translatable source back.
            source = getattr(self, 'resize_caption_source', None)
            if source is not None and isinstance(getattr(caption, '_source_text', {}).get('text'), RawText):
                caption.configure(text=source)

    def sync_texts(self):
        """Layer-made labels follow a language change made while running."""
        # The rail picker is built before the Turkic languages are registered,
        # so a saved 'KK' was rejected and the button kept showing 'TR'.
        picker = getattr(self.app, 'language_menu', None)
        wanted_code = localization.LANGUAGES.get(localization.language)
        if picker is not None and wanted_code and picker.get() != wanted_code:
            try:
                picker.set(wanted_code)
            except tk.TclError:
                pass
        for widget in list(self.l_texts):
            try:
                wanted = str(L(*widget._scs_tr))
                if str(widget.cget('text')) != wanted:
                    widget.configure(text=RawText(wanted))
            except tk.TclError:
                self.l_texts.remove(widget)

    def sync_theme_caption(self):
        """Rail theme caption ('Koyu') has the width measured for Turkish, so
        longer translations (kk 'Қараңғы') were clipped. Step the font down
        until the word fits. The area itself is never resized: widening it
        started an endless relayout of the rail."""
        app = self.app
        caption = getattr(app, 'theme_caption', None)
        area = getattr(app, 'theme_area', None)
        if caption is None or area is None or not caption.winfo_ismapped():
            return
        inner = getattr(caption, '_label', caption)
        text = str(inner.cget('text'))
        scale = area._get_widget_scaling() if hasattr(area, '_get_widget_scaling') else 1.0
        width = int(float(area.cget('width')) * scale)
        # Another pass may put a fresh full-size font back after a language
        # change; that font becomes the new base. Ours are never resized in place
        # (the original object may be shared with other labels).
        current = caption.cget('font')
        if not hasattr(current, 'cget'):
            return
        mine = set(map(id, self.caption_fonts.values()))
        if id(current) not in mine:
            caption._scs_base_font = current
        original = getattr(caption, '_scs_base_font', current)
        base = int(original.cget('size')) or THEME_CAPTION_SIZE
        family = original.cget('family')
        key = (text, width, base, family)
        size = self.caption_fit.get(key)
        if size is None:
            size = base
            while size > THEME_CAPTION_MIN:
                if tkfont.Font(family=family, size=-int(size * scale)).measure(text) <= width:
                    break
                size -= 1
            self.caption_fit[key] = size
        wanted = original if size == base else self.caption_fonts.setdefault(
            # localized_widgets.CTkFont lifts 9-12 to 13-14; the rail needs small.
            (family, size), customtkinter.CTkFont(family=family, size=size))
        if current is not wanted:
            caption.configure(font=wanted)

    # ---- periodic ------------------------------------------------------
    def freeze_controls(self):
        """User clicks that re-lay out or repaint much of the window run frozen.

        Idempotent (the theme button may be rebuilt); only the click paths
        are wrapped, the methods themselves stay direct for tests and code.
        """
        if 'tab_curtain' in getattr(self, 'skip', set()):
            return
        app = self.app
        switch = getattr(app, 'theme_switch', None)
        callback = getattr(switch, 'callback', None)
        if callback is not None and not getattr(callback, '_scs_frozen', False):
            def theme(callback=callback):
                # Filmed: ~10 patchwork frames (white boxes, inverted labels)
                # while every widget repainted. Now the old picture fades out
                # over the finished new theme.
                try:
                    reduced = bool(app.ayarlari_oku().get('reduce_animations', False))
                except Exception:
                    reduced = False
                return self.frozen(callback, area='window', fade_ms=0 if reduced else 160)
            theme._scs_frozen = True
            switch.callback = theme
        ws = self.ws
        # Language: every label, width and the page layout change; filmed as
        # 3-7 frames with half-translated pages.
        picker = getattr(app, 'language_menu', None)
        callback = getattr(picker, 'callback', None)
        if callback is not None and not getattr(callback, '_scs_frozen', False):
            def language(value, callback=callback):
                return self.frozen(lambda: callback(value), area='window')
            language._scs_frozen = True
            picker.callback = language
        # Choosing or dropping a file on Convert: preview, source box and
        # settings column were filmed building up in 9 frames.
        sources = getattr(app, 'conversion_sources', None)
        if sources is not None and not getattr(sources, '_scs_frozen', False):
            def conversion_sources(paths, sources=sources):
                # One file is examined first; the page then changes under a
                # picture of its own (StudioPro.conversion_sources).
                if len(paths) == 1 and os.path.isfile(str(paths[0])):
                    return sources(paths)
                return self.frozen(lambda: sources(paths))
            conversion_sources._scs_frozen = True
            app.conversion_sources = conversion_sources
            for drop in (getattr(app, 'conversion_drop', None), getattr(ws, 'preview_drop', None)):
                if drop is not None and getattr(drop, 'callback', None) is not None:
                    drop.callback = conversion_sources
        self.freeze_dpi_change()
        # In-page choices that add, remove or move whole rows.
        art = getattr(app, 'conversion_pixel_art', None)
        for widget in (getattr(app, 'combo_c_kategori', None), getattr(app, 'combo_c_hedef_fmt', None),
                       getattr(getattr(app, 'conversion_resize', None), 'preset', None),
                       getattr(getattr(app, 'codec_options', None), 'enable_check', None),
                       getattr(art, 'effect', None), getattr(art, 'puzzle_box', None),
                       getattr(app, 'library_toggle', None), *getattr(self, 'chips', {}).values()):
            self.freeze_command(widget)
        # Other layers (modern_repaint) set these commands later; re-wrap
        # whenever the command is not ours.
        button = getattr(ws, 'advanced_button', None)
        if button is not None and getattr(button, '_command', None) is not getattr(button, '_scs_frozen', None):
            button._scs_frozen = lambda: self.frozen(lambda: ws.toggle_advanced(), min_s=self.QUICK_MIN_S)
            button.configure(command=button._scs_frozen)
        for index, button in enumerate(getattr(self.panel, 'tab_buttons', ())):
            if getattr(button, '_command', None) is not getattr(button, '_scs_frozen', None):
                button._scs_frozen = lambda cut=bool(index): self.frozen(
                    lambda: self.panel.switch_mode(cut), min_s=self.QUICK_MIN_S)
                button.configure(command=button._scs_frozen)

    def freeze_command(self, widget):
        # Localized menus keep the caller's command behind their own translator.
        command = getattr(widget, '_source_command', None) or getattr(widget, '_command', None)
        if command is None or getattr(command, '_scs_frozen', False):
            return

        def run(*values):
            return self.frozen(lambda: command(*values), min_s=self.QUICK_MIN_S)
        run._scs_frozen = True
        widget.configure(command=run)

    def freeze_dpi_change(self):
        """Moving to a monitor with another scaling: rescale under a picture.

        CustomTkinter dims the window to 15 % while it rescales every widget,
        then sets it back to 1.0, which on Windows drops the layered style and
        shows a black frame (filmed: 34-45 frames over 2-5 s, 9 black). For
        this window the rescale now runs under the still picture instead.
        """
        try:
            from customtkinter.windows.widgets.scaling.scaling_tracker import ScalingTracker
        except ImportError:
            return
        if getattr(ScalingTracker, '_scs_frozen', False):
            return
        ScalingTracker._scs_frozen = True
        polish = self
        original = ScalingTracker.check_dpi_scaling.__func__

        def check_dpi_scaling(cls):
            app = polish.app
            try:
                changed = (app in cls.window_dpi_scaling_dict and app.winfo_exists() and app.state() != 'iconic'
                           and cls.get_window_dpi_scaling(app) != cls.window_dpi_scaling_dict[app])
            except Exception:
                changed = False
            if changed:
                def rescale():
                    cls.window_dpi_scaling_dict[app] = cls.get_window_dpi_scaling(app)
                    app.block_update_dimensions_event()
                    try:
                        cls.update_scaling_callbacks_for_window(app)
                    finally:
                        app.unblock_update_dimensions_event()
                polish.frozen(rescale, area='window')
            return original(cls)  # other windows, and the next check
        ScalingTracker.check_dpi_scaling = classmethod(check_dpi_scaling)

    def freeze_source_card(self):
        """Download page: the link's title card appears/disappears under a picture.

        It opens by itself when the link resolves and pushes the whole page
        down; filmed as 4-7 half-moved frames. Only a change of its visibility
        is frozen (its text updates are small and stay direct).
        """
        panel = self.panel
        if getattr(panel, '_scs_card_frozen', False) or not hasattr(panel, 'show_card'):
            return
        panel._scs_card_frozen = True
        self.freeze_link_results()
        show, hide = panel.show_card, panel.hide_card

        def shown():
            card = getattr(panel, 'card', None)
            try:
                return bool(card is not None and card.winfo_manager())
            except tk.TclError:
                return False

        def wanted():
            """What show_card() will decide: True, False, or None (no change)."""
            try:
                value = panel.url.get().strip()
                if not panel.revealed or not value:
                    return False
                done = panel.metadata is not None and panel.inspected == value
                quick = panel.quick.result if panel.quick and panel.quick.link == value and panel.quick.done.is_set() else None
                title = (panel.metadata or {}).get('title') if done else (quick or {}).get('title')
            except Exception:
                return None
            if not title:
                return False if done else None
            return True

        def show_card():
            want = wanted()
            if want is not None and want != shown():
                return self.frozen(show, min_s=self.QUICK_MIN_S)
            return show()

        def hide_card():
            if shown():
                return self.frozen(hide, min_s=self.QUICK_MIN_S)
            return hide()
        panel.show_card, panel.hide_card = show_card, hide_card

    def freeze_link_results(self):
        """A resolved link brings its formats, the player and the card at once."""
        panel = self.panel
        poll = getattr(panel, 'poll', None)
        if poll is None:
            return

        def one_step():
            """Does this turn of poll() rebuild the page?"""
            if self.ws.tab != 'indir' or self.switching:
                return False
            value = panel.url.get().strip()
            if value != panel.last:
                return bool(panel.metadata or bool(value) != bool(panel.last))
            if not panel.revealed or panel.operation != 'inspect':
                return False
            quick, card = panel.quick, panel.card
            if (quick and quick.link == value and quick.done.is_set() and (quick.result or {}).get('title')
                    and not (card is not None and card.winfo_manager())):
                return True     # the title card; the formats may be ready right behind it
            return bool(panel.session and panel.session.done.is_set())

        def frozen_poll():
            try:
                wanted = not panel.closed and one_step()
            except Exception:
                wanted = False
            if not wanted:
                return poll()

            def complete():
                poll()
                # Its next turns: duration on the card, the size line.
                if panel.revealed:
                    panel.show_card()
                panel.size_refresh()
            return self.frozen(complete)
        panel.poll = frozen_poll

    def settle_once(self):
        """One full cosmetic pass (also run by window_reveal before showing)."""
        self.freeze_controls()
        self.freeze_source_card()
        skip = getattr(self, 'skip', set())
        for name in ('style_buttons', 'round_fields', 'icons', 'sync_tabs', 'sync_footer',
                     'sync_transport', 'sync_chips', 'sync_resize_caption', 'sync_preview_aspect',
                     'sync_source_aspect', 'hide_empty_labels', 'rail_tooltips',
                     'sync_texts', 'sync_theme_caption'):
            if name in skip:
                continue
            if name in ('sync_tabs',) and 'tabs' in skip:
                continue
            if name == 'sync_footer' and 'footer' in skip:
                continue
            if name == 'sync_transport' and 'transport' in skip:
                continue
            if name == 'sync_chips' and 'format_chips' in skip:
                continue
            if name == 'sync_preview_aspect' and 'aspect_frames' in skip:
                continue
            getattr(self, name)()
        for name in ('wave2', 'wave3'):
            wave = getattr(self, name, None)
            if wave is not None and name not in skip:
                wave.tick()

    def tick(self):
        try:
            if not self.app.winfo_exists():
                return
            self.settle_once()
        except tk.TclError:
            try:
                if not self.app.winfo_exists():
                    return
            except tk.TclError:
                return
        self.app.after(300, self.tick)


def install(app):
    # SCS_UI_POLISH=0 restores the pre-polish interface (rollback / comparison).
    if os.environ.get('SCS_UI_POLISH', '1').strip() == '0':
        return None
    if getattr(app, 'ui_polish', None) is None:
        app.ui_polish = Polish(app)
    return app.ui_polish
