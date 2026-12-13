"""One stationary brand header for every Modern workspace; Classic does not install it."""
import localized_widgets as ctk
import ui_theme as brand
from localization import RawText

class WorkspaceBrand:
    def __init__(self, app):
        self.app=app
        self.frame=ctk.CTkFrame(app,fg_color=brand.BACKGROUND,corner_radius=0)
        self.title=ctk.CTkLabel(self.frame,text=RawText(brand.PRODUCT_NAME),anchor='w',font=ctk.CTkFont(size=22,weight='bold'))
        self.title.pack(fill='x',padx=24,pady=(14,0))
        self.subtitle=ctk.brand_subtitle(self.frame)
        self.subtitle.pack(fill='x',padx=24,pady=(0,10))
        app.grid_rowconfigure(0,weight=0);app.grid_rowconfigure(1,weight=1)
        app.nav_frame.grid_configure(rowspan=2)
        self.frame.grid(row=0,column=1,sticky='ew')
        original=app.sekme_degistir
        def switch(tab):
            original(tab);self.arrange()
        app.sekme_degistir=switch
        # Lazy service/edit panels can be mapped by existing callback closures.
        app.bind('<Map>',self.mapped,add='+')
        self.arrange()

    def mapped(self,event):
        if getattr(event.widget,'master',None) is self.app and event.widget is not self.frame:
            self.app.after_idle(self.arrange)

    def arrange(self):
        for child in self.app.winfo_children():
            if child is self.frame or child is self.app.nav_frame:continue
            if child.winfo_manager()=='grid' and int(child.grid_info().get('column',-1))==1:
                child.grid_configure(row=1)
            self.hide_duplicate(child)
        self.frame.lift()

    def hide_duplicate(self,widget):
        # Only brand labels are removed; feature headings and helper copy remain.
        text=getattr(widget,'_source_text',{}).get('text')
        if isinstance(widget,ctk.CTkLabel) and (isinstance(widget,ctk.BrandSubtitle) or str(text)==brand.PRODUCT_NAME):
            if widget.winfo_manager()=='pack':widget.pack_forget()
            elif widget.winfo_manager()=='grid':widget.grid_remove()
        for child in widget.winfo_children():self.hide_duplicate(child)
        labels=[c for c in widget.winfo_children() if isinstance(c,ctk.CTkLabel)]
        controls=[c for c in widget.winfo_children() if isinstance(c,ctk.CTkBaseClass)]
        if labels and len(labels)==len(controls) and all(isinstance(c,ctk.BrandSubtitle) or str(getattr(c,'_source_text',{}).get('text'))==brand.PRODUCT_NAME for c in labels):
            if widget.winfo_manager()=='pack':widget.pack_forget()
