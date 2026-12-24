"""Modern layout of existing controls; no alternate media pipeline."""
import tkinter as tk
import localized_widgets as ctk
import ui_theme as brand
from localization import Message, RawText
from settings_store import read_settings,save_settings
from ui_tooltip import Tooltip

def media_changed(app,value=None):
    kind=app.combo_tur.get() if value is None else value
    video=kind=='Video (Görüntü + Ses)';photo=kind=='Sadece Fotoğraf'
    for widget in (app.download_resolution_label,app.combo_coz):
        if video:widget.grid();widget.lift()
        else:widget.grid_remove()
    app.download_resolution_help.pack_forget()
    for widget in (app.fmt_row,app.frame_timeline_box,app.frame_norm_wrap,app.download_codecs):widget.pack_forget()
    app.v_wrap.pack_forget();app.a_wrap.pack_forget()
    if hasattr(app,'modern_working_area'):
        app.modern_working_area.media(video,photo)
        if not photo:
            if video:app.v_wrap.pack(side='left',fill='x',expand=True,padx=(0,4))
            app.a_wrap.pack(side='right',fill='x',expand=True,padx=(4,0))
        return
    if not photo:
        app.fmt_row.pack(before=app.frame_klasor,fill='x',padx=20,pady=(0,6))
        app.frame_timeline_box.pack(after=app.fmt_row,fill='x',padx=20,pady=(4,8))
        app.frame_norm_wrap.pack(after=app.frame_timeline_box,fill='x',padx=20,pady=(2,8))
        if video:
            app.download_resolution_help.pack(before=app.fmt_row,fill='x',padx=20,pady=(0,6))
            app.v_wrap.pack(side='left',fill='x',expand=True,padx=(0,4))
            app.download_codecs.pack(after=app.frame_norm_wrap,fill='x',padx=20,pady=4)
        app.a_wrap.pack(side='right',fill='x',expand=True,padx=(4,0))

class CutDisclosure:
    def __init__(self,app):
        self.app=app;self.open=False;self.ready=False
        box=app.frame_timeline_box
        children=list(box.winfo_children())
        self.body=[(w,w.pack_info()) for w in children[1:] if w.winfo_manager()=='pack']
        for w in children:
            if w.winfo_manager()=='pack':w.pack_forget()
        self.header=ctk.CTkButton(box,text='▸  Kesitler',anchor='w',fg_color='transparent',
            text_color=brand.TEXT_PRIMARY,height=38,command=self.toggle)
        self.header.pack(fill='x',padx=12,pady=(4,0))
        self.note=ctk.CTkLabel(box,text='Kesit seçmek için önce bağlantının süresi alınmalı.',
            text_color=brand.TEXT_SECONDARY,font=ctk.CTkFont(size=12),anchor='w',justify='left',wraplength=500)
        self.note.pack(fill='x',padx=16,pady=(0,10))
        app.btn_cut_ekle.configure(state='disabled')

    def toggle(self):
        self.open=not self.open;self.refresh()

    def refresh(self):
        self.header.configure(text=('▾  Kesitler' if self.open else '▸  Kesitler'))
        self.note.configure(text=Message('Seçili kesit: {0}',len(self.app.secili_kesitler)) if self.ready
            else 'Kesit seçmek için önce bağlantının süresi alınmalı.')
        for w,options in self.body:
            if self.open and self.ready:w.pack(**options)
            else:w.pack_forget()
        cards=self.app.f_kesitler_container
        if self.open and self.ready and self.app.secili_kesitler:
            cards.pack(fill='x',padx=12,pady=(2,6))
        else:cards.pack_forget()
        self.app.btn_cut_ekle.configure(state='normal' if self.ready else 'disabled')

def refresh_audio_summary(app):
    if not app.norm_switch.is_on:
        text=Message('Kapalı')
    else:
        mode=app.audio_method.get()
        value=(app.entry_lufs if mode=='LUFS' else app.entry_db).get()
        text=Message('{0} · {1} {2} · {3}: {4}',mode,value,
            'LUFS' if mode=='LUFS' else 'dB',Message('Clipping koruması'),
            Message('Etkin') if app.limiter_check.get() else Message('Kapalı'))
    app.modern_audio_summary.configure(text=text)

