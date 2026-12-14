"""Modern-only responsive working area using existing controls and callbacks."""
import localized_widgets as ctk
import ui_theme as brand


class WorkingArea:
    def __init__(self, app):
        self.app = app
        self.columns = ctk.CTkFrame(app.panel_indir, fg_color='transparent', corner_radius=0)
        self.columns.pack(before=app.source_input_surface, fill='x', padx=20, pady=(8,16))
        self.primary = ctk.CTkFrame(self.columns, fg_color='transparent', corner_radius=0)
        self.optional = ctk.CTkFrame(self.columns, fg_color='transparent', corner_radius=0)
        self.primary.grid(row=0,column=0,sticky='nsew',padx=(0,20))
        self.optional.grid(row=0,column=1,sticky='nsew')
        self.columns.grid_columnconfigure(0,weight=3,uniform='work')
        self.columns.grid_columnconfigure(1,weight=2,uniform='work')
        for widget in (app.source_input_surface,app.basic_options):
            widget.pack_forget();widget.pack(in_=self.primary,fill='x',pady=(0,16));widget.lift()
        # The old "before" sibling now lives inside this container. Replaying
        # that anchor on CTk scaling would pack the container into itself.
        self.columns._last_geometry_manager_call['kwargs'].pop('before',None)
        self.wide = None
        self.columns.bind('<Configure>',self.resize,add='+')
        self.form_padding=None
        app.orta_kapsayici.bind('<Configure>',self.limit_form_width,add='+')
        for panel in (app.panel_indir,app.panel_convert):
            panel._parent_frame.bind('<Map>',self.limit_form_width,add='+')
        app.label_baslik.configure(font=ctk.CTkFont(size=22,weight='bold'))
        for button in (app.btn_tumunu_baslat,app.btn_donustur_baslat):
            button.configure(font=ctk.CTkFont(family='Segoe UI',size=15,weight='normal'),height=44,width=290,corner_radius=10)
            button.pack_configure(fill='none',anchor='center')
        # in_= keeps the original Tk owner; raise externally owned children
        # after their new visual ancestor or the new frame masks the controls.
        for widget in (app.entry_url,app.paste_url,*app.basic_options.grid_slaves()):
            widget.lift()

    def limit_form_width(self,event):
        # ScrollableFrame delegates pack to its existing outer frame. No new plane.
        scale=self.columns._get_widget_scaling()
        padding=max(0,round((self.app.orta_kapsayici.winfo_width()/scale-1160)/2))
        self.form_padding=padding
        for panel in (self.app.panel_indir,self.app.panel_convert):
            shell=panel._parent_frame
            if shell.winfo_manager()=='pack' and str(shell.pack_info()['padx'])!=str(padding):shell.pack_configure(padx=padding)

    def resize(self,event):
        wide = event.width >= 1000
        if wide == self.wide:return
        self.wide=wide
        self.primary.grid_configure(padx=(0,24) if wide else 0)
        self.optional.grid_configure(row=0 if wide else 1,column=1 if wide else 0,pady=0 if wide else (16,0))
        self.columns.grid_columnconfigure(1,weight=2 if wide else 0,minsize=0)
        self.columns.grid_columnconfigure(0,weight=3 if wide else 1)
        self.primary.grid_configure(columnspan=1 if wide else 2)
        self.optional.grid_configure(columnspan=1 if wide else 2)

    def media(self,video,photo):
        app=self.app
        for widget in (app.download_resolution_help,app.fmt_row,app.frame_timeline_box,app.frame_norm_wrap,app.download_codecs):
            widget.pack_forget()
        if video:
            app.download_resolution_help.pack(in_=self.primary,fill='x',pady=(0,12));app.download_resolution_help.lift()
        if not photo:
            app.fmt_row.pack(in_=self.primary,fill='x',pady=(0,8));app.fmt_row.lift()
            for widget in (app.frame_timeline_box,app.frame_norm_wrap):
                widget.pack(in_=self.optional,fill='x',pady=(0,12));widget.lift()
            if video:app.download_codecs.pack(in_=self.optional,fill='x');app.download_codecs.lift()
        self.optional.grid_remove() if photo else self.optional.grid()
        section=getattr(app,'photo_pixel_art',None)
        if section is not None:
            if photo:section.pack(in_=self.primary,fill='x',pady=(0,12));section.lift()
            else:section.pack_forget()
