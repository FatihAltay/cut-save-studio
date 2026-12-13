"""Modern URL exact navigation; original frame index and libVLC remain shared."""
import bisect,time,queue,tkinter as tk
from PIL import Image,ImageTk
import localized_widgets as ctk
from localization import RawText
from frame_presentation import frame_label
from url_preview_frames import PreviewFrames,PositionHistory
from ui_tooltip import Tooltip
import ui_theme as brand

class PreviewNavigation:
    def navigation_init(self):
        self.frames=None;self.exact=None;self.current_frame=0;self.history=PositionHistory()
        self.audio_preview=None;self.audio_timer=None;self.detail_timer=None;self.large_preview=False
        self.user_playing=False
        self.scrub_sound=tk.BooleanVar(value=True);self.displayed_frame=None;self.nav_buttons=[]
        self.still=tk.Label(self.surface,bg='black',fg='white',text='');self.still_image=None;self.display_image=None
        self.surface.bind('<Configure>',lambda e:self.resize_still(),add='+')
        self.preview_caption=ctk.CTkLabel(self.viewer,text='');self.preview_caption.pack(fill='x')
    def navigation_controls(self,parent):
        from desktop_url_panel import text
        self.controls=ctk.CTkFrame(parent,fg_color='transparent');self.controls.pack(pady=12)
        import seek_preferences
        self.seek_step=seek_preferences.get()
        actions=[('|◀','first',lambda:self.navigate(0)),('−1s','back_second',lambda:self.jump(-self.seek_step)),('‹','back_frame',lambda:self.step_frame(-1)),('▶Ⅱ','play',self.play),('›','next_frame',lambda:self.step_frame(1)),('+1s','next_second',lambda:self.jump(self.seek_step)),('▶|','last',lambda:self.navigate(len(self.exact.pts)-1) if self.exact else None),('♪','mute',self.mute)]
        for symbol,key,fn in actions:
            b=ctk.CTkButton(self.controls,text=RawText(symbol),width=46,height=36,fg_color=brand.SURFACE_RAISED,hover_color=brand.SEPARATION,text_color=brand.TEXT_PRIMARY,font=ctk.CTkFont(size=16),command=lambda f=fn:(self.timeline.focus_set(),f()))
            b.grid(row=0,column=len(self.nav_buttons),padx=4,pady=3);Tooltip(b,lambda k=key:self.navigation_tip(k,text));self.nav_buttons.append(b)
        self.apply_seek_step(self.seek_step)
        # Arrow keys anywhere in the window (not while typing in a field).
        top=self.winfo_toplevel()
        for sequence in ('<KeyPress-Left>','<KeyPress-Right>'):top.bind(sequence,self.window_arrow,add='+')
        extras=ctk.CTkFrame(parent,fg_color='transparent');extras.pack(pady=(0,8))
        self.sound_check=ctk.CTkCheckBox(extras,text=text('scrub_sound'),variable=self.scrub_sound,command=self.stop_audio,font=ctk.CTkFont(size=14));self.sound_check.pack(side='left',padx=10)
        self.text_widgets.append((self.sound_check,'scrub_sound'))
        self.btn(extras,'enlarge',self.toggle_preview).pack(side='left',padx=10)
        for widget in (self.surface,self.still):widget.configure(takefocus=True);widget.bind('<Button-1>',lambda e:e.widget.focus_set())
        for widget in (self.surface,self.still,self.timeline):widget.bind('<KeyPress>',self.navigation_key,add='+')
        self.timeline.on_gesture=self.save_position;self.timeline.on_settle=self.settle_frame
        self.navigation_enabled(False)
    def apply_seek_step(self,seconds):
        """Jump distance for the buttons and arrow keys (Settings -> Önizlemede atlama)."""
        import seek_preferences
        self.seek_step=float(seconds);value=seek_preferences.label(seconds)
        if len(self.nav_buttons)>5:
            self.nav_buttons[1].configure(text=RawText(f'−{value}s'));self.nav_buttons[5].configure(text=RawText(f'+{value}s'))
            width=max(46,14+9*len(value)+18)
            for i in (1,5):self.nav_buttons[i].configure(width=width)
    def navigation_tip(self,key,text):
        import seek_preferences,localization
        if key not in ('back_second','next_second','back_frame','next_frame'):return text(key)
        from localization import Message
        value=seek_preferences.label(self.seek_step)
        tips={'back_second':Message('−{0} saniye · ←',value),'next_second':Message('+{0} saniye · →',value),
              'back_frame':'Önceki kare · Shift+←','next_frame':'Sonraki kare · Shift+→'}
        return RawText(localization.tr(tips[key]))
    def window_arrow(self,event):
        """Arrow keys anywhere in the window move the preview, unless a text field has focus."""
        if not self.exact or not self.cut_mode or not self.winfo_ismapped():return
        focus=self.focus_get()
        if focus is not None and focus.winfo_class() in ('Entry','TEntry','Text','Spinbox','TCombobox','Listbox'):return
        if focus in (self.surface,self.still,self.timeline):return  # handled by navigation_key
        return self.navigation_key(event)
    def navigation_enabled(self,ready):
        for i,b in enumerate(self.nav_buttons):
            if not b.winfo_exists():continue
            b.configure(state='normal' if ready or (self.player and i in (3,7)) else 'disabled')
        for entry in getattr(self,'time_entries',[]):
            if entry.winfo_exists():entry.configure(state='normal' if ready else 'disabled')
        for widget,key in self.text_widgets:
            if key in ('add','new_range','preview_cut') and widget.winfo_exists():widget.configure(state='normal' if ready else 'disabled')
    def toggle_preview(self):
        self.large_preview=not self.large_preview;self.layout(None)
        self.after_idle(self.resize_still)
    def resize_still(self):
        if self.display_image is None or not self.still.winfo_exists():return
        im=self.display_image.copy()
        im.thumbnail((max(1,self.surface.winfo_width()),max(1,self.surface.winfo_height())),Image.Resampling.LANCZOS)
        self.still_image=ImageTk.PhotoImage(im);self.still.configure(image=self.still_image,text='')
    def save_position(self):
        if self.exact:
            if self.player and self.player.player.is_playing():self.current_frame=self.frame_at(self.player.tick())
            self.history.save(self.current_frame)
    def frame_at(self,seconds):
        pts=self.exact.pts;absolute=seconds+pts[0]
        i=bisect.bisect_left(pts,absolute)
        if i>=len(pts):return len(pts)-1
        if i and absolute-pts[i-1]<=pts[i]-absolute:return i-1
        return i
    def relative(self,frame):return self.exact.boundary(frame)-self.exact.pts[0]
    def navigate(self,frame,record=True,fast=False,audition=True):
        if not self.exact:return
        if record:self.save_position()
        self.current_frame=max(0,min(len(self.exact.pts)-1,int(frame)));self.stop()
        self.timeline.playhead=self.current_frame;self.timeline.ciz()
        from desktop_url_panel import text
        self.display_image=None;self.still.configure(image='',text=str(text('frame_loading')));self.still.place(relx=.5,rely=.5,anchor='center',relwidth=1,relheight=1)
        self.preview_caption.configure(text=frame_label(self.exact.pts,self.current_frame))
        if audition:self.queue_audio()
        self.request_started=time.monotonic();self.request_serial=self.frames.request(self.current_frame,fast)
        if self.detail_timer:self.after_cancel(self.detail_timer);self.detail_timer=None
        if fast:self.detail_timer=self.after(140,self.settle_frame)
    def settle_frame(self):
        self.detail_timer=None
        if self.frames and self.exact:self.request_serial=self.frames.request(self.current_frame,False)
    def timeline_seek(self,frame):self.navigate(frame,record=False,fast=True)
    def step_frame(self,delta):self.navigate(self.current_frame+delta)
    def jump(self,seconds):
        if self.exact:self.navigate(self.frame_at(self.relative(self.current_frame)+seconds))
    def navigation_key(self,event):
        if not self.exact:return
        if event.state&4 and event.keysym.lower()=='z':
            n=self.history.undo()
            if n is not None:self.navigate(n,record=False)
        # Arrows jump by the chosen step; Shift or Ctrl + arrow moves one frame.
        elif event.keysym=='Left':self.step_frame(-1) if event.state&(1|4) else self.jump(-self.seek_step)
        elif event.keysym=='Right':self.step_frame(1) if event.state&(1|4) else self.jump(self.seek_step)
        elif event.keysym=='Home':self.navigate(0)
        elif event.keysym=='End':self.navigate(len(self.exact.pts)-1)
        elif event.keysym=='space':self.play()
        else:return
        return 'break'
    def start_frames(self,path):
        self.exact=None;self.navigation_enabled(False);self.timeline.set_duration(0)
        self.frames=PreviewFrames(path,self.session.root/'preview-logs' if self.session else __import__('pathlib').Path(path).parent/'preview-logs')
        if self.session:self.session.preview_done=self.frames.done
        self.audio_preview=self.player.instance.media_player_new() if self.player else None
    def stop_audio(self):
        if self.audio_timer:self.after_cancel(self.audio_timer);self.audio_timer=None
        if self.audio_preview:self.audio_preview.stop()
    def queue_audio(self):
        self.stop_audio()
        if not self.scrub_sound.get() or not self.exact or not self.exact.has_audio:return
        wanted=self.current_frame
        def play():
            self.audio_timer=None
            if not self.player or not self.audio_preview or wanted!=self.current_frame:return
            start=self.relative(wanted);end=min(self.relative(len(self.exact.pts)),start+.22)
            media=self.player.instance.media_new(self.player.path)
            for option in ('no-video','file-caching=80',f'start-time={start:.6f}',f'stop-time={end:.6f}'):media.add_option(':'+option)
            self.audio_preview.set_media(media);media.release();self.audio_preview.audio_set_mute(self.muted);self.audio_preview.play()
        self.audio_timer=self.after(70,play)
    def release_frames(self):
        self.stop_audio()
        if self.detail_timer:self.after_cancel(self.detail_timer);self.detail_timer=None
        if self.audio_preview:self.audio_preview.release();self.audio_preview=None
        if self.frames:self.frames.close();self.frames=None
        self.exact=None;self.displayed_frame=None;
        if self.still.winfo_exists():self.still.place_forget()
        self.still_image=None;self.display_image=None
        self.history=PositionHistory()
        if self.winfo_exists():self.navigation_enabled(False)
    def poll_frames(self):
        if not self.frames:return
        from desktop_url_panel import text
        try:
            while True:
                kind,serial,value=self.frames.events.get_nowait()
                if kind=='ready':
                    playing=self.user_playing
                    self.exact=value;self.model.duration=self.relative(len(value.pts));self.timeline.set_duration(len(value.pts));self.navigation_enabled(True)
                    start,end=0,len(value.pts)
                    if self.selected in self.model.cuts:
                        cut=self.model.cuts[self.selected];start=self.frame_at(cut['start_seconds']);end=len(value.pts) if cut['end_seconds']>=self.model.duration-.00051 else self.frame_at(cut['end_seconds'])
                    for cut in self.model.cuts.values():
                        a=self.frame_at(cut['start_seconds']);b=len(value.pts) if cut['end_seconds']>=self.model.duration-.00051 else self.frame_at(cut['end_seconds'])
                        cut.update(start_seconds=self.relative(a),end_seconds=self.relative(max(a+1,b)))
                    self.current_frame=start;self.range_changed(start,max(start+1,end))
                    if playing:self.current_frame=self.frame_at(self.player.tick())
                    else:self.navigate(start,record=False,audition=False)
                elif kind=='image' and serial==self.frames.serial:
                    n,im,exact,elapsed=value
                    self.last_preview_measurement={'frame':n,'exact':exact,'decode_seconds':elapsed,'request_to_ui_seconds':time.monotonic()-getattr(self,'request_started',time.monotonic())}
                    self.display_image=im;self.resize_still()
                    self.displayed_frame=(n,exact);self.preview_caption.configure(text=frame_label(self.exact.pts,n) if exact else text('approximate'))
                elif kind=='error':self.preview_caption.configure(text=text('frame_error'))
        except queue.Empty:pass