def compact_history_card(card,top,title,toggle,badge,preset,date,detail,path,bottom,action,arrow=None):
    """Keep existing actions reachable inside the narrow modern library."""
    card.configure(fg_color=brand.CARD_SURFACE)
    card.pack_configure(pady=6)
    top.pack_configure(pady=(12,4),padx=12)
    for widget in top.winfo_children():
        if widget.winfo_manager()=='pack':widget.pack_forget()
    top.grid_columnconfigure(1,weight=1)
    toggle.grid(row=0,column=0,padx=(0,8),sticky='nw')
    title.grid(row=0,column=1,columnspan=2,sticky='ew')
    title.configure(justify='left')
    badge.grid(row=1,column=1,columnspan=2,sticky='ew')
    badge.configure(anchor='w',justify='left')
    date.grid(row=2,column=1,columnspan=2,sticky='w')
    if preset:preset.grid(row=3,column=1,columnspan=2,sticky='w')
    if arrow:arrow.grid(row=1,column=0,sticky='w')
    detail.pack_configure(fill='x',expand=True,padx=0)
    detail.configure(justify='left')
    original=getattr(detail,'_source_text',{}).get('text')
    if isinstance(original,Message) and original.source=='Tür: {0} | Boyut: {1} | Süre: {2}':
        detail.configure(text=Message('Tür: {0} | Boyut: {1} | İşlem süresi: {2}',*original.values))
    path.pack_forget();path.pack(fill='x',padx=0)
    path.configure(justify='left')
    # Preserve the complete path in hover help and the existing Show File action.
    # Repeating it over six lines obscured the actual media information.
    full_path=str(path.cget('text'))
    from pathlib import PureWindowsPath
    if PureWindowsPath(full_path).is_absolute():
        name='…\\'+PureWindowsPath(full_path).parent.name
        path.configure(text=RawText(name),text_color=brand.TEXT_MUTED)
        path._full_path=full_path
        path._path_help=Tooltip(path,lambda:RawText(full_path))
    for label in date.winfo_children():
        label.configure(font=ctk.CTkFont(size=12),text_color=brand.TEXT_MUTED)
        label.pack_configure(side='left',padx=(4,0))
    if action:action.pack_forget();action.pack(anchor='e',pady=(4,0))
    last=[None]
    def resize(event):
        if event.width==last[0]:return
        last[0]=event.width
        title.configure(wraplength=max(110,event.width-76))
        badge.configure(wraplength=max(110,event.width-76))
        for label in (detail,path):label.configure(wraplength=max(150,event.width-24))
    card.bind('<Configure>',resize,add='+')

