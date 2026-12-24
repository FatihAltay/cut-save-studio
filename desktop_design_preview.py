"""Product workspace presentation. Existing widgets and media pipelines stay alive.

The historical module name is retained for compatibility with review scripts.
Both normal executable startup and the former preview alias install this layer.
"""
from pathlib import Path
import tkinter as tk
import localized_widgets as ctk
import ui_theme as brand
from localization import RawText
from ui_tooltip import Tooltip
from desktop_design_copy import install_catalogs


def label(parent, text, size=14, muted=False, **pack):
    widget = ctk.CTkLabel(parent, text=text, anchor='w', justify='left',
        font=ctk.CTkFont(size=size, weight='bold' if size >= 18 else 'normal'),
        text_color=brand.TEXT_SECONDARY if muted else brand.TEXT_PRIMARY)
    widget.pack(fill='x', **pack)
    return widget


def accessible(button):
    canvas = button._canvas
    canvas.configure(takefocus=1)
    canvas.bind('<Return>', lambda event: button.invoke())
    canvas.bind('<space>', lambda event: button.invoke())
    def focus(on):
        gap=getattr(button,'_workspace_gap',brand.SURFACE)
        selected=getattr(button,'_workspace_selected',False)
        canvas.configure(highlightthickness=2 if on else 0,highlightbackground=gap,highlightcolor=getattr(button,'_workspace_focus',brand.FOCUS))
        button.configure(border_width=2 if on else 1 if selected else 0,border_color=getattr(button,'_workspace_selection_border',gap) if selected else gap)
    canvas.bind('<FocusIn>', lambda event: focus(True))
    canvas.bind('<FocusOut>', lambda event: focus(False))


