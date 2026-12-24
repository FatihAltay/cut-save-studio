"""Opt-in geometry and native interaction fixes; no application data changes."""
import tkinter as tk
import localized_widgets as ctk
import ui_theme as brand

def install(workspace):
    app=workspace.app
    from desktop_archive_copy import install as install_archive_copy
    install_archive_copy()
    panel=app.public_url_panel
    # Keep the product name and localized slogan in the compact header.
    # Recovery sits under the outputs, but is shown only while the journal has work.
    panel.recover_pack=dict(after=panel.outputs_ui.frame,pady=(16,8))
    if hasattr(panel,'refresh_recover'):
        panel.recover_button.pack_forget();panel.refresh_recover()
    else:
        for widget,key in panel.text_widgets:
            if key=='recover':widget.pack_configure(**panel.recover_pack)
    # Disable the old raster glow before new archive records are constructed.
    import library_panel
    def archive_paint(surface,palette):
        from desktop_workspace_colors import PALETTES
        p=PALETTES[getattr(app.theme_transition,'value','dark')]
        surface.palette=palette
        surface.configure(background=p['selection'] if surface.active else p['panel'])
        surface.itemconfigure(surface.item,image='')
    library_panel.ArchiveSurface.paint=archive_paint
    library_panel.ArchiveSurface.theme_commands=lambda surface,palette:(archive_paint(surface,palette) or [])
    workspace.gutters=[]
    def walk(root):
        if isinstance(root,ctk.CTkScrollableFrame):
            # Preserve the grid track even when the existing overflow callback
            # removes its scrollbar. Scale the reservation with CTk's scrollbar.
            bar=root._scrollbar
            def reserve(event=None,root=root,bar=bar):
                # modern_smooth_scroll lays the bar over the page: reserving room
                # when it faded in made the page 10 px narrower for a moment.
                if getattr(bar,'_scs_autohide',False):return
                info=bar.grid_info()
                track=int(info.get('column',1))
                root._parent_frame.grid_columnconfigure(track,minsize=bar.winfo_reqwidth())
            reserve();tk.Misc.bind(bar,'<Configure>',reserve,add='+')
            # Keep the native track allocated: grid padding/rounding otherwise
            # differs by one pixel even with the requested-width reservation.
            root._parent_canvas.configure(**{'xscrollcommand' if root._orientation=='horizontal' else 'yscrollcommand':bar.set})
            bar.grid()
            workspace.gutters.append(root)
        for child in root.winfo_children():walk(child)
    walk(app)
    # Original narrow CTk indicator can be occluded by its later-created icon.
    # A native 3px overlay avoids rounded-shape minimums and stays above it.
    workspace.nav_markers={}
    original=app.refresh_navigation
    for key,button in workspace.nav.items():
        marker=tk.Frame(button.master,width=3,height=24,bd=0,bg=brand.NAV_ACTIVE)
        workspace.nav_markers[key]=marker
    def refresh():
        original()
        for key,marker in workspace.nav_markers.items():
            if key==app.service_selected:
                from desktop_workspace_colors import PALETTES
                palette=PALETTES[getattr(app.theme_transition,'value','dark')]
                marker.configure(background=palette['text'])
                marker.place(x=0,rely=.5,anchor='w');marker.lift()
            else:marker.place_forget()
    app.refresh_navigation=refresh
    tk.Misc.bind(app.nav_frame,'<Configure>',lambda e:refresh(),add='+')
    refresh()