def install(app):
    app.modern_cuts=CutDisclosure(app)
    app.modern_audio_summary=ctk.CTkLabel(app.frame_norm_wrap,text='',anchor='w',
        text_color=brand.TEXT_SECONDARY,font=ctk.CTkFont(size=12),wraplength=500)
    app.modern_audio_summary.pack(after=app.btn_toggle_norm,fill='x',padx=16,pady=(0,6))
    app.limiter_check.configure(command=lambda:refresh_audio_summary(app))
    refresh_audio_summary(app)
    ctk.CTkLabel(app.f_norm_controls,text='AAC koruması kodlama payı bırakabilir; gain seçimi değişmez, son peak ölçülür.',
        font=ctk.CTkFont(size=12),text_color=brand.TEXT_SECONDARY,wraplength=420,justify='left').pack(after=app.limiter_check,anchor='w')
    # Native Tk permits managing sibling controls inside a child frame with in_.
    # Their Python owners and all option/selection callbacks remain unchanged.
    type_label=app.media_type_label
    basic=ctk.CTkFrame(app.panel_indir,fg_color='transparent',corner_radius=0)
    basic.pack(before=type_label,fill='x',padx=20,pady=(8,0))
    basic.grid_columnconfigure((0,1),weight=1,uniform='basic')
    for widget,row,column in ((type_label,0,0),(app.combo_tur,1,0),
        (app.download_resolution_label,0,1),(app.combo_coz,1,1)):
        widget.pack_forget();widget.grid(in_=basic,row=row,column=column,sticky='ew',padx=(0,8) if column==0 else (8,0),pady=(0,6))
        widget.lift()
    type_label.configure(anchor='w')
    app.download_resolution_label.configure(anchor='w')
    app.basic_options=basic
    # type_label was re-managed inside basic; it is no longer a sibling anchor.
    basic._last_geometry_manager_call['kwargs'].pop('before',None)
    # Basic choices precede optional cut/audio controls; all existing widgets and
    # their bindings remain alive when reordered or collapsed.
    app.frame_timeline_box.pack_configure(after=app.fmt_row)
    app.frame_norm_wrap.pack_configure(after=app.frame_timeline_box)
    app.download_codecs.pack_configure(after=app.frame_norm_wrap)
    app.entry_url.configure(height=48,corner_radius=brand.CONTROL_RADIUS,font=ctk.CTkFont(size=15))
    for widget in (app.combo_tur,app.combo_coz,app.combo_vfmt,app.combo_afmt,
                   app.combo_c_hedef_fmt,app.combo_c_kategori):
        widget.configure(height=38,corner_radius=brand.CONTROL_RADIUS,font=ctk.CTkFont(size=14))
    for widget in (app.entry_tsize,app.entry_tbitrate):widget.configure(height=36)
    app.frame_sikistirma_box.pack_configure(after=app.combo_c_hedef_fmt,pady=(4,12))
    app.lbl_secilen_dosya_adi.configure(anchor='w',justify='left',wraplength=650)
    app.frame_dosya_secim.configure(corner_radius=18)
    app.frame_dosya_secim.pack_configure(pady=(6,18))
    for control in app.frame_dosya_secim.winfo_children():
        if control is not app.lbl_secilen_dosya_adi:
            try:
                control.configure(height=44,anchor='w',font=ctk.CTkFont(size=15,weight='bold'))
                control.pack_configure(padx=16,pady=(12,4))
            except (ValueError,tk.TclError):pass
    app.lbl_secilen_dosya_adi.pack_configure(padx=16,pady=(0,16))
    app.btn_donustur_iptal.pack_configure(fill='none',anchor='w',padx=20)
    for widget in (app.btn_tumunu_baslat,app.btn_donustur_baslat):
        widget.pack_configure(fill='none',anchor='w',padx=20,pady=(12,16))
        widget.configure(width=320,height=46)
    app.download_resolution_help.configure(wraplength=650,anchor='w')
    app.download_codecs.note.configure(anchor='w')
    app.lbl_gecmis_baslik.configure(font=ctk.CTkFont(size=16))
    app.sag_frame.configure(fg_color=brand.SURFACE,corner_radius=0)
    app.paned.grid_configure(padx=(0,16),pady=(12,16))
    app.gecmis_listesi.configure(fg_color=brand.SURFACE,corner_radius=0)
    # CTkScrollableFrame is a native Frame inside a Canvas and a CTk shell.
    # Its inherited bg_color used to leave the separate dark rectangular well.
    app.gecmis_listesi.configure(bg_color=brand.SURFACE)
    app.gecmis_listesi._parent_frame.configure(bg_color=brand.SURFACE,fg_color=brand.SURFACE,corner_radius=0)
    app.gecmis_listesi._parent_canvas.configure(background=brand.SURFACE,highlightthickness=0)
    app.frame_gecmis_ust.configure(bg_color=brand.SURFACE,fg_color=brand.SURFACE,corner_radius=0)
    # CTkScrollableFrame.pack forwards to its shell, but inherited
    # pack_configure targets the INNER frame and detaches it from its canvas.
    app.gecmis_listesi._parent_frame.pack_configure(padx=10,pady=(0,8))
    app.lbl_gecmis_baslik.pack_configure(side='top',anchor='w',pady=(0,4))
    for control in app.frame_gecmis_ust.winfo_children():
        if isinstance(control,ctk.CTkButton):
            control.configure(fg_color='transparent',text_color=brand.TEXT_SECONDARY,anchor='w')
            control.pack_configure(side='top',anchor='w')
    app.paned.paneconfigure(app.orta_kapsayici,width=820,minsize=420,stretch='always')
    app.paned.paneconfigure(app.sag_frame,width=390,minsize=370,stretch='never')
    app.library_visible=True
    def toggle_library():
        if app.library_visible:app.paned.forget(app.sag_frame)
        else:app.paned.add(app.sag_frame,minsize=370,width=390,stretch='never')
        app.library_visible=not app.library_visible
        save_settings(app.settings_path,{'modern_library_visible':app.library_visible})
    app.library_toggle=ctk.CTkButton(app.nav_frame,text='▤',width=48,height=44,
        fg_color='transparent',text_color=brand.TEXT_SECONDARY,command=toggle_library)
    app.library_toggle.pack(side='bottom',pady=4)
    app.library_tooltip=Tooltip(app.library_toggle,lambda:'Kütüphane & Arşiv')
    from desktop_services_panel import install as install_services
    install_services(app)
    prefs=read_settings(app.settings_path)
    restored=False
    def restore(event=None):
        nonlocal restored
        if restored or app.paned.winfo_width()<100:return
        restored=True
        if not app.winfo_exists():return
        # The first page already closed the archive pane: no sash to place.
        if str(app.sag_frame) not in map(str,app.paned.panes()):return
        ratio=prefs.get('modern_workspace_ratio',.7)
        try:ratio=max(.50,min(.8,float(ratio)))
        except (TypeError,ValueError):ratio=.7
        app.paned.sash_place(0,int(app.paned.winfo_width()*ratio),0)
        if prefs.get('modern_library_visible') is False:toggle_library()
    app.paned.bind('<Configure>',restore,add='+')
    app.after_idle(restore)
    recent_widths=[]
    def wrap(event):
        # CTkLabel scales wraplength itself, so pass logical units.
        try:scale=float(app.panel_indir._get_widget_scaling())
        except Exception:scale=1.0
        width=max(220,int(event.width/scale)-48)
        # New wrap lengths change label heights, which can flip the panel width
        # between two values forever (window never appeared at 100% scaling).
        # A width seen in the last few passes is such a cycle: keep the current.
        if width in recent_widths:return
        recent_widths.append(width);del recent_widths[:-4]
        app.download_resolution_help.configure(wraplength=width)
        app.modern_cuts.note.configure(wraplength=width)
        app.label_altbaslik.configure(wraplength=width)
    app.panel_indir.bind('<Configure>',wrap,add='+')
    def remember(event):
        if app.library_visible:
            save_settings(app.settings_path,{'modern_workspace_ratio':app.paned.sash_coord(0)[0]/max(1,app.paned.winfo_width())})
    app.paned.bind('<ButtonRelease-1>',remember,add='+')
    # Paste reads the clipboard only on an explicit action.
    def paste():
        try:value=app.clipboard_get()
        except tk.TclError:return
        app.entry_url.delete(0,'end');app.entry_url.insert(0,value.strip());app.url_degisti_algila()
    app.paste_url=ctk.CTkButton(app.panel_indir,text='Bağlantıyı yapıştır',height=28,
        fg_color='transparent',text_color=brand.BRAND_BLUE,command=paste)
    app.paste_url.pack(after=app.entry_url,anchor='e',padx=20,pady=(0,8))
    source=ctk.CTkFrame(app.panel_indir,fg_color='transparent',corner_radius=0)
    source.pack(before=app.entry_url,fill='x',padx=20,pady=(6,18))
    app.entry_url.pack_forget();app.entry_url.pack(in_=source,fill='x',pady=(0,4));app.entry_url.lift()
    app.paste_url.pack_forget();app.paste_url.pack(in_=source,anchor='e',pady=(0,4));app.paste_url.lift()
    app.paste_url.configure(bg_color=brand.BACKGROUND)
    app.entry_url.configure(bg_color=brand.BACKGROUND)
    app.frame_dosya_secim.configure(fg_color='transparent',border_width=0)
    app.frame_sikistirma_box.configure(fg_color=brand.SURFACE,border_width=0,corner_radius=16)
    app.source_input_surface=source
    # Bound the real scroll content, retaining its controls and vertical scrolling.
    for panel in (app.panel_indir,app.panel_convert,app.gecmis_listesi):
        canvas=panel._parent_canvas
        def fit(event,panel=panel,canvas=canvas):
            width=max(1,event.width)
            canvas.itemconfigure(panel._create_window_id,width=width)
            canvas.coords(panel._create_window_id,max(0,(event.width-width)/2),0)
        canvas.bind('<Configure>',fit,add='+')
    from workspace_layout import WorkingArea
    app.modern_working_area=WorkingArea(app)
    from channel_panel import open_channel
    from channel_panel import COPY as channel_copy
    import localization as loc
    app.channel_button=ctk.CTkButton(app.modern_working_area.primary,text=RawText(channel_copy.get(loc.language,channel_copy['en'])['inspect']),command=lambda:open_channel(app))
    app.channel_button.pack(fill='x',pady=(0,12))
    media_changed(app)
    from modern_size_estimate import install as install_size_estimate
    install_size_estimate(app)
    from modern_resize import install as install_resize
    install_resize(app)
    from modern_pixel_art import install as install_pixel_art
    install_pixel_art(app)
    from modern_batch_convert import install as install_batch_convert
    install_batch_convert(app)
    from native_conversion_queue import install as install_conversion_queue
    install_conversion_queue(app)
    from modern_source_settings import install as install_source_settings
    install_source_settings(app)
    from native_drop import attach
    app.conversion_drop=attach(app.panel_convert,app.conversion_sources,app.lbl_c_durum)
    ctk.CTkLabel(app.frame_dosya_secim,text='Dosyayı buraya sürükleyebilirsiniz. / Drop a file here.').pack(padx=12,pady=4)
