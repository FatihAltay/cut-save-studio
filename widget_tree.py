"""Cheap walk over a widget's children for the periodic presentation passes."""
import tkinter as tk
from customtkinter.windows.widgets.core_rendering import CTkCanvas

# The native parts inside a CustomTkinter widget; no pass styles them directly.
_PARTS = (CTkCanvas, tk.Label, tk.Entry, tk.Menu)


def children(widget):
    """Children from tkinter's own registry: no Tcl round trip per widget.

    winfo_children() asked Tcl for every widget of every page on each tick
    (~10 000 calls a second at rest).
    """
    return [child for child in tuple(widget.children.values()) if type(child) not in _PARTS]
