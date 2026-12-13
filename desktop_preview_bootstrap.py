"""Finish native widget construction before the preview's first window map."""
def create_app(studio):
    import tkinter as tk
    root_class=studio.ctk.CTk
    original=root_class.__init__
    original_flush=tk.Misc.update_idletasks
    def initialize(root,*args,**kwargs):
        original(root,*args,**kwargs)
        root.withdraw()
    root_class.__init__=initialize
    tk.Misc.update_idletasks=lambda widget:None
    try:
        app=studio.ModernDownloaderStudio()
    finally:
        root_class.__init__=original
        tk.Misc.update_idletasks=original_flush
    # Constructors can flush idle tasks; hiding until complete avoids the
    # existing initial scrollbar/width Configure feedback during those flushes.
    app.deiconify()
    return app
