"""Visible final-sequence timeline over the panel's single SequenceEdits state."""
import math
from bisect import bisect_left
from pathlib import Path
import tkinter as tk
import localized_widgets as ctk
import localization as i18n
import ui_theme as brand
from frame_presentation import duration_label
from edit_icons import icon

class SequenceTimeline(ctk.CTkFrame):
    def __init__(self, parent, owner):
        super().__init__(parent, fg_color=brand.SURFACE, corner_radius=6)
        self.owner=owner;self.scale=60.;self.position=0.;self.selected=None;self.drag=None;self.exact_cursor=None
        self.tool='select';self.snapping=True;self.scrubbing=False;self.resume_play=False;self.auto_timer=None;self.pointer=None;self.manual_pan=False
        self.audio_drag=None;self.selected_audio=None;self.gain_drag=None;self.gain_editor_id=None;self.selection=set()
        self.follow=owner.master.ayarlari_oku().get('edit_follow_playhead',True)
        bar=self.action_bar=ctk.CTkFrame(self,fg_color='transparent');bar.pack(fill='x')
        self.action_title=ctk.CTkLabel(bar,text='Final kurgu',font=ctk.CTkFont(size=12,weight='bold'))
        self.action_title.grid(row=0,column=0,padx=8)
        self.actions={}
        self.action_icons={"▶ / Ⅱ":"play","−":"zoom_out","+":"zoom_in","Sığdır":"fit","Böl":"cut","Sil":"delete","Geri al":"undo","Yinele":"redo"}
        self.icon_states={}
        for label,command in [('▶ / Ⅱ',owner.play_sequence),('−',lambda:self.zoom(.7)),('+',lambda:self.zoom(1.4)),('Sığdır',self.fit),('Böl',self.split),('Sil',self.delete),('Geri al',lambda:self.history(False)),('Yinele',lambda:self.history(True))]:
            button=ctk.CTkButton(bar,text='',image=icon(self.action_icons[label]),width=38,**self.icon_style(),command=command)
            button.grid(row=0,column=len(self.actions)+1,padx=4,pady=6);self.actions[label]=button
        for b in self.actions.values():
            b._canvas.configure(takefocus=1)
            b._canvas.bind('<Return>',lambda e,b=b:b.invoke(),add='+')
            b._canvas.bind('<space>',lambda e,b=b:b.invoke(),add='+')
            b._canvas.bind('<FocusIn>',lambda e,b=b:b.configure(border_width=1,border_color=brand.FOCUS),add='+')
            b._canvas.bind('<FocusOut>',lambda e,b=b:b.configure(border_width=0),add='+')
        self.caption=ctk.CTkLabel(bar,text='',text_color=brand.TEXT_SECONDARY)
        self.caption.grid(row=0,column=9,sticky='e',padx=8)
        from ui_tooltip import Tooltip
        from edit_shortcuts import LABELS
        shortcut_actions={'▶ / Ⅱ':'play','−':'zoom_out','+':'zoom_in','Sığdır':'fit','Böl':'split','Sil':'delete','Geri al':'undo','Yinele':'redo'}
        self.action_tooltips=[Tooltip(button,lambda action=shortcut_actions[label]:i18n.tr(('Duraklat' if self.is_playing() else 'Oynat') if action=='play' else LABELS[action])+'  '+self.owner.master.edit_shortcuts.values[action]) for label,button in self.actions.items()]
        bar.grid_columnconfigure(9,weight=1)
        bar.bind('<Configure>',lambda e:self.layout_actions(),add='+')
        tools=ctk.CTkFrame(self,fg_color='transparent');tools.pack(fill='x')
        self.tool_label=ctk.CTkLabel(tools,text='Seçim aracı',width=105);self.tool_label.pack(side='left',padx=8)
        self.tool_buttons={}
        for label,command in [('↖',lambda:self.set_tool('select')),('✂',lambda:self.set_tool('razor')),('Yakalama',self.toggle_snap)]:
            button=ctk.CTkButton(tools,text='',image=icon({'↖':'select','✂':'cut','Yakalama':'snap'}[label]),width=38,**self.icon_style(),command=command)
            button.pack(side='left',padx=4,pady=(0,6));self.tool_buttons[label]=button
            button._canvas.configure(takefocus=1)
            button._canvas.bind('<Return>',lambda e,b=button:b.invoke(),add='+')
            button._canvas.bind('<space>',lambda e,b=button:b.invoke(),add='+')
            button._canvas.bind('<FocusIn>',lambda e,b=button:b.configure(border_width=1,border_color=brand.FOCUS),add='+')
            button._canvas.bind('<FocusOut>',lambda e,b=button:b.configure(border_width=0),add='+')
        self.tool_tips=[Tooltip(b,lambda label=label:i18n.tr({'↖':'Seçim aracı','✂':'Kesme aracı','Yakalama':'Yakalama'}[label])) for label,b in self.tool_buttons.items()]
        self.snap_label=ctk.CTkLabel(tools,text='Etkin');self.snap_label.pack(side='left')
        self.add_audio=ctk.CTkButton(tools,text='Ses ekle',image=icon('layers'),width=100,command=owner.add_audio,**self.icon_style())
        self.add_audio.pack(side='left',padx=8,pady=(0,6))
        audio_tools=self.audio_tools=ctk.CTkFrame(self,fg_color='transparent');audio_tools.pack(fill='x');self.audio_buttons=[]
        for label,action in [('Sesi ayır',owner.detach_audio),('Ses seviyesi',owner.audio_gain)]:
            self.audio_buttons.append(ctk.CTkButton(audio_tools,text=label,width=110,command=action,**self.icon_style()))
        for label,action in [('Parçaları bağla',lambda:owner.link_selection()),('Bağlantıyı kaldır',lambda:owner.link_selection(True))]:
            button=ctk.CTkButton(audio_tools,text=label,width=120,command=action,**self.icon_style())
            self.audio_buttons.append(button)
            Tooltip(button,'Ctrl ile birden fazla parça seçin.')
        audio_tools.bind('<Configure>',lambda e:self.layout_audio_actions(),add='+')
        self.layout_audio_actions()
        self.gain_editor=ctk.CTkFrame(self,fg_color='transparent')
        ctk.CTkLabel(self.gain_editor,text='Ses seviyesi',width=100).grid(row=0,column=0,padx=(8,12))
        self.gain_slider=ctk.CTkSlider(self.gain_editor,from_=-60,to=0,number_of_steps=600,width=170,command=self.gain_slider_changed)
        self.gain_slider.grid(row=0,column=1,padx=6,sticky='ew')
        self.gain_entry=ctk.CTkEntry(self.gain_editor,width=72)
        self.gain_entry.grid(row=0,column=2,padx=(8,4))
        ctk.CTkLabel(self.gain_editor,text='dB').grid(row=0,column=3)
        ctk.CTkButton(self.gain_editor,text='Uygula',width=74,command=self.apply_gain_editor,**self.icon_style()).grid(row=0,column=4,padx=8)
        ctk.CTkButton(self.gain_editor,text='İptal',width=64,command=self.hide_gain_editor,**self.icon_style()).grid(row=0,column=5,padx=4)
        self.gain_editor.grid_columnconfigure(1,weight=1)
        self.gain_entry.bind('<Return>',lambda e:self.apply_gain_editor())
        self.gain_entry.bind('<Escape>',lambda e:self.hide_gain_editor())
        self.gain_hint=ctk.CTkLabel(self.gain_editor,text='Ses çizgisini yukarı/aşağı sürükleyin · Shift: hassas ayar',text_color=brand.TEXT_SECONDARY,anchor='w',wraplength=600)
        self.gain_hint.grid(row=1,column=0,columnspan=6,sticky='ew',padx=8,pady=(2,8))
        self.follow_button=ctk.CTkCheckBox(tools,text='Oynatma kafasını takip et',command=self.toggle_follow)
        if self.follow:self.follow_button.select()
        self.follow_button.pack(side='right',padx=8)
        self.detail=ctk.CTkLabel(self,text='',anchor='w',height=20,wraplength=700,text_color=brand.TEXT_SECONDARY)
        tracks=self.tracks_frame=ctk.CTkFrame(self,fg_color='transparent');tracks.pack(fill='both',expand=True)
        self.canvas=tk.Canvas(tracks,height=260,highlightthickness=0,bg=brand.BACKGROUND,takefocus=True)
        self.canvas.pack(side='left',fill='both',expand=True,padx=6)
        vertical=ctk.CTkScrollbar(tracks,command=self.canvas.yview);vertical.pack(side='right',fill='y');self.canvas.configure(yscrollcommand=vertical.set)
        scroll=ctk.CTkScrollbar(self,orientation='horizontal',command=self.scroll,height=12)
        scroll.pack(fill='x',padx=6);self.canvas.configure(xscrollcommand=scroll.set)
        self.detail.pack(fill='x',padx=8)
        self.canvas.bind('<Configure>',lambda e:self.draw())
        self.canvas.bind('<Button-1>',self.press);self.canvas.bind('<B1-Motion>',self.motion);self.canvas.bind('<ButtonRelease-1>',self.release)
        self.canvas.bind('<KeyPress>',self.key)
        self.canvas.bind('<MouseWheel>',self.wheel);self.canvas.bind('<Button-4>',self.wheel);self.canvas.bind('<Button-5>',self.wheel)
        self.canvas.bind('<Motion>',self.hover);self.canvas.bind('<FocusOut>',lambda e:self.cancel_gesture())
        self.canvas.bind('<Button-3>',self.context_menu)
        self.canvas.bind('<Destroy>',lambda e:self.cancel_gesture())
        i18n.widgets.add(self)
        self.draw()

    @staticmethod
    def icon_style():
        return {**brand.secondary_style(),'fg_color':'transparent','height':34,'corner_radius':6,'border_width':0,'hover_color':brand.SEPARATION}

    def show_gain_editor(self):
        item=self.audio_track()
        if not item:return
        self.gain_editor_id=item['id'];self.gain_slider.set(item['gain_db'])
        self.gain_slider_changed(item['gain_db'])
        self.gain_hint.configure(text='Ses çizgisini yukarı/aşağı sürükleyin · Shift: hassas ayar',text_color=brand.TEXT_SECONDARY)
        self.gain_editor.pack(fill='x',before=self.tracks_frame,padx=6,pady=(0,6))
        self.gain_entry.focus_set();self.gain_entry.select_range(0,'end')

    def gain_slider_changed(self,value):
        self.gain_entry.delete(0,'end');self.gain_entry.insert(0,f'{float(value):.1f}')

    def hide_gain_editor(self):
        self.gain_editor.pack_forget();self.gain_editor_id=None

    def apply_gain_editor(self):
        if self.owner.busy or self.owner.proxy_busy:return
        item=self.audio_track()
        if not item or item['id']!=self.gain_editor_id:self.hide_gain_editor();return
        try:
            value=float(self.gain_entry.get().strip().replace(',','.'))
            if not math.isfinite(value) or not -60<=value<=0:raise ValueError()
        except ValueError:
            self.gain_hint.configure(text='−60 ile 0 dB arasında bir değer girin.',text_color=brand.DANGER_RED);return
        self.hide_gain_editor()
        if value!=item['gain_db']:self.owner.update_audio(dict(item,gain_db=value))

    @staticmethod
    def gain_y(row,gain):
        return 192+row*64+24-max(-60.,min(0.,gain))*26/60

    def gain_at(self,event):
        x=self.canvas.canvasx(event.x);y=self.canvas.canvasy(event.y)
        for row,item in self.owner.audio_lane_rows():
            a=12+item['start']*self.scale;b=a+item['duration']*self.scale
            if a+9<x<b-9 and abs(y-self.gain_y(row,item['gain_db']))<=4:return row,item
        return None

    def dragged_gain(self,event):
        row,original,origin=self.gain_drag
        step=.1 if getattr(event,'state',0)&1 else 60/26
        return round(max(-60.,min(0.,original['gain_db']+(origin-self.canvas.canvasy(event.y))*step)),1)

    def refresh_language(self):
        self.draw();self.after_idle(self.layout_actions)

    def layout_audio_actions(self):
        columns=2 if self.audio_tools.winfo_width()<560 else 4
        if getattr(self,'_audio_action_columns',None)==columns:return
        self._audio_action_columns=columns
        for i,button in enumerate(self.audio_buttons):button.grid(row=i//columns,column=i%columns,padx=6,pady=4,sticky='w')

    def select_member(self,ref,add=False):
        members=self.owner.link_members(self.owner.member_link(ref)) or {ref}
        if add:
            if ref in self.selection:self.selection.difference_update(members)
            else:self.selection.update(members)
        else:self.selection=members

    def layout_actions(self):
        """Keep translated controls and elapsed time visible at the minimum width."""
        controls=[self.action_title,*self.actions.values()]
        needed=sum(w.winfo_reqwidth()+ (16 if w is self.action_title else 8) for w in controls)
        narrow=needed+self.caption.winfo_reqwidth()+16>self.action_bar.winfo_width()
        self.caption.grid_configure(row=1 if narrow else 0,column=0 if narrow else 9,columnspan=10 if narrow else 1,sticky='e')

    def is_playing(self):
        return bool(self.owner.player and self.owner.player.player.is_playing())

    def availability(self):
        clips=self.owner.clips;valid=self.selected is not None and 0<=self.selected<len(clips)
        split=False
        if clips:
            index,frame=self.current_frame();clip=clips[index];split=clip.start_frame<frame<clip.end_frame
        audio=self.audio_track()
        if audio:valid=True;split=audio['start']+.04<=self.position<=audio['start']+audio['duration']-.04
        return {'▶ / Ⅱ':bool(clips),'−':bool(clips),'+':bool(clips),'Sığdır':bool(clips),'Böl':split,'Sil':valid,'Geri al':bool(self.owner.edits.past),'Yinele':bool(self.owner.edits.future)}

    def context_menu(self,event):
        from edit_shortcuts import LABELS
        self.cancel_gesture();self.canvas.focus_set()
        seconds=(self.canvas.canvasx(event.x)-12)/self.scale
        if 0<=seconds<self.total():self.seek(seconds)
        if hasattr(self,'popup'):self.popup.destroy()
        menu=self.popup=tk.Menu(self,tearoff=False,bg=brand.SURFACE,fg=brand.TEXT_PRIMARY,activebackground=brand.SEPARATION,activeforeground=brand.TEXT_PRIMARY)
        commands=[('split','Böl',self.split),('delete','Sil',self.delete),('undo','Geri al',lambda:self.history(False)),('redo','Yinele',lambda:self.history(True))]
        states=self.availability()
        for action,label,command in commands:
            menu.add_command(label=i18n.tr(LABELS[action]),accelerator=self.owner.master.edit_shortcuts.values[action],command=command,state='normal' if states[label] else 'disabled')
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()
    def scroll(self,*args):
        self.manual_pan=True;self.canvas.xview(*args);self.draw();self.owner.prepare_assets()

    def toggle_follow(self):
        from settings_store import save_settings
        target=bool(self.follow_button.get())
        try:save_settings(self.owner.master.settings_path,{'edit_follow_playhead':target});self.follow=target;self.manual_pan=False
        except (OSError,ValueError):
            (self.follow_button.select if self.follow else self.follow_button.deselect)()

    def follow_position(self):
        if not self.follow or self.manual_pan or self.drag or self.scrubbing:return
        x=12+self.position*self.scale;left=self.canvas.canvasx(0);w=self.canvas.winfo_width()
        if not left<=x<=left+w:
            self.canvas.xview_moveto(max(0,(x-w*.25)/max(w,self.total()*self.scale+24)))
            self.owner.prepare_assets()
    def visible_clips(self):
        left=(self.canvas.canvasx(0)-12)/self.scale;right=(self.canvas.canvasx(self.canvas.winfo_width())-12)/self.scale
        return [self.owner.clips[i] for i,a,b in self.spans() if b>=left and a<=right][:100]
    def spans(self):return list(self.owner.edits.spans())
    def total(self):return self.spans()[-1][2] if self.owner.clips else 0.
    def zoom(self,factor,anchor=None):
        c=self.canvas
        anchor=max(0,min(c.winfo_width(),12+self.position*self.scale-c.canvasx(0))) if anchor is None else anchor
        time=(c.canvasx(anchor)-12)/self.scale
        self.scale=max(.1,min(100000,self.scale*factor));self.draw()
        width=max(c.winfo_width(),self.total()*self.scale+24)
        c.xview_moveto(max(0,(12+time*self.scale-anchor)/width));self.draw();self.owner.prepare_assets()

    def wheel(self,event):
        from edit_shortcuts import chord,alt_mask
        amount=(1 if event.num==4 else -1) if getattr(event,'num',None) in (4,5) else event.delta/120
        if not amount:return 'break'
        bindings=self.owner.master.edit_shortcuts
        if chord(event,True)==bindings.values['zoom_wheel']:self.zoom(1.2**max(-4,min(4,amount)),event.x)
        elif not event.state&(4|alt_mask()):
            self.manual_pan=True
            width=max(self.canvas.winfo_width(),self.total()*self.scale+24)
            self.canvas.xview_moveto((self.canvas.canvasx(0)-amount*45)/width);self.draw();self.owner.prepare_assets()
        return 'break'

    def key(self,event):
        if event.keysym=='Escape':self.cancel_gesture();return 'break'
        if getattr(self.owner.master,'settings_drawer',None) is not None:return
        action=self.owner.master.edit_shortcuts.match(event)
        commands={'select':lambda:self.set_tool('select'),'razor':lambda:self.set_tool('razor'),'play':self.owner.play_sequence,'previous':lambda:self.step(-1),'next':lambda:self.step(1),'start':lambda:self.seek(0),'end':lambda:self.seek(self.total()),'split':self.split,'delete':self.delete,'undo':lambda:self.history(False),'redo':lambda:self.history(True),'snap':self.toggle_snap,'zoom_in':lambda:self.zoom(1.25),'zoom_out':lambda:self.zoom(.8),'fit':self.fit,'move_left':lambda:self.move_selected(-1),'move_right':lambda:self.move_selected(1)}
        if action in commands:commands[action]();return 'break'

    def move_selected(self,delta):
        if self.selected is not None:self.owner.move_clip(self.selected,delta)

    def set_tool(self,tool):
        self.cancel_gesture();self.tool=tool;self.tool_label.configure(text='Kesme aracı' if tool=='razor' else 'Seçim aracı');self.canvas.configure(cursor='crosshair' if tool=='razor' else 'arrow')

    def toggle_snap(self):self.snapping=not self.snapping;self.snap_label.configure(text='Etkin' if self.snapping else 'Kapalı')

    def hover(self,event):
        self.canvas.delete('blade')
        if self.tool=='select' and not (self.audio_drag or self.drag or self.gain_drag):
            hit=self.gain_at(event)
            self.canvas.configure(cursor='sb_v_double_arrow' if hit else 'arrow')
            if hit:self.detail.configure(text=i18n.Message('Ses seviyesi: {0} dB · Yukarı/aşağı sürükleyin',f"{hit[1]['gain_db']:g}"))
        if self.tool=='razor' and event.y>=32:
            x=self.canvas.canvasx(event.x);self.canvas.create_line(x,30,x,self.canvas.winfo_height(),fill=brand.BRAND_ORANGE,tags='blade')

    def cancel_gesture(self):
        if self.auto_timer:
            try:self.after_cancel(self.auto_timer)
            except tk.TclError:pass
        had_gain=self.gain_drag is not None
        self.auto_timer=None;self.drag=None;self.audio_drag=None;self.gain_drag=None;self.scrubbing=False;self.resume_play=False
        try:self.canvas.delete('drop','ghost');self.canvas.grab_release()
        except tk.TclError:pass
        if had_gain and self.canvas.winfo_exists():self.draw()

    def autoscroll(self):
        self.auto_timer=None
        if not self.pointer or not (self.drag or self.scrubbing):return
        x,y=self.pointer;w=self.canvas.winfo_width()
        if x<20 or x>w-20:
            self.canvas.xview_scroll(-1 if x<20 else 1,'units')
            from types import SimpleNamespace
            self.motion(SimpleNamespace(x=x,y=y))
        self.auto_timer=self.after(40,self.autoscroll)
    def fit(self):self.scale=max(.1,(self.canvas.winfo_width()-30)/max(.01,self.total()));self.draw();self.owner.prepare_assets()
    def draw(self):
        c=self.canvas;c.delete('all');spans=self.spans();total=self.total()
        height=max(240,c.winfo_height(),192+64*(1+max((r for r,t in self.owner.audio_lane_rows()),default=-1))+10);width=max(c.winfo_width(),total*self.scale+24);c.configure(scrollregion=(0,0,width,height))
        tick=10**math.floor(math.log10(max(.001,80/self.scale)))
        if tick*self.scale<40:tick*=5
        left=max(0,c.canvasx(0)/self.scale);right=min(total,(c.canvasx(c.winfo_width())+20)/self.scale)
        for n in range(max(0,int(left/tick)),int(right/tick)+2):
            x=12+n*tick*self.scale;c.create_line(x,20,x,28,fill=brand.TEXT_SECONDARY)
            c.create_text(x+2,10,text=duration_label(n*tick),fill=brand.TEXT_SECONDARY,anchor='w',font=('TkDefaultFont',9))
        if not spans:c.create_text(15,65,anchor='w',text=i18n.tr('Videolar ekleyin ve Kesit Ekle ile kurguyu oluşturun.'),fill=brand.TEXT_SECONDARY)
        for index,start,end in spans:
            x1=12+start*self.scale;x2=12+end*self.scale
            if x2<c.canvasx(0) or x1>c.canvasx(c.winfo_width()):continue
            clip=self.owner.clips[index];source=self.owner.edits.sources[clip.source_id]
            bottom=104
            c.create_rectangle(x1,32,x2,bottom,fill=brand.SURFACE,outline=brand.BRAND_ORANGE if ('video',index) in self.selection or index==self.selected and not self.selection else brand.SEPARATION,width=2)
            name=Path(self.owner.records.get(clip.source_id,{}).get('path',source.path)).name
            label=f'V1 · {"↔ " if clip.link_id else ""}{index+1}. {name} · {duration_label(end-start)}'
            count=max(0,int((x2-x1-12)/6.5))
            if count>2:c.create_text(x1+6,48,text=label if len(label)<=count else label[:count-1]+'…',anchor='w',fill=brand.TEXT_PRIMARY,font=('TkDefaultFont',10))
            assets=self.owner.asset_cache.get(clip)
            if assets:
                image,wave=assets
                thumbnail_visible=bool(image and x2-x1>90 and 59+image.height()<=bottom-4)
                if thumbnail_visible:c.create_image(x1+8,59,image=image,anchor='nw')
            c.create_line(x1+3,57,x1+3,bottom-4,fill=brand.ORANGE_HOVER,width=2);c.create_line(x2-3,57,x2-3,bottom-4,fill=brand.ORANGE_HOVER,width=2)
        # Linked source audio is a real separate lane, never hidden behind thumbnails.
        c.create_text(c.canvasx(0)+16,112,text='A1 · '+i18n.tr('Kaynak sesi'),anchor='w',fill=brand.TEXT_SECONDARY,font=('TkDefaultFont',9))
        for index,start,end in spans:
            x1=12+start*self.scale;x2=12+end*self.scale
            if x2<c.canvasx(0) or x1>c.canvasx(c.winfo_width()):continue
            clip=self.owner.clips[index];source=self.owner.edits.sources[clip.source_id]
            if clip.audio_muted or not source.has_audio:continue
            c.create_rectangle(x1,125,x2,183,fill=brand.SURFACE_RAISED,outline=brand.BRAND_ORANGE if index==self.selected else brand.SEPARATION,tags='source_audio')
            assets=self.owner.asset_cache.get(clip)
            if source.has_audio and not clip.audio_muted:
                wave=assets[1] if assets else ()
                self.draw_wave(x1+5,x2-5,154,23,wave,'source_wave')
                if not wave and x2-x1>90:c.create_text(x1+8,154,text=i18n.tr('Ses dalgası hazırlanıyor…') if assets is None else i18n.tr('Ses dalgası kullanılamıyor'),anchor='w',fill=brand.TEXT_SECONDARY)
            for edge in (x1+3,x2-3):c.create_line(edge,129,edge,179,fill=brand.TEXT_SECONDARY)
        for row,audio in self.owner.audio_lane_rows():
            a=12+audio['start']*self.scale;b=a+audio['duration']*self.scale;y=192+row*64
            selected=('audio',audio['id']) in self.selection or audio['id']==self.selected_audio
            c.create_rectangle(a,y,b,y+54,fill=brand.SURFACE,outline=brand.ORANGE_HOVER if selected else brand.SEPARATION,width=2)
            label=f"A{row+2} · {'↔ ' if audio.get('link_id') else ''}{Path(audio['path']).name} · {audio['gain_db']:g} dB"
            limit=max(0,int((b-a-12)/6.5))
            if limit>3:c.create_text(a+6,y+11,text=label if len(label)<=limit else label[:limit-1]+'…',anchor='w',fill=brand.TEXT_PRIMARY)
            entry=self.owner.track_waves.get(audio['id'])
            self.draw_wave(a+5,b-5,y+36,14,entry[1] if entry else (), 'music_wave')
            level=audio['gain_db']
            if self.gain_drag and self.gain_drag[1]['id']==audio['id']:level=getattr(self,'gain_preview',level)
            gy=self.gain_y(row,level)
            if b-a>20:
                c.create_line(a+9,gy,b-9,gy,fill=brand.BACKGROUND,width=4,tags='gain_line')
                c.create_line(a+9,gy,b-9,gy,fill=brand.BRAND_ORANGE if selected else brand.TEXT_PRIMARY,width=1,tags='gain_line')
            for edge in (a+3,b-3):c.create_line(edge,y+5,edge,y+50,fill=brand.ORANGE_HOVER,width=2)
        x=12+self.position*self.scale;c.create_line(x,22,x,height,fill=brand.BRAND_ORANGE,width=2)
        c.create_polygon(x-5,20,x+5,20,x,28,fill=brand.BRAND_ORANGE)
        self.caption.configure(text=duration_label(self.position)+' / '+duration_label(total))
        self.action_icons['▶ / Ⅱ']='pause' if self.is_playing() else 'play'
        for name,active in (('↖',self.tool=='select'),('✂',self.tool=='razor'),('Yakalama',self.snapping)):
            button=self.tool_buttons[name]
            button.configure(image=icon({'↖':'select','✂':'cut','Yakalama':'snap'}[name],active=active))
        if self.gain_editor_id and self.gain_editor_id!=self.selected_audio:self.hide_gain_editor()
        for label,enabled in self.availability().items():
            state='normal' if enabled else 'disabled'
            image_key=(self.action_icons[label],not enabled)
            if self.icon_states.get(label)!=image_key:
                self.actions[label].configure(image=icon(*image_key));self.icon_states[label]=image_key
            if self.actions[label].cget('state')!=state:self.actions[label].configure(state=state)

    def draw_wave(self,left,right,mid,amplitude,peaks,tag):
        if right<=left or not peaks:return
        # Peaks are measured amplitudes, not decorative placeholder shapes.
        step=(right-left)/len(peaks)
        ceiling=max(max(peaks),.001)
        self.canvas.create_line(left,mid,right,mid,fill=brand.SEPARATION,tags=tag)
        for n,value in enumerate(peaks):
            x=left+(n+.5)*step
            h=min(1.,max(0.,value)/ceiling)*amplitude
            self.canvas.create_line(x,mid-h,x,mid+h,fill=brand.TEXT_SECONDARY,width=max(1,min(3,step)),tags=tag)

    def seek(self,seconds):
        if not self.owner.clips:return
        self.position=max(0,min(seconds,self.total()));index,frame=self.owner.edits.locate(self.position)
        self.exact_cursor=(self.owner.edits.clips,self.position,index,frame)
        self.selected=index;self.owner.sequence_preview(index,frame);self.draw()
        clip=self.owner.clips[index];source=self.owner.edits.sources[clip.source_id]
        from frame_presentation import frame_label
        self.detail.configure(text=i18n.Message('{0} · {1} → {2} · {3}',Path(source.path).name,frame_label(source.pts,clip.start_frame),frame_label(source.pts,clip.end_frame-1),duration_label(source.boundary(clip.end_frame)-source.boundary(clip.start_frame))))
    def press(self,event):
        if self.owner.busy or self.owner.proxy_busy:return
        self.canvas.focus_set();x=self.canvas.canvasx(event.x);t=max(0,(x-12)/self.scale)
        if not self.owner.clips:return
        y=self.canvas.canvasy(event.y)
        if y>=192:
            row=int((y-192)//64);audio=next((a for r,a in self.owner.audio_lane_rows() if r==row and a['start']-.02<=t<=a['start']+a['duration']+.02),None)
            if audio:
                a=12+audio['start']*self.scale;b=a+audio['duration']*self.scale
                if a-6<=x<=b+6:
                    self.selected_audio=audio['id']
                    self.select_member(('audio',audio['id']),bool(getattr(event,'state',0)&4))
                    if getattr(event,'state',0)&4:self.draw();return
                    if self.tool=='razor':
                        if self.owner.linked_edit_guard(('audio',audio['id'])):return
                        self.position=t;self.owner.split_audio();return
                    hit=self.gain_at(event)
                    if hit:
                        self.hide_gain_editor();self.gain_drag=(hit[0],dict(audio),y);self.gain_preview=audio['gain_db']
                        self.canvas.grab_set();self.draw();return
                    self.audio_drag=('in' if abs(x-a)<8 else 'out' if abs(x-b)<8 else 'move',x,dict(audio))
                    if self.audio_drag[0]!='move' and self.owner.linked_edit_guard(('audio',audio['id'])):
                        self.audio_drag=None;return
                    self.canvas.grab_set();self.draw()
            return
        if y>=30:self.selected_audio=None
        # The ruler owns the playhead; clip edges below it must remain draggable
        # even when the playhead sits exactly on the OUT boundary.
        if y<30:
            boundaries=[0.]+[b for _,a,b in self.spans()]
            nearest=min(boundaries,key=lambda v:abs(v-t))
            if self.snapping and abs(nearest-t)*self.scale<=6:t=nearest
            self.resume_play=bool(self.owner.player and self.owner.player.player.is_playing())
            self.scrubbing=True;self.drag=None;self.seek(t);self.canvas.grab_set();self.pointer=(event.x,event.y);self.auto_timer=self.after(40,self.autoscroll);return
        if y>183:return
        if t>=self.total():return
        index,_=self.owner.edits.locate(t);self.select_member(('video',index),bool(getattr(event,'state',0)&4))
        if getattr(event,'state',0)&4:self.selected=index;self.draw();return
        if self.tool=='razor':
            self.seek(t);self.split();return
        self.seek(t);index=self.selected;_,start,end=self.spans()[index]
        mode='in' if abs(x-(12+start*self.scale))<8 else 'out' if abs(x-(12+end*self.scale))<8 else 'move'
        if mode!='move' and self.owner.linked_edit_guard(('video',index)):return
        self.drag=(index,mode,x,self.owner.clips[index])
        self.canvas.grab_set();self.pointer=(event.x,event.y);self.auto_timer=self.after(40,self.autoscroll)
    def motion(self,event):
        self.pointer=(event.x,event.y)
        if self.gain_drag:
            self.gain_preview=self.dragged_gain(event);self.draw()
            self.detail.configure(text=i18n.Message('Ses seviyesi: {0} dB · Yukarı/aşağı sürükleyin',f'{self.gain_preview:g}'))
            return
        if self.audio_drag:
            value=self.audio_range(self.canvas.canvasx(event.x))
            self.canvas.delete('ghost')
            a=12+value['start']*self.scale;b=a+value['duration']*self.scale
            row=next((i for i,t in self.owner.audio_lane_rows() if t['id']==value['id']),0);y=192+row*64
            self.canvas.create_rectangle(a,y,b,y+54,outline=brand.ORANGE_HOVER,width=2,tags='ghost')
            self.detail.configure(text=duration_label(value['start'])+' → '+duration_label(value['start']+value['duration']))
            return
        if self.scrubbing:
            self.seek((self.canvas.canvasx(event.x)-12)/self.scale);return
        if not self.drag:return
        x=self.canvas.canvasx(event.x);self.canvas.delete('drop','ghost')
        if abs(x-self.drag[2])<5:return
        if self.drag[1]=='move':
            spans=self.spans();t=max(0,(x-12)/self.scale)
            index=self.drag[0];_,start,end=spans[index]
            left=12+start*self.scale+x-self.drag[2]
            self.canvas.create_rectangle(left,32,left+(end-start)*self.scale,max(90,self.canvas.winfo_height())-10,
                                         fill=brand.BRAND_ORANGE,stipple='gray25',outline=brand.ORANGE_HOVER,tags='ghost')
            slot=sum(t>(a+b)/2 for _,a,b in spans)
            x=12+(spans[slot][1] if slot<len(spans) else self.total())*self.scale
        else:
            index,mode,origin,clip=self.drag
            _,start,end=self.spans()[index]
            left=12+start*self.scale;right=12+end*self.scale
            if mode=='out':right=max(left+1,x)
            else:left=min(right-1,x)
            self.canvas.create_rectangle(left,32,right,max(90,self.canvas.winfo_height())-10,
                                         outline=brand.ORANGE_HOVER,width=2,tags='ghost')
            self.canvas.create_text(left+6,48,text=duration_label((right-left)/self.scale),anchor='w',fill=brand.TEXT_PRIMARY,tags='ghost')
        self.canvas.create_line(x,25,x,105,fill=brand.REORDER_GREEN,width=3,tags='drop')
    def release(self,event):
        if self.gain_drag:
            original=self.gain_drag[1];value=self.dragged_gain(event);self.cancel_gesture()
            if value!=original['gain_db']:self.owner.update_audio(dict(original,gain_db=value))
            return
        if self.audio_drag:
            original=self.audio_drag[2];mode=self.audio_drag[0]
            changed=abs(self.canvas.canvasx(event.x)-self.audio_drag[1])>=5
            value=self.audio_range(self.canvas.canvasx(event.x));self.cancel_gesture()
            if changed:
                if mode!='move' or not self.owner.move_linked_audio(original,value):self.owner.update_audio(value)
            return
        if self.scrubbing:
            resume=self.resume_play;self.seek((self.canvas.canvasx(event.x)-12)/self.scale);self.cancel_gesture()
            if resume and self.owner.player:
                self.owner.player.seek(self.position);self.owner.playback_surface.place(relx=0,rely=0,relwidth=1,relheight=1);self.owner.player.player.set_pause(0)
            return
        if not self.drag:return
        index,mode,origin,clip=self.drag;self.drag=None;x=self.canvas.canvasx(event.x)
        self.cancel_gesture()
        try:
            if abs(x-origin)<5:return
            if mode=='move':
                t=max(0,(x-12)/self.scale);spans=self.spans();destination=sum(t>(a+b)/2 for _,a,b in spans)
                destination-=destination>index;destination=max(0,min(len(spans)-1,destination))
                offset=self.position-spans[index][1]
                self.owner.move_linked_video(index,destination);destination=self.selected
                self.position=self.spans()[destination][1]+offset
            else:
                source=self.owner.edits.sources[clip.source_id];edge=clip.start_frame if mode=='in' else clip.end_frame
                playhead=12+self.position*self.scale
                if self.snapping and abs(x-playhead)<=6:x=playhead
                desired=source.boundary(edge)+(x-origin)/self.scale
                if mode=='out' and desired>source.end_pts and getattr(self.owner,'extend_photo',lambda *_:False)(index,desired):return
                points=(*source.pts,source.end_pts);frame=bisect_left(points,desired)
                frame=min(len(points)-1,frame)
                if frame and abs(points[frame-1]-desired)<abs(points[frame]-desired):frame-=1
                self.owner.edits.trim(index,min(clip.end_frame-1,frame) if mode=='in' else clip.start_frame, max(clip.start_frame+1,frame) if mode=='out' else clip.end_frame)
            self.owner.refresh_sequence()
        finally:self.canvas.delete('drop');self.draw()
    def split(self):
        if self.selected_audio:
            if not self.owner.linked_edit_guard(('audio',self.selected_audio)):return self.owner.split_audio()
            return
        if not self.owner.clips:return
        index,frame=self.current_frame()
        if self.owner.linked_edit_guard(('video',index)):return
        try:self.owner.edits.split(index,frame)
        except ValueError:return
        self.owner.refresh_sequence()
    def audio_track(self):
        return next((t for t in self.owner.audio_entries() if t['id']==self.selected_audio),None)

    def audio_range(self,x):
        mode,origin,original=self.audio_drag
        value=dict(original);delta=(x-origin)/self.scale
        minimum=max(.04,value.get('fade_in',0)+value.get('fade_out',0))
        if mode=='in':
            delta=max(-min(value['start'],value.get('source_start',0)),min(delta,value['duration']-minimum))
            value['start']+=delta;value['source_start']=value.get('source_start',0)+delta;value['duration']-=delta
        elif mode=='out':
            maximum=self.total()-value['start']
            source_duration=self.owner.audio_durations.get(value['id'])
            if source_duration is not None:maximum=min(maximum,source_duration-value.get('source_start',0))
            # Final preparation still independently checks the file and endpoint.
            value['duration']=max(minimum,min(value['duration']+delta,maximum))
        else:value['start']=max(0,min(value['start']+delta,self.total()-value['duration']))
        return value
    def delete(self):
        if self.selected_audio:
            if not self.owner.linked_edit_guard(('audio',self.selected_audio)):return self.owner.delete_audio()
            return
        if self.selected is not None and self.selected<len(self.owner.clips):self.owner.delete_clip(self.selected)
    def history(self,redo):
        (self.owner.edits.redo if redo else self.owner.edits.undo)();self.owner.refresh_sequence()
    def current_frame(self):
        if self.exact_cursor and self.exact_cursor[:2]==(self.owner.edits.clips,self.position):
            return self.exact_cursor[2:]
        return self.owner.edits.locate(min(self.position,self.total()))
    def step(self,delta):
        if not self.owner.clips:return
        index,frame=self.current_frame()
        clip=self.owner.clips[index];spans=self.spans();frame+=delta
        if frame>=clip.end_frame and index+1<len(spans):index+=1;clip=self.owner.clips[index];frame=clip.start_frame
        elif frame<clip.start_frame and index>0:index-=1;clip=self.owner.clips[index];frame=clip.end_frame-1
        frame=max(clip.start_frame,min(clip.end_frame-1,frame));source=self.owner.edits.sources[clip.source_id]
        self.position=spans[index][1]+source.boundary(frame)-source.boundary(clip.start_frame)
        self.exact_cursor=(self.owner.edits.clips,self.position,index,frame)
        self.selected=index;self.owner.sequence_preview(index,frame);self.draw()
