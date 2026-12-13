"""Translate application dialogs without changing OS dialogs or return values."""
from tkinter import messagebox as _messagebox, filedialog as _filedialog
from localization import tr


class _Dialogs:
    def __init__(self, module): self.module = module
    def __getattr__(self, name):
        original = getattr(self.module, name)
        def call(*args, **kwargs):
            args = tuple(tr(value) if isinstance(value, str) else value for value in args)
            for key in ('title', 'message', 'detail'):
                if key in kwargs: kwargs[key] = tr(kwargs[key])
            return original(*args, **kwargs)
        return call


messagebox = _Dialogs(_messagebox)
filedialog = _Dialogs(_filedialog)
