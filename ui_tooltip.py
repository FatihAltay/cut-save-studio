"""Non-focus-taking hover help, resolved at display time for live shortcuts/locales."""
import tkinter as tk
import localized_widgets as ctk
import ui_theme as brand

class Tooltip:
    def __init__(self,widget,text):
        self.widget=widget;self.text=text;self.timer=None;self.window=None
        widget.bind('<Enter>',self.schedule,add='+')
        for event in ('<Leave>','<ButtonPress>','<Destroy>'):
            widget.bind(event,self.hide,add='+')
    def schedule(self,event=None):
        self.hide();self.timer=self.widget.after(500,self.show)
    def show(self):
        self.timer=None
        if not self.widget.winfo_exists() or not self.widget.winfo_ismapped():return
        value=self.text()
        if not value:return
        self.window=ctk.CTkToplevel(self.widget,fg_color=brand.SURFACE)
        self.window.overrideredirect(True)
        self.window.attributes('-topmost',True)
        ctk.CTkLabel(self.window,text=value,wraplength=320,justify='left',text_color=brand.TEXT_PRIMARY).pack(padx=8,pady=5)
        self.window.geometry('+%d+%d'%(self.widget.winfo_rootx(),self.widget.winfo_rooty()+self.widget.winfo_height()+3))
    def hide(self,event=None):
        if self.timer:
            try:self.widget.after_cancel(self.timer)
            except tk.TclError:pass
        self.timer=None
        if self.window:
            try:self.window.destroy()
            except tk.TclError:pass
        self.window=None
