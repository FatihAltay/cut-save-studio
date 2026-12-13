"""Download's existing orange drag / green 3-pixel insertion language."""
import tkinter as tk
from ui_theme import BRAND_ORANGE,REORDER_GREEN,MEDIA_DRAG

def mark_drag(row):row.configure(fg_color=MEDIA_DRAG,border_color=BRAND_ORANGE,border_width=1)

def insertion_line(parent,rows,index,line=None):
    if line is None:line=tk.Frame(parent,bg=REORDER_GREEN,height=3)
    line.pack_forget()
    if 0<=index<len(rows):line.pack(fill='x',padx=12,pady=1,before=rows[index])
    elif rows:line.pack(fill='x',padx=12,pady=1,after=rows[-1])
    return line

def confirm_drop(parent,rows,index):
    """Keep the existing insertion cue briefly visible after a completed move."""
    line=insertion_line(parent,rows,index)
    def clear():
        if line.winfo_exists():line.destroy()
    parent.after(900,clear)
