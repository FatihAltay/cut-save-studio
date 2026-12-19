"""One bounded tooltip window and one timer for the Modern navigation group."""
import tkinter as tk
import localized_widgets as ctk
import ui_theme as brand

WATCH_MS=150

class NavigationHelp:
    def __init__(self, root):
        self.root=root;self.timer=None;self.window=None;self.label=None;self.watch=None;self.shown=None
        root.bind('<FocusOut>', self.hide, add='+')
        root.bind('<Unmap>', self.hide, add='+')
    def attach(self, button, text):
        button.bind('<Enter>',lambda e:self.schedule(button,text),add='+')
        for event in ('<Leave>','<ButtonPress>','<Destroy>'):
            button.bind(event,self.hide,add='+')
        button._canvas.configure(takefocus=1)
        button._canvas.bind('<FocusIn>',lambda e:self.schedule(button,text),add='+')
        button._canvas.bind('<FocusOut>',self.hide,add='+')
    def schedule(self, button, text):
        self.hide();self.timer=self.root.after(400,lambda:self.show(button,text))
    def show(self,button,text):
        self.timer=None
        if not button.winfo_exists() or not button.winfo_ismapped():return
        if self.window is None:
            self.window=ctk.CTkToplevel(self.root,fg_color=brand.SURFACE)
            self.window.withdraw();self.window.overrideredirect(True)
            self.window.attributes('-topmost',True)
            self.label=ctk.CTkLabel(self.window,text='',width=0,height=0,wraplength=180,anchor='w')
            self.label.pack(padx=10,pady=6)
        self.label.configure(text=text);self.window.update_idletasks()
        width=self.window.winfo_reqwidth();height=self.window.winfo_reqheight()
        x=min(button.winfo_rootx()+button.winfo_width()+8,self.root.winfo_rootx()+self.root.winfo_width()-width-8)
        y=min(button.winfo_rooty(),self.root.winfo_rooty()+self.root.winfo_height()-height-8)
        self.window.geometry(f'{width}x{height}+{max(0,x)}+{max(0,y)}');self.window.deiconify()
        # <Leave> is not always delivered: keep checking the pointer and the
        # window position while shown (a tip was found stuck for minutes).
        self.shown=(button,button.winfo_rootx(),button.winfo_rooty())
        self.watch=self.root.after(WATCH_MS,self.check)
    def check(self):
        self.watch=None
        if self.shown is None:return
        button,x0,y0=self.shown
        try:
            focused=str(self.root.focus_get() or '').startswith(str(button))
            x,y=button.winfo_pointerxy();left,top=button.winfo_rootx(),button.winfo_rooty()
            inside=left<=x<left+button.winfo_width() and top<=y<top+button.winfo_height()
            if not button.winfo_ismapped() or (left,top)!=(x0,y0) or not (inside or focused):
                self.hide();return
        except (tk.TclError,KeyError):
            self.hide();return
        self.watch=self.root.after(WATCH_MS,self.check)
    def hide(self,event=None):
        for name in ('timer','watch'):
            pending=getattr(self,name)
            if pending:
                try:self.root.after_cancel(pending)
                except tk.TclError:pass
            setattr(self,name,None)
        self.shown=None
        if self.window:
            try:self.window.withdraw()
            except tk.TclError:pass