class Workspace:
    def __init__(self, app):
        self.app = app
        install_catalogs()
        app.btn_donustur_baslat.refresh_language()
        self.tab = 'home'
        self.expanded = False
        self.image_path = None
        self.home = ctk.CTkFrame(app, fg_color=brand.BACKGROUND, corner_radius=0)
        self.home._workspace_surface='canvas'
        self.build_home()
        self.build_navigation()
        self.build_conversion()
        from desktop_execution_footer import ExecutionFooter
        self.execution_footer=ExecutionFooter(self)
        from desktop_theme_control import install_theme_button
        install_theme_button(app)
        from desktop_workspace_type import WorkspaceType
        self.typography=WorkspaceType(self)
        self.build_download_selection()
        from desktop_download_copy import install as install_download_copy
        install_download_copy(self)
        from desktop_workspace_interactions import install as install_interactions
        install_interactions(self)
        from desktop_workspace_colors import WorkspaceColors
        self.colors=WorkspaceColors(self)
        original_theme=app.apply_theme
        def theme(value,initial=False):
            original_theme(value,initial=initial)
            # Once: the theme is final here. A second forced pass 350 ms later
            # repainted the whole window (1-1.6 s) and made a scrolled page jump.
            self.colors.apply(force=True)
        app.apply_theme=theme
        self.colors.apply()
        self.typography.apply()
        original = app.sekme_degistir
        def switch(tab):
            if tab == "edit": tab = "convert"
            if self.tab == 'convert':
                # Untouched until the next visit: nothing to lay out again then.
                stray=any(w.winfo_manager() for w in self.engine_actions)
                self._conversion_laid=None if stray else self.conversion_state()
            self.home.grid_remove()
            self.execution_footer.pack_forget()
            original(tab)
            if tab == 'home':
                app.paned.grid_remove()
                self.home.grid(row=0, column=1, sticky='nsew')
            if tab in ('convert','indir'):
                # Archive stays available through its explicit navigation control.
                if str(app.sag_frame) in tuple(map(str, app.paned.panes())): app.paned.forget(app.sag_frame)
                app.library_visible = False
            if tab == 'convert':
                # Re-packing ~60 controls on every visit cost most of the switch.
                if self.conversion_state()!=getattr(self,'_conversion_laid',None):self.layout_conversion()
                self.execution_footer.show()
            self.tab = tab
            app.refresh_navigation()
        app.sekme_degistir = switch
        for name in ('converter_kategori_degisti', 'converter_format_degisti'):
            callback = getattr(app, name)
            def changed(value, callback=callback):
                # Legacy category layout uses this progress widget as a pack
                # insertion anchor. Restore it for that synchronous transaction.
                app.c_prog_bar.pack(in_=app.panel_convert,fill='x')
                callback(value)
                self.layout_conversion()
            setattr(app, name, changed)
        app.combo_c_kategori.configure(command=app.converter_kategori_degisti)
        app.combo_c_hedef_fmt.configure(command=app.converter_format_degisti)
        change_language=app.change_language
        def change(value):
            change_language(value)
            self.localize()
        app.change_language=change
        app.language_menu.callback=change
        self.localize()
        # Late bind: both the native drop backend and file picker retain their
        # validated source handler. The preview observes, never replaces it.
        app.after(450, self.refresh_source)
        # The first page opens here at the latest; desktop_app opens it right
        # after construction, so Convert is not laid out and mapped first.
        def open_first_page():
            if not self.first_page_open:
                self.first_page_open = True
                switch('indir')
        self.first_page_open = False
        self.open_first_page = open_first_page
        app.after(150, open_first_page)

    def localize(self):
        import localization as loc
        if hasattr(self,'execution_footer'):
            from desktop_download_copy import refresh
            refresh(self)
            self.execution_footer.sync()
        rtl=loc.language in ('ar','ug')
        def align(widget):
            if isinstance(widget,ctk.CTkLabel):
                widget.configure(anchor='e' if rtl else 'w',justify='right' if rtl else 'left')
            for child in widget.winfo_children():align(child)
        align(self.home)
        for widget in (self.heading,self.subheading,self.basic):align(widget)
        self.resize(type('Size',(),{'width':max(1,self.columns.winfo_width())})())
        if hasattr(self,'typography'):self.typography.passes.clear();self.typography.apply()
        if hasattr(self,'colors'):
            self.colors.passes.clear()
            from desktop_download_copy import fit_controls
            fit_controls(self)

    def build_download_selection(self):
        panel=self.app.public_url_panel
        markers=[]
        group=panel.tab_buttons[0].master
        group._workspace_surface='panel'
        group.configure(corner_radius=8)
        # CTk caches pack() arguments for DPI changes; pack_configure alone
        # would restore the old fill='x' when scaling changes.
        group.pack(fill='none',anchor='center',pady=(0,20))
        group.grid_columnconfigure((0,1),weight=0,uniform='download_modes')
        for button in panel.tab_buttons:
            button.configure(height=40,width=180,corner_radius=6)
            button.grid_configure(padx=4,pady=4)
            accessible(button)
            button._canvas.bind('<Left>',lambda e:panel.switch_mode(False))
            button._canvas.bind('<Right>',lambda e:panel.switch_mode(True))
        original=panel.switch_mode
        def choose(cut):
            original(cut)
            for index,button in enumerate(panel.tab_buttons):
                button._workspace_selected=index==int(cut)
                button.configure(border_width=1 if index==int(cut) else 0)
            if hasattr(self,'colors'):self.colors.apply()
        panel.switch_mode=choose
        self.download_markers=markers
        choose(panel.cut_mode)

    def build_navigation(self):
        # User-approved beta7 rail: appearance, dimensions, order and original
        # controls stay untouched. Hide only the new home when opening a service.
        app=self.app
        self.nav={'indir':app.btn_nav_indir,'convert':app.btn_nav_convert,
                  **app.service_buttons}
        for key,button in app.service_buttons.items():
            original=button.cget('command')
            def service(original=original):
                self.home.grid_remove()
                original()
                app.refresh_navigation()
            button.configure(command=service)

    def build_home(self):
        body=ctk.CTkFrame(self.home,fg_color='transparent')
        body.pack(fill='both',expand=True,padx=32,pady=24)
        label(body,'Çalışma masası',26,pady=(0,6))
        label(body,'Video · Audio · Photo',muted=True,pady=(0,30))
        stage=ctk.CTkFrame(body,fg_color=brand.SURFACE,corner_radius=12)
        stage._workspace_surface='panel'
        stage.pack(fill='x')
        label(stage,'Dosya seç',22,padx=28,pady=(28,8))
        label(stage,'MP4 · MOV · MKV · WAV · PNG · JPEG',muted=True,padx=28,pady=(0,22))
        actions=ctk.CTkFrame(stage,fg_color='transparent');actions.pack(fill='x',padx=28,pady=(0,28))
        def choose():
            self.app.sekme_degistir('convert');self.app.donusturulecek_dosya_sec()
        primary=ctk.CTkButton(actions,text='Dosya seç',command=choose,width=250,**brand.primary_style())
        self.primary_action=primary
        primary.pack(side='left',padx=(0,12));accessible(primary)
        label(body,'Araçlar',18,pady=(30,12))
        for title,detail,key in (
            ('Bağlantıdan indir','HTTP / HTTPS','indir'),
            ('Dosya dönüştür','MP4 · MOV · WAV · PNG · PDF','convert')):
            row=ctk.CTkFrame(body,fg_color='transparent');row.pack(fill='x',pady=3)
            button=ctk.CTkButton(row,text=title,anchor='w',width=225,height=52,
                fg_color='transparent',hover_color=brand.SURFACE,text_color=brand.TEXT_PRIMARY,
                font=ctk.CTkFont(size=15,weight='bold'),command=lambda key=key:self.app.sekme_degistir(key))
            button.pack(side='left');accessible(button)
            ctk.CTkLabel(row,text=detail,anchor='w',text_color=brand.TEXT_SECONDARY).pack(side='left',padx=20)
        footer=ctk.CTkFrame(body,fg_color='transparent');footer.pack(side='bottom',fill='x',pady=(28,0))
        label(footer,'Yerel çalışma alanı',14)
        label(footer,'Cut Save Studio',muted=True)

    def build_conversion(self):
        app=self.app;panel=app.panel_convert
        self.original_children=[w for w in panel.winfo_children() if w.winfo_manager()=='pack']
        for w in self.original_children:w.pack_forget()
        # With the fixed left column (modern_split_scroll), the heading lives at
        # its top too, so nothing on the left moves while the settings scroll;
        # an empty strip of the same height keeps its place in the page.
        left=getattr(app,'convert_left',None)
        top,edge=panel,24
        if left is not None:
            self.header_box=ctk.CTkFrame(left,fg_color='transparent',corner_radius=0)
            self.header_box.pack(fill='x')
            self.header_spacer=tk.Frame(panel,width=1,height=1,bd=0,highlightthickness=0)
            self.header_spacer.pack(fill='x')
            top,edge=self.header_box,0
        self.home_link=ctk.CTkButton(top,text='Başlangıç',width=110,height=30,fg_color='transparent',text_color=brand.TEXT_SECONDARY,command=lambda:app.sekme_degistir('home'))
        self.home_link.pack(anchor='e',padx=edge,pady=(0,0));accessible(self.home_link)
        self.heading=label(top,'Dosya dönüştür',26,padx=edge,pady=(4,4))
        self.subheading=label(top,'Video · Audio · Photo',muted=True,padx=edge,pady=(0,16))
        self.columns=ctk.CTkFrame(panel,fg_color='transparent')
        self.columns.pack(fill='both',expand=True,padx=24,pady=(0,24))
        self.columns.grid_columnconfigure(0,weight=5,uniform='columns')
        self.columns.grid_columnconfigure(1,weight=4,uniform='columns')
        # Left column: a frame outside the scrolled page when StudioPro made one
        # (modern_split_scroll places it over an empty slot in this grid).
        left=getattr(app,'convert_left',None)
        if left is not None:
            self.source=left
            self.source_slot=tk.Frame(self.columns,width=1,height=1,bd=0,highlightthickness=0)
            gap=int(round(20*self.columns._get_widget_scaling()))
            self.source_slot.grid(row=0,column=0,sticky='new',padx=(0,gap))
        else:
            self.source=ctk.CTkFrame(self.columns,fg_color='transparent',corner_radius=0)
            self.source_slot=self.source
            self.source.grid(row=0,column=0,sticky='new',padx=(0,20))
        self.output=ctk.CTkFrame(self.columns,fg_color=brand.SURFACE,corner_radius=12)
        self.source._workspace_surface='canvas'
        self.output._workspace_surface='panel'
        self.output.grid(row=0,column=1,sticky='new')
        label(self.source,'Kaynak',18,padx=0,pady=(16,12))
        self.preview=ctk.CTkLabel(self.source,text='Dosyayı buraya sürükleyin',
            height=280,fg_color=brand.BACKGROUND,corner_radius=8,text_color=brand.TEXT_SECONDARY)
        self.preview._workspace_surface='media'
        self.preview.pack(fill='x',padx=0,pady=(0,12))
        label(self.output,'Çıktı ayarları',18,padx=20,pady=(18,12))
        self.decisions=ctk.CTkFrame(self.output,fg_color='transparent',corner_radius=0)
        self.decisions.pack(fill='x',padx=8)
        self.basic=ctk.CTkFrame(self.decisions,fg_color='transparent');self.basic.pack(fill='x')
        self.advanced_button=ctk.CTkButton(self.decisions,text='Gelişmiş ayarlar  +',anchor='w',height=40,
            fg_color=brand.SURFACE_RAISED,text_color=brand.TEXT_PRIMARY,command=self.toggle_advanced)
        self.advanced_button.pack(fill='x',padx=16,pady=(12,16));accessible(self.advanced_button)
        self.advanced=ctk.CTkFrame(self.decisions,fg_color='transparent')
        self.essentials=ctk.CTkFrame(self.decisions,fg_color='transparent')
        self.essentials.pack(fill='x',before=self.advanced_button)
        self.actions=ctk.CTkFrame(self.output,fg_color='transparent')
        self.actions.pack(fill='x',padx=24,pady=(8,16))
        self.separator=ctk.CTkFrame(self.actions,height=1,corner_radius=0,fg_color=brand.SEPARATION)
        self.separator._workspace_surface='divider'
        self.separator.pack(fill='x',pady=(0,16))
        self.source_widgets=[app.frame_dosya_secim]
        self.action_widgets=[app.frame_c_klasor]
        self.engine_actions=[app.btn_donustur_baslat,app.c_prog_bar,app.f_c_status,app.btn_donustur_iptal]
        app.btn_donustur_baslat.configure(width=260,height=44)
        app.lbl_secilen_dosya_adi.configure(wraplength=380)
        app.native_size_summary.configure(wraplength=380)
        app.conversion_source_settings.note.configure(wraplength=380)
        app.frame_dosya_secim.configure(fg_color='transparent')
        app.frame_c_klasor.configure(fg_color='transparent')
        # Stack destination name under its action so long localized labels fit.
        for child in app.frame_c_klasor.winfo_children():
            child.pack_forget();child.pack(fill='x',anchor='w',pady=(0,4))
        for child in app.frame_dosya_secim.winfo_children():
            # Only the chooser itself is renamed; the batch queue button keeps its label.
            if isinstance(child,ctk.CTkButton) and child is not getattr(app,'batch_convert_button',None):child.configure(text='Dosya seç')
            elif child is not app.lbl_secilen_dosya_adi and isinstance(child,ctk.CTkLabel):child.pack_forget()
        # Ellipsis measures the available column, never its own previous text
        # request (which otherwise shrinks again at every periodic refresh).
        app.lbl_secilen_dosya_adi.pack_configure(fill='x')
        self.path_help=Tooltip(app.lbl_secilen_dosya_adi,lambda:RawText(app.secili_donusturulecek_dosya) if app.secili_donusturulecek_dosya else 'Dosya seç')
        self.resize_packs={child:child.pack_info() for child in app.conversion_resize.winfo_children() if child.winfo_manager()=='pack'}
        self.image_packs={child:child.pack_info() for child in app.image_options_frame.winfo_children() if child.winfo_manager()=='pack'}
        original_preset=app.conversion_resize.preset.cget('command')
        def preset(value):
            original_preset(value)
            if value=='Özel':self.expanded=True
            self.layout_conversion()
        app.conversion_resize.preset.configure(command=preset)
        from native_drop import attach
        self.preview_drop=attach(self.source,app.conversion_sources,app.lbl_c_durum)
        self.columns.bind('<Configure>',self.resize,add='+')
        self.layout_conversion()

    def conversion_state(self):
        """What layout_conversion() depends on and what it left packed."""
        app=self.app
        packed=tuple(str(self.app.tk.call('pack','slaves',host._w)) for host in
            (app.panel_convert,self.basic,self.source,self.actions,self.advanced,self.essentials,self.decisions,
             app.conversion_resize,app.image_options_frame))
        return (app.combo_c_kategori.get(),self.expanded,bool(str(app.convert_help.cget('text')).strip()),brand.SURFACE,packed)

    def layout_conversion(self):
        app=self.app
        # Unlabelled legacy title/slogan are replaced by the workspace heading.
        basics=[app.combo_c_kategori,app.combo_c_hedef_fmt,app.convert_help]
        labels=[]
        for w in self.original_children:
            text=getattr(w,'_source_text',{}).get('text','')
            if text in ('DÖNÜŞTÜRÜLECEK KATEGORİ','HEDEF FORMAT'):labels.append(w)
        ordered=[]
        for index,widget in enumerate(basics):
            if index<len(labels):ordered.append(labels[index])
            ordered.append(widget)
        for w in ordered:
            w.pack_forget();w.pack(in_=self.basic,fill='x',padx=24,pady=(0,8));w.configure(bg_color=brand.SURFACE);w.lift()
            if isinstance(w,ctk.CTkLabel):w.configure(anchor='w',justify='left')
        if not str(app.convert_help.cget('text')).strip():app.convert_help.pack_forget()
        for w in self.source_widgets:
            w.pack_forget();w.pack(in_=self.source,fill='x',padx=0,pady=(0,12));w.configure(bg_color=brand.BACKGROUND);w.lift()
            def surface(widget):
                if isinstance(widget,(ctk.CTkFrame,ctk.CTkLabel,ctk.CTkButton)):
                    widget.configure(bg_color=brand.SURFACE)
                for child in widget.winfo_children():surface(child)
            surface(w)
        for w in self.action_widgets:
            w.pack_forget();w.pack(in_=self.actions,fill='x',pady=(0,8));w.lift()
        for widget in self.engine_actions:widget.pack_forget()
        skip=set(self.source_widgets+self.action_widgets+self.engine_actions+ordered)
        for w in self.original_children:
            if w in skip:continue
            text=getattr(w,'_source_text',{}).get('text','')
            if text in (brand.PRODUCT_NAME,brand.BRAND_SLOGAN):continue
            w.pack_forget();w.pack(in_=self.advanced,fill='x',padx=16,pady=6);w.lift()
            surface(w)
            if isinstance(w,ctk.CTkLabel):w.configure(height=1,wraplength=380,anchor='w')
        # Dynamic controls retain category visibility and every stored value.
        kat=app.combo_c_kategori.get()
        for w,show in ((app.codec_options,kat=='Video Dönüştür'),
                       (app.frame_sikistirma_box,kat in ('Video Dönüştür','Ses Dönüştür','Videoyu Sese Dönüştür')),
                       (app.image_options_frame,kat=='Görsel Formatı Değiştir'),
                       (app.conversion_resize,kat in ('Video Dönüştür','Görsel Formatı Değiştir'))):
            w.pack_forget()
            if show:
                host=self.essentials if w in (app.conversion_resize,app.image_options_frame) else self.advanced
                w.pack(in_=host,fill='x',padx=16,pady=6);w.lift();surface(w)
        self.advanced.pack(fill='x',pady=(0,16)) if self.expanded else self.advanced.pack_forget()
        # Keep common output decisions visible; the same original widgets reveal
        # their detailed controls without moving descendants outside their parent.
        for widgets,compact in self.compact_groups():
            first=True
            for child,options in widgets.items():
                child.pack_forget()
                if self.expanded or child in compact or first:
                    child.pack(**options)
                first=False
        self.advanced_button.configure(text='Gelişmiş ayarlar  −' if self.expanded else 'Gelişmiş ayarlar  +')
        for button in (app.btn_donustur_baslat,app.btn_donustur_iptal):accessible(button)

    def toggle_advanced(self):
        # Only what the section adds or removes: repacking the whole column
        # unmapped and repainted ~100 controls that did not change.
        self.expanded=not self.expanded
        if self.expanded:self.advanced.pack(fill='x',pady=(0,16))
        else:self.advanced.pack_forget()
        for widgets,compact in self.compact_groups():
            previous=None
            for index,(child,options) in enumerate(widgets.items()):
                shown=self.expanded or child in compact or index==0
                managed=child.winfo_manager()=='pack'
                if shown and not managed:
                    place=dict(options)
                    if previous is not None:place['after']=previous
                    child.pack(**place)
                    if previous is not None:child._last_geometry_manager_call['kwargs'].pop('after',None)
                elif managed and not shown:child.pack_forget()
                if shown:previous=child
        self.advanced_button.configure(text='Gelişmiş ayarlar  −' if self.expanded else 'Gelişmiş ayarlar  +')

    def compact_groups(self):
        app=self.app;resize=app.conversion_resize
        return ((self.resize_packs,{resize.preset,resize.info}),(self.image_packs,{app.image_quality,app.image_lossless}))

    def resize(self,event):
        import localization as loc
        rtl=loc.language in ('ar','ug')
        logical=event.width/self.columns._get_widget_scaling()
        previous=getattr(self,'_layout_wide',logical>=800)
        wide=logical>=760 if previous else logical>=820
        key=(wide,rtl,round(logical/4))
        if getattr(self,'_layout_key',None)==key:return
        self._layout_key=key;self._layout_wide=wide
        gap=int(round(20*self.columns._get_widget_scaling())) if self.source_slot is not self.source else 20
        self.source_slot.grid_configure(row=0,column=1 if rtl and wide else 0,columnspan=1 if wide else 2,padx=((gap,0) if rtl else (0,gap)) if wide else 0)
        self.output.grid_configure(row=0 if wide else 1,column=(0 if rtl else 1) if wide else 0,columnspan=1 if wide else 2,pady=0 if wide else (20,0))
        width=max(240,int(event.width/(2 if wide else 1)/self.columns._get_widget_scaling())-60)
        for w in (self.app.lbl_secilen_dosya_adi,self.app.native_size_summary,self.app.conversion_source_settings.note):w.configure(wraplength=width)

    def refresh_source(self):
        self.refresh_once()
        self.app.after(450,self.refresh_source)

    def refresh_once(self):
        self.execution_footer.sync()
        self.colors.apply()
        self.typography.apply()
        from desktop_download_copy import fit_controls
        fit_controls(self)
        path=self.app.secili_donusturulecek_dosya
        if path!=self.image_path:
            # CTk configures text before swapping its native image; retain the
            # previous Tcl image until that swap is finished on rapid selection.
            previous_photo=getattr(self,'photo',None)
            self.image_path=path
            self.preview.configure(image=None,text=RawText(Path(path).name) if path else 'Dosyayı buraya sürükleyin',wraplength=360)
            if path and Path(path).suffix.lower() in ('.png','.jpg','.jpeg','.webp','.bmp','.tiff'):
                try:
                    from PIL import Image,ImageOps
                    with Image.open(path) as source:
                        im=ImageOps.exif_transpose(source).convert('RGB');im.thumbnail((390,164))
                    self.photo=ctk.CTkImage(light_image=im,dark_image=im,size=im.size)
                    self.preview.configure(image=self.photo,text='')
                except (OSError,ValueError):pass
            if getattr(self,'photo',None) is previous_photo and previous_photo is not None:
                # No picture of the new file: CTkLabel keeps showing the old one.
                self.photo=None;self.preview._label.configure(image='')
        if path:
            widget=self.app.lbl_secilen_dosya_adi
            name=self.typography.ellipsis(Path(path).name,max(80,widget.winfo_width()-16),widget.cget('font'))
            if widget.cget('text')!=name:widget.configure(text=RawText(name))


def install(app):
    if hasattr(app, 'design_workspace'):
        return app.design_workspace
    app.design_workspace=Workspace(app)
    # The Convert left column is outside the page and only shows once placed:
    # every path that builds this layout places it (not only desktop_app).
    from modern_split_scroll import install as install_split_scroll
    install_split_scroll(app)
    from desktop_ui_polish import install as install_polish
    install_polish(app)
    return app.design_workspace
