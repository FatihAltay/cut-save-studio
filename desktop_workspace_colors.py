"""Scoped workspace accents; never mutate shared brand tokens or the icon rail."""
import localized_widgets as ctk
import ui_theme as brand
import tkinter as tk
from weakref import WeakKeyDictionary,WeakSet
from timeline import CinematicSaberTimeline
from widget_tree import children

PALETTES = {
    'dark': dict(canvas='#161616',panel='#202020',neutralhover='#292929',divider='#3D3D3D',controlborder='#858585',media='#181818',
                 action='#EEEEEE', hover='#FFFFFF', pressed='#CCCCCC', focus='#BBBBBB',onprimary='#202020',
                 disabled='#303030', disabled_text='#A0A0A0', text='#EEEEEE', muted='#B5B5B5', selection='#363636'),
    'light': dict(canvas='#F5F5F5',panel='#FFFFFF',neutralhover='#EBEBEB',divider='#D2D2D2',controlborder='#808080',media='#181818',
                  action='#202020', hover='#373737', pressed='#101010', focus='#666666',onprimary='#FFFFFF',
                  disabled='#E6E6E6', disabled_text='#666666', text='#202020', muted='#595959', selection='#E3E3E3'),
}


class WorkspaceColors:
    def __init__(self, workspace):
        self.workspace=workspace
        self.app=workspace.app
        self.pressed=WeakSet()
        self.bound=WeakSet()
        self.original_text=WeakKeyDictionary()
        self.surface_roles=WeakKeyDictionary()
        self.passes=WeakKeyDictionary()
        for drop in (workspace.preview_drop,self.app.conversion_drop):
            if drop is None:continue
            original=drop.highlight
            def highlight(on,drop=drop,original=original):
                result=original(on)
                if on and drop.border:drop.target.configure(border_color=self.palette()['focus'])
                return result
            drop.highlight=highlight

    def palette(self):
        return PALETTES[getattr(getattr(self.app,'theme_transition',None),'value','dark')]

    def fix(self, widget, **values):
        widget._theme_fixed_colors={**getattr(widget,'_theme_fixed_colors',{}),**values}
        changed={key:value for key,value in values.items() if widget.cget(key)!=value}
        if changed:widget.configure(**changed)

    def apply(self,force=False):
        p=self.palette()
        for marker in getattr(self.workspace,'nav_markers',{}).values():
            self.fix(marker,background=p['text'])
        primary=(self.workspace.primary_action,self.app.btn_donustur_baslat,self.workspace.execution_footer.start,self.app.public_url_panel.start_button,self.app.btn_tumunu_baslat)
        blues={str(palette[key]).lower() for palette in (brand.DARK,brand.LIGHT)
               for key in ('BRAND_BLUE','PRIMARY_ACTION','FOCUS','NAV_ACTIVE')}
        def host_color(widget):
            if getattr(widget,'_workspace_root_canvas',False):return p['canvas']
            if widget in (self.workspace.home,self.app.panel_convert,self.workspace.columns,self.workspace.source,self.app.public_url_panel,self.app.panel_indir):return p['canvas']
            try:host=widget.pack_info().get('in',widget.master)
            except Exception:host=widget.master
            if host is self.workspace.source:return p['canvas']
            if host is self.app.panel_convert:return p['canvas']
            if host is self.workspace.home:return p['canvas']
            return getattr(host,'_workspace_background',p['panel'])
        def walk(widget):
            bg=host_color(widget)
            widget._workspace_background=bg
            if isinstance(widget,tk.PanedWindow) and getattr(widget,'_workspace_seam',False):
                self.fix(widget,background=bg)
            if isinstance(widget,ctk.CTkScrollableFrame):
                self.fix(widget,fg_color=bg)
                # Reconfiguring CTk's scroll host even with identical colors
                # resets its requested height during the periodic refresh.
                # Tk then clamps the viewport to that transient shorter region.
                if tk.Frame.cget(widget,'background')!=bg:
                    tk.Frame.configure(widget,background=bg)
                self.fix(widget._parent_canvas,background=bg)
                self.fix(widget._parent_frame,fg_color=bg,bg_color=bg)
                widget._parent_canvas._theme_fixed_colors={'background':bg}
                if not getattr(widget._scrollbar,'_scs_autohide',False):  # modern_smooth_scroll fades it
                    self.fix(widget._scrollbar,fg_color=bg,bg_color=bg,button_color=p['divider'],button_hover_color=p['controlborder'])
            elif isinstance(widget,ctk.CTkFrame):
                role=getattr(widget,'_workspace_surface',None)
                if role is None:
                    role=self.surface_roles.setdefault(widget,'transparent' if widget.cget('fg_color')=='transparent' else 'panel')
                fg='transparent' if role=='transparent' else p[role]
                self.fix(widget,fg_color=fg,bg_color=bg)
                widget._workspace_background=bg if fg=='transparent' else fg
            if isinstance(widget,ctk.CTkLabel) and getattr(widget,'_workspace_surface',None)=='media':
                # One decision per pass: a body colour first and the media colour
                # after it repainted the drop zone twice on every tick.
                colors=getattr(widget,'_workspace_media_colors',None) or (lambda:(p['media'],PALETTES['dark']['muted']))
                fg,text=colors()
                self.fix(widget,fg_color=fg,text_color=text,bg_color=bg)
            elif isinstance(widget,ctk.CTkLabel):
                if widget not in self.original_text:self.original_text[widget]=widget.cget('text_color')
                current=str(widget.cget('text_color')).lower()
                semantic={str(palette[key]).lower() for palette in (brand.DARK,brand.LIGHT) for key in ('DANGER_RED','WARNING','REORDER_GREEN')}
                muted=current in blues or str(self.original_text[widget]).lower() in blues or str(self.original_text[widget]).lower() in {brand.DARK['TEXT_SECONDARY'].lower(),brand.LIGHT['TEXT_SECONDARY'].lower()}
                if current not in semantic:self.fix(widget,text_color=p['muted' if muted else 'text'])
                else:
                    role=next(key for palette in (brand.DARK,brand.LIGHT) for key in ('DANGER_RED','WARNING','REORDER_GREEN') if str(palette[key]).lower()==current)
                    self.fix(widget,text_color=getattr(brand,role))
                self.fix(widget,bg_color=bg)
            elif isinstance(widget,ctk.CTkButton):
                # Legacy adapter's Enter/Leave handlers dispatch this method.
                # Scope the override to restyled widgets, preserving callbacks
                # and native CTk hover feedback without periodic blue resets.
                widget._primary_tone=lambda color:None
                if not widget.cget('hover'):widget.configure(hover=True)
                widget._workspace_focus=p['focus']
                widget._workspace_selection_border=p['controlborder']
                widget._workspace_gap=bg
                if widget in primary or getattr(widget,'_workspace_primary',False):
                    disabled=widget.cget('state')=='disabled'
                    color=p['disabled'] if disabled else p['pressed'] if widget in self.pressed else p['action']
                    self.fix(widget,fg_color=color,hover_color=p['hover'],text_color=p['onprimary'],text_color_disabled=p['disabled_text'],border_color=bg,bg_color=bg)
                else:
                    fg=p['selection'] if getattr(widget,'_workspace_selected',False) else 'transparent' if widget.cget('fg_color')=='transparent' else p['neutralhover']
                    self.fix(widget,fg_color=fg,hover_color=p['selection'],text_color=p['text'],text_color_disabled=p['muted'],border_color=p['controlborder'] if getattr(widget,'_workspace_selected',False) else bg,bg_color=bg)
                if force or getattr(widget,'_workspace_highlight',None)!=(bg,p['focus']):
                    widget._workspace_highlight=(bg,p['focus'])
                    widget._canvas.configure(highlightbackground=bg,highlightcolor=p['focus'])
                if widget not in self.bound:
                    self.bound.add(widget)
                    if widget in primary or getattr(widget,'_workspace_primary',False):
                        widget._canvas.bind('<ButtonPress-1>',lambda e,w=widget:self.press(w),add='+')
                        widget._canvas.bind('<ButtonRelease-1>',lambda e,w=widget:self.release(w),add='+')
                        widget._canvas.bind('<Leave>',lambda e,w=widget:self.release(w),add='+')
            elif isinstance(widget,ctk.CTkOptionMenu):
                self.fix(widget,bg_color=bg,fg_color=p['neutralhover'],text_color=p['text'],button_color=p['neutralhover'],button_hover_color=p['selection'],dropdown_fg_color=p['panel'],dropdown_hover_color=p['selection'],dropdown_text_color=p['text'])
            elif isinstance(widget,ctk.CTkComboBox):
                self.fix(widget,bg_color=bg,fg_color=p['neutralhover'],text_color=p['text'],button_color=p['neutralhover'],button_hover_color=p['selection'],border_color=p['controlborder'],dropdown_fg_color=p['panel'],dropdown_hover_color=p['selection'],dropdown_text_color=p['text'])
            elif isinstance(widget,ctk.CTkSlider):self.fix(widget,bg_color=bg,fg_color=p['divider'],progress_color=p['muted'],button_color=p['text'],button_hover_color=p['muted'])
            elif isinstance(widget,ctk.CTkSwitch):self.fix(widget,bg_color=bg,fg_color=p['divider'],progress_color=p['selection'],button_color=p['text'],button_hover_color=p['muted'],text_color=p['text'])
            elif isinstance(widget,ctk.CTkEntry):self.fix(widget,bg_color=bg,fg_color=p['panel'],text_color=p['text'],placeholder_text_color=p['muted'],border_color=p['controlborder'])
            elif isinstance(widget,ctk.CTkCheckBox):self.fix(widget,bg_color=bg,text_color=p['text'],text_color_disabled=p['muted'],fg_color=p['action'],hover_color=p['hover'],checkmark_color=p['onprimary'],border_color=p['controlborder'])
            elif isinstance(widget,ctk.CTkProgressBar):self.fix(widget,bg_color=bg,fg_color=p['divider'],progress_color=p['action'])
            elif isinstance(widget,CinematicSaberTimeline):
                # Range bar follows the monochrome workspace instead of the old orange accent.
                # Rings around the handles are the opposite tone of the line (a shadow).
                dark=p is PALETTES['dark'];shadow='#000000' if dark else '#FFFFFF'
                colors=dict(track=p['divider'],gap=bg,line=p['action'],core=p['action'],halo=p['divider'],ring=shadow,
                            knob=p['action'],dot=p['action'],dot_outline=shadow,shadow=shadow,
                            playhead=p['muted'],focus=p['divider'])
                if getattr(widget,'palette_override',None)!=colors or force:
                    widget.palette_override=colors;self.fix(widget,background=bg)
                    try:widget.ciz()
                    except tk.TclError:pass
            if force and hasattr(widget,'_draw'):widget._draw()
            for child in children(widget):walk(child)
        # Tk ownership differs from visual in_= ownership; these roots include
        # all conversion controls without touching nav_frame or other workflows.
        # The periodic pass walks only what is on screen: hidden pages were
        # restyled when they were built and are again when they open.
        def visit(root):
            if force:self.passes.pop(root,None)
            elif self.passes.get(root,0)>=3 and not root.winfo_ismapped():return
            else:self.passes[root]=self.passes.get(root,0)+1
            walk(root)
        visit(self.workspace.home)
        self.fix(self.app.orta_kapsayici,fg_color=p['canvas'])
        self.fix(self.app.panel_convert,fg_color=p['canvas'])
        self.app.panel_convert._workspace_background=p['canvas']
        visit(self.app.panel_convert)
        # Convert's left column lives beside the scrolled page, not inside it.
        if getattr(self.app,'convert_left',None) is not None:visit(self.app.convert_left)
        visit(self.app.public_url_panel)
        surface=self.app.public_url_panel.surface
        if str(surface.cget('background'))!=p['media']:surface.configure(background=p['media'])
        for marker in self.workspace.download_markers:
            marker.configure(background=p['text'])
            marker._theme_fixed_colors={'background':p['text']}
            if marker.winfo_ismapped():marker.lift()
        visit(self.app.panel_indir)
        visit(self.workspace.execution_footer)
        visit(self.app.sag_frame)
        # Pages added later (Piksel Art) join the same pass instead of painting themselves.
        for root in getattr(self.app,'workspace_extra_roots',()):
            if root.winfo_exists():visit(root)
        # Lazy right-hand service/editor panels inherit the same control tokens.
        # The original navigation rail and its semantic selection stay untouched.
        known={self.workspace.home,self.app.nav_frame,self.app.paned,self.app.orta_kapsayici,self.app.sag_frame}
        for root in self.app.winfo_children():
            if root not in known and isinstance(root,ctk.CTkFrame) and not getattr(root,'_scs_stale',False):visit(root)
        for record in getattr(self.app,'library_records',[]):
            available=max(120,record.winfo_width()-64)
            widths=[b.cget('font').measure(str(b.cget('text')))+24 for b in record.action_buttons]
            columns=2 if widths and max(widths)*2+8<=available else 1
            for index,b in enumerate(record.action_buttons):
                width=min(available/columns-8,max(100,widths[index]))
                # This pass runs every ~450 ms; only touch geometry that moved.
                info=b.grid_info() if b.winfo_manager()=='grid' else {}
                if str(info.get('row'))!=str(index//columns) or str(info.get('column'))!=str(index%columns):
                    b.grid(row=index//columns,column=index%columns,sticky='w',padx=2,pady=4)
                wrap=max(80,int(width-16))
                if str(b._text_label.cget('wraplength'))!=str(wrap):b._text_label.configure(wraplength=wrap)
                import math
                height=max(36,math.ceil(max(1,widths[index]-24)/max(80,width-16))*20+12)
                if b.cget('width')!=width or b.cget('height')!=height:b.configure(width=width,height=height)
            # Keep hover/selection callbacks; replace the blue ambient painter
            # with a cheap flat border on this opt-in presentation only.
            def paint(palette,record=record):
                # Unconditional configure() redrew every card on each pass
                # (60 cards -> ~50 ms main-thread stall every 450 ms).
                background=p['selection'] if record.light.active else p['panel']
                if record.light.cget('background')!=background:record.light.configure(background=background)
                if record.light.itemcget(record.light.item,'image'):record.light.itemconfigure(record.light.item,image='')
                border=1 if record.selection.get() else 0
                if record.cget('border_width')!=border or record.cget('border_color')!=p['controlborder']:
                    record.configure(border_width=border,border_color=p['controlborder'])
            record.light.paint=paint
            record.light.theme_commands=lambda palette:[]
            paint(p)
        if force:
            visit(self.app.panel_convert)
            if getattr(self.app,'convert_left',None) is not None:visit(self.app.convert_left)

    def press(self,widget):
        if widget.cget('state')!='disabled':
            self.pressed.add(widget);self.passes.clear();self.apply()
            self.app.after(140,lambda:self.release(widget))

    def release(self,widget):
        self.pressed.discard(widget);self.passes.clear();self.apply()
