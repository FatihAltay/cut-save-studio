"""Use the bundled brand icon for the root and inherited native dialogs."""
import os
from runtime_paths import asset

def install_toplevel_icon():
    """Every CustomTkinter child window gets the brand icon, not CTk's blue default
    (CTkToplevel sets its own icon 200 ms after creation unless one was set)."""
    import customtkinter
    toplevel=customtkinter.CTkToplevel
    if getattr(toplevel,'_scs_brand_icon',False):return
    original=toplevel.__init__
    def init(self,*args,**kwargs):
        original(self,*args,**kwargs)
        try:apply_window_icon(self)
        except Exception:pass
    toplevel.__init__=init;toplevel._scs_brand_icon=True

def apply_window_icon(window):
    path=asset('app_icon.ico')
    if not path.is_file():return False
    if os.name=='nt':
        window.iconbitmap(default=str(path))
        window.iconbitmap(str(path))
        # Theme/titlebar changes can recreate the native wrapper after construction.
        window.after(250,lambda:window.iconbitmap(str(path)) if window.winfo_exists() else None)
    else:
        from PIL import Image,ImageTk
        window._brand_icon=ImageTk.PhotoImage(Image.open(path),master=window)
        window.iconphoto(True,window._brand_icon)
    return True
