"""Use the bundled brand icon for the root and inherited native dialogs."""
import os
from runtime_paths import asset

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
