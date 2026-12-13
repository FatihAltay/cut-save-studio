"""Fixed presentation of existing conversion actions; the engine owns state."""
import localized_widgets as ctk
from localization import RawText

class ExecutionFooter(ctk.CTkFrame):
    def __init__(self,workspace):
        self.workspace=workspace;self.app=workspace.app
        super().__init__(self.app.orta_kapsayici,corner_radius=0)
        self._workspace_surface='panel'
        self.grid_columnconfigure(0,weight=1)
        self.status=ctk.CTkLabel(self,text='',anchor='w')
        self.status.grid(row=0,column=0,sticky='ew',padx=24,pady=(12,0))
        self.metric=ctk.CTkLabel(self,text='',anchor='e')
        self.metric.grid(row=0,column=1,sticky='e',padx=24,pady=(12,0))
        self.progress=ctk.CTkProgressBar(self,height=4)
        self.progress.grid(row=1,column=0,columnspan=2,sticky='ew',padx=24,pady=(8,12))
        self.cancel=ctk.CTkButton(self,text='',height=40,command=lambda:self.invoke(self.app.btn_donustur_iptal))
        self.cancel.grid(row=2,column=0,sticky='w',padx=24,pady=(0,12))
        self.start=ctk.CTkButton(self,text='',height=40,width=350,command=lambda:self.invoke(self.app.btn_donustur_baslat))
        self.start.grid(row=2,column=1,sticky='e',padx=24,pady=(0,12))
        from desktop_design_preview import accessible
        accessible(self.start);accessible(self.cancel)
        self.sync()

    def invoke(self,original):
        original.invoke()
        self.sync()
        self.workspace.colors.apply()

    def sync(self):
        for view,original in ((self.start,self.app.btn_donustur_baslat),(self.cancel,self.app.btn_donustur_iptal)):
            view.configure(text=RawText(original.cget('text')),state=original.cget('state'))
        self.status.configure(text=RawText(self.app.lbl_c_durum.cget('text')),text_color=self.app.lbl_c_durum.cget('text_color'))
        self.metric.configure(text=RawText(self.app.lbl_c_metrik.cget('text')))
        self.progress.set(self.app.c_prog_bar.get())

    def show(self):
        # Pack the fixed footer first; the existing scroll viewport uses the rest.
        self.app.panel_convert._parent_frame.pack_forget()
        self.pack(side='bottom',fill='x')
        self.app.panel_convert.pack(side='top',fill='both',expand=True)
