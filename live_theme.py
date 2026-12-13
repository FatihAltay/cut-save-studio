"""Semantic palette switching without rebuilding windows or modifying media."""
import tkinter as tk
import customtkinter as ctk
import ui_theme as brand
DARK=brand.DARK
LIGHT=brand.LIGHT
mode='dark'
def apply(root,value):
    global mode
    value='light' if value=='light' else 'dark'
    old=DARK if mode=='dark' else LIGHT;new=LIGHT if value=='light' else DARK
    mapping={old[key].lower():color for key,color in new.items()}
    def convert(color):
        if isinstance(color,str):return mapping.get(color.lower(),color)
        if isinstance(color,(list,tuple)):return tuple(convert(x) for x in color)
        return color
    mode=value
    for key,color in new.items():setattr(brand,key,color)
    brand.MEDIA_DRAG=brand.NEUTRAL_BUTTON=brand.SURFACE
    brand.NEUTRAL_HOVER=brand.SEPARATION;brand.TIMELINE_TRACK=brand.BACKGROUND
    brand.install_ctk_palette(ctk)
    updates=[];items=[]
    def visit(widget):
        for key in ('fg_color','bg_color','text_color','text_color_disabled','border_color','hover_color','button_color','button_hover_color','dropdown_fg_color','dropdown_hover_color','dropdown_text_color','placeholder_text_color','background','foreground','selectbackground','selectforeground','highlightbackground'):
            if key in getattr(widget,'_theme_fixed_colors',{}):continue
            try:
                before=widget.cget(key);after=convert(before)
                if before!=after:updates.append((widget,key,after))
            except (ValueError,tk.TclError,AttributeError):pass
        if isinstance(widget,tk.Canvas):
            for item in widget.find_all():
                for key in ('fill','outline'):
                    try:
                        before=widget.itemcget(item,key);after=convert(before)
                        if before!=after:items.append((widget,item,key,after))
                    except tk.TclError:pass
        for child in widget.winfo_children():visit(child)
    visit(root)
    for widget,key,color in updates:
        try:widget.configure(**{key:color})
        except (ValueError,tk.TclError,AttributeError):pass
    for widget,item,key,color in items:
        try:widget.itemconfigure(item,**{key:color})
        except tk.TclError:pass
    ctk.set_appearance_mode('Light' if mode=='light' else 'Dark')
    import timeline
    timeline.TIMELINE_TRACK=brand.TIMELINE_TRACK
    timeline.TIMELINE_ACCENT=brand.TIMELINE_ACCENT
    panel=getattr(root,'panel_edit',None)
    if panel:panel.final_timeline.draw()
