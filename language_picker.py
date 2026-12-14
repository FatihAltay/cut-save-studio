"""Compact in-app language popup with no native menu border or flag icons."""
import ui_theme as brand
import localized_widgets as ctk
from localization import LANGUAGES, tr, RawText, catalogs
from turkic_locales import LANGUAGES as TURKIC, status as translation_status
NAMES={'tr':'Türkçe · Turkish','en':'English · İngilizce','de':'Deutsch · German','es':'Español · Spanish','pt':'Português · Portuguese','nl':'Nederlands · Dutch','fr':'Français · French','it':'Italiano · Italian','ru':'Русский · Russian','ar':'العربية · Arabic','uk':'Українська · Ukrainian','ja':'日本語 · Japanese'}


class LanguagePicker(ctk.CTkButton):
    def __init__(self, parent, command):
        super().__init__(parent, text='TR', width=42, height=26, corner_radius=5,
                         fg_color='transparent', hover=False, border_width=0, text_color=brand.TEXT_SECONDARY,
                         font=ctk.CTkFont(size=10), command=self.toggle)
        self.callback=command; self.value='TR'; self.popup=None; self.bindings=[]
        self.bind('<Enter>', lambda event: self.configure(text_color=brand.TEXT_PRIMARY), add='+')
        self.bind('<Leave>', lambda event: self.configure(text_color=brand.TEXT_SECONDARY), add='+')

    def get(self): return self.value

    def set(self, value):
        if value not in tuple(LANGUAGES.values()): return
        self.value=value; self.configure(text=value)

    def toggle(self):
        if self.popup is not None: self.close(); return
        root=self.winfo_toplevel()
        width=min(350,root.winfo_width()-16)
        height=min(470,root.winfo_height()-24)
        popup=ctk.CTkFrame(root, width=width, height=height, fg_color=brand.SURFACE_RAISED, corner_radius=brand.CARD_RADIUS)
        self.popup=popup
        popup.pack_propagate(False)
        popup.place(x=max(8,min(root.winfo_width()-width-8,self.winfo_rootx()-root.winfo_rootx())),
                    y=max(8,self.winfo_rooty()-root.winfo_rooty()-height-4))
        popup.lift()
        search=ctk.CTkEntry(popup,placeholder_text='Dil ara');search.pack(fill='x',padx=8,pady=8)
        listing=ctk.CTkScrollableFrame(popup,fg_color='transparent');listing.pack(fill='both',expand=True,padx=4)
        def fill(event=None):
            for child in listing.winfo_children():child.destroy()
            query=search.get().casefold()
            for code,label in LANGUAGES.items():
                native=NAMES.get(code,label).split(' · ')[0]
                name=native+' · '+tr('language.'+code)
                if code in TURKIC:
                    _,native,english,script=TURKIC[code]
                    name=native+' · '+english
                if query not in (name+' '+code).casefold():continue
                incomplete=bool(set(catalogs['en'])-set(catalogs.get(code,{})))
                text=name+('\n'+tr('Eksik çeviri') if incomplete and code not in TURKIC else '')
                if code in TURKIC:text+='\n'+translation_status(code)
                button=ctk.CTkButton(listing,text=RawText(text),anchor='w',height=58 if incomplete or code in TURKIC else 38,fg_color='transparent',hover=True,hover_color=brand.SEPARATION,border_width=0,text_color=brand.TEXT_PRIMARY,
                              command=lambda selected=label:self.select(selected))
                button.pack(fill='x',pady=2)
                if button._text_label is not None:
                    button._text_label.configure(wraplength=button._apply_widget_scaling(width-48),justify='left')
        search.bind('<KeyRelease>',fill);fill();search.focus_set()
        def outside(event):
            widget=event.widget
            while widget is not None:
                if widget in (self,self.popup):return
                widget=getattr(widget,'master',None)
            self.close()
        self.bindings=[('<Button-1>',root.bind('<Button-1>',outside,add='+')),('<Escape>',root.bind('<Escape>',lambda e:self.close(),add='+'))]

    def select(self, value):
        self.set(value); self.close(); self.callback(value)

    def close(self):
        root=self.winfo_toplevel()
        for event,binding in self.bindings:
            root.unbind(event,binding)
        self.bindings=[]
        if self.popup is not None:self.popup.destroy();self.popup=None

    def destroy(self):
        self.close();super().destroy()
