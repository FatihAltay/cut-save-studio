"""Non-focus-taking hover help, resolved at display time for live shortcuts/locales."""
import tkinter as tk
import localized_widgets as ctk
import ui_theme as brand

WATCH_MS = 150  # while shown: is the pointer still on the control, has the window moved?


class Tooltip:
    latest=None  # the tip scheduled last (desktop_ui_polish.at_rest)
    def __init__(self,widget,text):
        self.widget=widget;self.text=text;self.timer=None;self.window=None;self.watch=None;self.anchor=None
        widget.bind('<Enter>',self.schedule,add='+')
        for event in ('<Leave>','<ButtonPress>','<Destroy>','<Unmap>'):
            widget.bind(event,self.hide,add='+')
    def schedule(self,event=None):
        self.hide();self.timer=self.widget.after(500,self.show);Tooltip.latest=self
    def pointer_inside(self):
        """<Leave> is not always delivered (fast moves, a window appearing under
        the pointer), so the pointer position itself decides."""
        try:
            x,y=self.widget.winfo_pointerxy()
            left,top=self.widget.winfo_rootx(),self.widget.winfo_rooty()
            return left<=x<left+self.widget.winfo_width() and top<=y<top+self.widget.winfo_height()
        except tk.TclError:
            return False
    def anchor_of(self):
        return (self.widget.winfo_rootx(),self.widget.winfo_rooty())
    def place(self,height=0):
        """Below the control; above it when that would leave the window (the
        rail's bottom buttons put their tip under the window, off screen)."""
        x,top=self.anchor_of();y=top+self.widget.winfo_height()+3
        try:
            toplevel=self.widget.winfo_toplevel()
            if height and y+height>toplevel.winfo_rooty()+toplevel.winfo_height():y=max(0,top-height-3)
        except tk.TclError:pass
        return (x,y)
    def show(self):
        self.timer=None
        if not self.widget.winfo_exists() or not self.widget.winfo_ismapped() or not self.pointer_inside():return
        value=self.text()
        if not value:return
        self.window=ctk.CTkToplevel(self.widget,fg_color=brand.SURFACE)
        self.window.withdraw()  # measured and placed first: never seen at a wrong place
        self.window._background_helper=True  # never blocks closing the app (window_lifecycle)
        self.window.overrideredirect(True)
        try:self.window.transient(self.widget.winfo_toplevel())
        except tk.TclError:pass
        self.window.attributes('-topmost',True)
        ctk.CTkLabel(self.window,text=value,wraplength=320,justify='left',text_color=brand.TEXT_PRIMARY).pack(padx=8,pady=5)
        self.anchor=self.anchor_of()
        try:
            self.window.update_idletasks();height=self.window.winfo_reqheight()
        except tk.TclError:height=0
        self.window.geometry('+%d+%d'%self.place(height))
        self.window.deiconify()
        self.watch=self.widget.after(WATCH_MS,self.check)
    def check(self):
        """Hide once the pointer has left or the window moved: found staying
        on screen for minutes, at the old place after the window was moved."""
        self.watch=None
        if self.window is None:return
        try:
            gone=not self.widget.winfo_exists() or not self.widget.winfo_ismapped()
            if gone or not self.pointer_inside() or self.anchor_of()!=self.anchor:
                self.hide();return
        except tk.TclError:
            self.hide();return
        self.watch=self.widget.after(WATCH_MS,self.check)
    def hide(self,event=None):
        for name in ('timer','watch'):
            pending=getattr(self,name)
            if pending:
                try:self.widget.after_cancel(pending)
                except tk.TclError:pass
            setattr(self,name,None)
        if self.window:
            try:self.window.destroy()
            except tk.TclError:pass
        self.window=None
