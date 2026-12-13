"""Independent local-source Edit workspace; workers never call Tk."""
import ui_theme as brand
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import queue, threading, uuid
from dataclasses import replace
from PIL import Image, ImageTk
import localized_widgets as ctk
from tkinter import filedialog
import tkinter as tk
from fractions import Fraction
from localized_dialogs import messagebox
from localization import Message, RawText, tr
from timeline import CinematicSaberTimeline
from frame_extract import prepare_source, timecode, compact_timecode
from frame_presentation import frame_label,frame_input,parse_frame_input,duration_label,duration_message
from ui_theme import primary_style,secondary_style,text_action_style,DANGER_RED,BRAND_ORANGE
from reorder_visual import mark_drag,insertion_line,confirm_drop
from runtime_paths import media_engine
from edit_models import EditClip, EditPlan, EditOutput
from sequence_editing import SequenceEdits
from sequence_timeline import SequenceTimeline
from edit_engine import EditRenderer, RenderCancelled, source_from_index, capabilities,LOSSLESS_AUDIO,FIXED_QUALITY_VIDEO,audio_bitrates


from desktop_audio_tracks import AudioTracks
from desktop_clip_links import ClipLinks

class EditPanel(AudioTracks,ClipLinks,ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(parent, fg_color=brand.BACKGROUND, corner_radius=0)
        self.photo_preparers=[];self.records = {}; self.current = None; self.edits = SequenceEdits({})
        self.events = queue.Queue(); self.preview_serial = 0; self.closed = False
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='edit-preview')
        self.busy = False; self.renderer = None; self.available = {}
        self.native_layers=None;self.layer_config=None;self.layer_canvas=None;self.layer_dialog=None
        self.asset_executor=ThreadPoolExecutor(max_workers=2,thread_name_prefix='sequence-assets')
        self.audio_durations={};self.track_waves={};self.track_wave_pending=set();self.pending_audio_clips=None
        self.edits.read_extra=self.audio_snapshot;self.edits.write_extra=self.restore_audio
        self.music_wave=();self.music_wave_key=None;self.music_wave_pending=None
        self.asset_cache={};self.asset_pending=set();self.asset_cancel=threading.Event();self.asset_processes=set();self.asset_lock=threading.Lock()
        self.player=None;self.proxy_renderer=None;self.proxy_key=None;self.proxy_busy=False
        self.grid_columnconfigure(1, weight=1); self.grid_rowconfigure(1, weight=1)
        header = ctk.CTkFrame(self, fg_color='transparent')
        header.grid(row=0, column=0, columnspan=2, sticky='ew', padx=20, pady=(16, 10))
        brand_area = ctk.CTkFrame(header, fg_color='transparent')
        brand_area.pack(side='left')
        ctk.CTkLabel(brand_area, text='Kurgu çalışma alanı', font=ctk.CTkFont(size=22, weight='bold')).pack(anchor='w', pady=(0, 1))
        self.brand_subtitle = ctk.brand_subtitle(brand_area)
        self.brand_subtitle.pack(anchor='w')
        self.add_button = self.secondary(header, text='Video Ekle', width=110, height=30, command=self.choose_sources)
        self.add_button.pack(side='right')
        self.photo_button=self.secondary(header,text='Fotoğraf Ekle',width=110,height=30,command=self.choose_photos)
        self.photo_button.pack(side='right',padx=5)
        # Stills start at five seconds; timeline edges are the primary duration UI.
        # Retain the entry as the internal default for existing automation callers.
        self.photo_seconds=ctk.CTkEntry(header,width=55,height=28);self.photo_seconds.insert(0,'5')
        self.splitter=tk.PanedWindow(self,orient='horizontal',bg=brand.SURFACE,bd=0,sashrelief='flat',sashwidth=6,sashpad=0,opaqueresize=True,sashcursor='sb_h_double_arrow')
        self.splitter._workspace_seam=True
        self.splitter.grid(row=1,column=0,columnspan=2,sticky='nsew',padx=20,pady=(0,16))
        left = ctk.CTkFrame(self.splitter, width=230, fg_color=brand.SURFACE, corner_radius=8)
        self.splitter.add(left,minsize=170,width=230,stretch='never')
        left.grid_columnconfigure(0, weight=1); left.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(left, text='Kaynaklar', anchor='w').grid(row=0, column=0, sticky='ew', padx=12, pady=8)
        self.source_list = ctk.CTkScrollableFrame(left, fg_color='transparent', width=210)
        self.source_list.grid(row=1, column=0, sticky='nsew')
        main=ctk.CTkFrame(self.splitter,fg_color=brand.BACKGROUND,corner_radius=0)
        self.splitter.add(main,minsize=460,stretch='always')
        self.preview_context='source';self.preview_pixels=None;self.preview_request=None;self.preview_timer=None
        self.view_mode=ctk.StringVar(value='Sığdır')
        self.vertical=tk.PanedWindow(main,orient='vertical',bg=brand.SURFACE,bd=0,sashrelief='flat',sashwidth=6,opaqueresize=True)
        self.vertical._workspace_seam=True
        self.vertical.pack(fill='both',expand=True)
        viewer=ctk.CTkFrame(self.vertical,fg_color=brand.BACKGROUND)
        lower=ctk.CTkFrame(self.vertical,fg_color=brand.BACKGROUND)
        self.vertical.add(viewer,minsize=170,height=310,stretch='always')
        self.vertical.add(lower,minsize=155,height=180,stretch='always')
        context=ctk.CTkFrame(viewer,fg_color='transparent');context.pack(fill='x')
        self.context_label=ctk.CTkLabel(context,text='Kaynak',height=22);self.context_label.pack(side='left',padx=(12,8),pady=6)
        self.view_button=self.secondary(context,text='Sığdır / %100',command=self.toggle_view);self.view_button.pack(side='right')
        self.secondary(context,text='Düzeni sıfırla',command=self.reset_layout).pack(side='right')
        self.final_timeline=SequenceTimeline(lower,self)
        self.final_timeline.pack(fill='both',expand=True)
        self.editor_main=main
        self.inspector_host=ctk.CTkFrame(self.splitter,fg_color=brand.SURFACE,width=300)
        body = self.details_body = ctk.CTkScrollableFrame(self.inspector_host, fg_color='transparent')
        # Allocate the controls before the expanding preview on live shrink too.
        body.pack(fill='both',expand=True);body.configure(width=280)
        self.splitter.add(self.inspector_host,minsize=390,width=410,stretch='never')
        self.inspector_visible=True;self.inspector_wide=True
        self.splitter.bind('<Configure>',lambda e:self.layout_inspector(),add='+')
        self.secondary(context,text='Denetçi göster / gizle',command=self.toggle_inspector).pack(side='right')
        self.source_list.bind('<Configure>',lambda e:self.source_labels(),add='+')
        self.preview = ctk.CTkLabel(viewer, text='Önizleme için yerel video ekleyin.', height=100, fg_color=brand.BACKGROUND, corner_radius=6)
        self.preview.pack(fill='both',expand=True)
        self.preview.bind('<Configure>',lambda e:self.paint_preview(),add='+')
        self.playback_surface=tk.Frame(self.preview,bg='black')
        self.pixel_surface=tk.Canvas(self.preview,bg='black',highlightthickness=0,cursor='fleur')
        self.pixel_surface.bind('<ButtonPress-1>',lambda e:self.pixel_surface.scan_mark(e.x,e.y))
        self.pixel_surface.bind('<B1-Motion>',lambda e:self.pixel_surface.scan_dragto(e.x,e.y,gain=1))
        self.blank_preview=ctk.CTkImage(Image.new('RGB',(1,1),brand.BACKGROUND),size=(1,1))
        self.preview_caption = ctk.CTkLabel(viewer,text='',anchor='center',text_color=BRAND_ORANGE,font=ctk.CTkFont(size=12))
        self.preview_caption.pack(fill='x',pady=(6,2))
        self.info = ctk.CTkLabel(body, text='', anchor='w', text_color=brand.TEXT_SECONDARY, wraplength=700)
        self.status = ctk.CTkLabel(body, text='', anchor='w', text_color=brand.TEXT_SECONDARY, wraplength=700)
        self.status.pack(fill='x')
        self.source_toggle=self.disclosure(body,'Kaynak IN / OUT',self.toggle_source_controls);self.source_toggle.pack(fill='x',pady=(8,2))
        source_controls=ctk.CTkFrame(body,fg_color='transparent');self.source_controls=source_controls
        self.timeline = CinematicSaberTimeline(source_controls, total_duration=1, on_change=self.range_changed)
        self.timeline.configure(takefocus=True)
        self.timeline.bind('<Button-1>',lambda e:self.timeline.focus_set(),add='+')
        self.timeline.bind('<KeyPress>',self.source_key)
        self.timeline.pack(fill='x', pady=6)
        controls = ctk.CTkFrame(source_controls, fg_color='transparent'); controls.pack(fill='x')
        self.edge = ctk.StringVar(value='IN')
        for row,edge in enumerate(('IN', 'OUT')):
            ctk.CTkRadioButton(controls, text=edge, variable=self.edge, value=edge, width=54, radiobutton_width=12, radiobutton_height=12,fg_color=brand.TEXT_PRIMARY,border_color=brand.TEXT_SECONDARY,hover_color=brand.TEXT_PRIMARY, command=self.show_edge).grid(row=row,column=0,sticky='w',pady=3)
            entry=ctk.CTkEntry(controls,width=118,height=28,border_width=1,border_color=brand.SEPARATION,fg_color=brand.SURFACE)
            entry.grid(row=row,column=1,sticky='w',padx=(0,8));entry.bind('<Return>',lambda e:self.apply_range())
            if edge=='IN':self.in_entry=entry
            else:self.out_entry=entry
        self.apply_button = self.secondary(controls, text='Uygula', width=62, command=self.apply_range)
        self.apply_button.grid(row=2,column=1,sticky='w',padx=4)
        navigation=ctk.CTkFrame(source_controls,fg_color='transparent');navigation.pack(fill='x',pady=(5,0))
        for label, delta in [('‹', -1), ('›', 1)]:
            self.secondary(navigation, text=label, width=28, command=lambda d=delta:self.step(d)).pack(side='left', padx=2)
        self.clip_button = self.secondary(navigation, text='Kesit Ekle', width=90, fg_color=brand.SURFACE,hover_color=brand.SEPARATION,text_color=brand.ORANGE_HOVER, command=self.add_clip)
        self.clip_button.pack(side='right')
        self.range_label = ctk.CTkLabel(source_controls, text='', anchor='w',font=ctk.CTkFont(size=11),text_color=brand.TEXT_SECONDARY); self.range_label.pack(fill='x',pady=(6,0))
        self.cards_toggle=self.disclosure(body,'Kesit ayrıntıları',self.toggle_cards);self.cards_toggle.pack(fill='x',pady=(4,2))
        self.sequence = ctk.CTkFrame(body, fg_color='transparent', height=1)
        self.total = ctk.CTkLabel(body, text='', anchor='w', text_color=brand.TEXT_SECONDARY); self.total.pack(fill='x')
        self.output_summary=ctk.CTkLabel(body,text='',anchor='w',text_color=brand.TEXT_SECONDARY,font=ctk.CTkFont(size=11));self.output_summary.pack(fill='x',pady=(10,0))
        self.size_summary=ctk.CTkLabel(body,text='',anchor='w',justify='left',wraplength=600,font=ctk.CTkFont(size=11));self.size_summary.pack(fill='x')
        self.after(600,self.size_tick)
        self.options_toggle=self.secondary(body,text='▸ Çıktı ayarları',anchor='w',fg_color='transparent',command=self.toggle_options)
        self.options_toggle.pack(fill='x',pady=(2,4))
        options = ctk.CTkFrame(body, fg_color=brand.SURFACE,corner_radius=8);self.options_frame=options
        options.grid_columnconfigure(1,weight=1)
        self.options = {}
        for row, (key, label, values) in enumerate([
            ('container', 'Kapsayıcı', ['MP4']), ('video', 'Video codec', ['H.264']),
            ('audio', 'Ses codec', ['AAC']), ('audio_bitrate', 'Ses bitrate · kbps', ['48','96','128','192','256','320'])]):
            ctk.CTkLabel(options, text=label, width=150, anchor='w').grid(row=row, column=0, padx=12, pady=4)
            menu = ctk.CTkOptionMenu(options, values=values, width=200,height=28, fg_color=brand.SURFACE,button_color=brand.SEPARATION,button_hover_color=brand.SEPARATION,dynamic_resizing=False, command=lambda v,k=key:self.option_changed(k))
            menu.set(values[0])
            menu.grid(row=row, column=1, sticky='w', padx=8, pady=4); self.options[key] = menu
        self.options['audio_bitrate'].set('192')
        from edit_cadence import FPS_CHOICES
        project_row=ctk.CTkFrame(body,fg_color='transparent');project_row.pack(fill='x',before=self.output_summary,pady=(12,6))
        ctk.CTkLabel(project_row,text='Proje FPS',width=100,anchor='w').pack(side='left')
        self.project_fps=ctk.CTkComboBox(project_row,values=list(FPS_CHOICES),width=160,height=30,corner_radius=4,border_width=1,border_color=brand.SEPARATION,fg_color=brand.INPUT_SURFACE,button_color=brand.INPUT_SURFACE);self.project_fps.set(FPS_CHOICES[0]);self.project_fps.pack(side='left',padx=8)
        ctk.CTkLabel(body,text='FPS değişimi çıktıda kare atlar/tekrarlar; kaynak kesit sınırları korunur.',wraplength=600,anchor='w',text_color=brand.TEXT_SECONDARY).pack(fill='x',before=self.output_summary,pady=(0,8))
        ctk.CTkLabel(options, text='Video bitrate · kbps', anchor='w').grid(row=4, column=0, padx=12, pady=4)
        self.video_bitrate = ctk.CTkEntry(options, width=200,height=28,border_width=1,border_color=brand.SEPARATION,fg_color=brand.SURFACE); self.video_bitrate.insert(0,'8000')
        self.video_bitrate.grid(row=4,column=1,sticky='w',padx=8,pady=4)
        ctk.CTkLabel(options, text='İlk kaynak çözünürlüğü · Oran korunur · Ses: 48 kHz stereo', anchor='w',text_color=brand.TEXT_SECONDARY,font=ctk.CTkFont(size=10)).grid(row=5,column=0,columnspan=2,sticky='w',padx=12,pady=8)
        self.layer_button=self.secondary(body,text='Görüntü katmanı ve müzik',command=self.open_layers);self.layer_button.pack(fill='x',pady=5)
        self.layer_summary=ctk.CTkLabel(body,text='Katman yok · sesli final önizlemesi zaman çizelgesindeki oynat düğmesindedir.',wraplength=650,anchor='w');self.layer_summary.pack(fill='x')
        from normalization_controls import NormalizationControls
        self.normalization=NormalizationControls(body,type(parent.fader),type(parent.norm_switch))
        self.normalization.pack(fill='x',pady=(4,8))
        self.progress = ctk.CTkProgressBar(body, height=4); self.progress.pack(fill='x', pady=10); self.progress.set(0)
        actions = ctk.CTkFrame(body, fg_color='transparent'); actions.pack(fill='x', pady=(0, 8))
        self.export_button = self.secondary(actions, text='Final Videoyu Dışa Aktar', command=self.export)
        self.export_button.pack(fill='x',pady=3)
        self.cancel_button = ctk.CTkButton(actions, text='İptal', width=80, **text_action_style(), state='disabled', command=self.cancel)
        self.cancel_button.pack(fill='x',pady=3)
        self.recover_button=self.secondary(actions,text='Bekleyen kurguları kurtar',command=self.recover_queue)
        self.recover_button.pack(fill='x',pady=3)
        from local_edit_queue import LocalEditQueue
        from platform_compat import modern_preference_file
        self.durable_queue=LocalEditQueue(modern_preference_file('edit-queue.json').parent/'edit-queue')
        self.result = ctk.CTkLabel(body, text='', anchor='w', wraplength=700); self.result.pack(fill='x')
        self._details_width=0
        body.bind('<Configure>',lambda e:self.wrap_details(),add='+')
        self._run('capabilities', None, capabilities)
        self.after(80, self.poll)
        self.vertical.bind('<ButtonRelease-1>',lambda e:self.save_layout(),add='+')
        self.splitter.bind('<ButtonRelease-1>',lambda e:self.save_layout(),add='+')
        self.after(250,self.restore_layout)
        self.file_drop=None;self.timeline_drop=None;self.pending_drop=None
        try:
            from native_drop import FileDrop
            self.file_drop=FileDrop(self,self.add_sources)
            # Override only the timeline canvas; source-bin drops retain their behavior.
            self.timeline_drop=FileDrop(self.final_timeline.canvas,self.drop_timeline_files)
            self.final_timeline.canvas.dnd_bind('<<DropEnter>>',lambda e:self.timeline_drop_feedback(True))
            self.final_timeline.canvas.dnd_bind('<<DropLeave>>',lambda e:self.timeline_drop_feedback(False))
        except (ImportError,RuntimeError,tk.TclError) as exc:
            self.status.configure(text=Message('Sürükle-bırak kullanılamıyor; Video Ekle düğmesini kullanın. {0}',str(exc)))

    def wrap_details(self):
        width=max(180,self.details_body.winfo_width()-32)
        if abs(width-self._details_width)<3:return
        self._details_width=width
        def wrap(widget):
            if isinstance(widget,ctk.CTkLabel) and float(widget.cget('wraplength') or 0)>0:
                widget.configure(wraplength=width)
            for child in widget.winfo_children():wrap(child)
        wrap(self.details_body)

    def toggle_inspector(self):
        if self.inspector_visible:
            if self.inspector_wide:self.splitter.forget(self.inspector_host)
            else:self.inspector_host.pack_forget()
        elif self.inspector_wide:self.splitter.add(self.inspector_host,minsize=390,width=410,stretch='never')
        else:self.inspector_host.pack(in_=self.editor_main,side='bottom',fill='x',before=self.vertical)
        self.inspector_visible=not self.inspector_visible

    def layout_inspector(self):
        wide=self.splitter.winfo_width()>=1180
        if wide==self.inspector_wide:return
        if self.inspector_visible:
            if self.inspector_wide:self.splitter.forget(self.inspector_host)
            else:self.inspector_host.pack_forget()
            if wide:
                self.inspector_host.pack_propagate(True)
                self.splitter.add(self.inspector_host,minsize=390,width=410,stretch='never')
            else:
                self.inspector_host.configure(height=200);self.inspector_host.pack_propagate(False)
                self.inspector_host.pack(in_=self.editor_main,side='bottom',fill='x',before=self.vertical)
        self.inspector_wide=wide

    def choose_photos(self):
        if self.busy:return
        paths=filedialog.askopenfilenames(parent=self,title='Fotoğraf Ekle',filetypes=[('Fotoğraf','*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff')])
        self.add_sources(paths)

    def secondary(self,parent,**kwargs):
        style={**secondary_style(),'font':ctk.CTkFont(size=12)}
        style.update(kwargs)
        style.update(fg_color="transparent",border_width=0,hover_color=brand.SEPARATION)
        from edit_icons import icon
        name={'Video Ekle':'video','Fotoğraf Ekle':'photo','Görüntü katmanı ve müzik':'layers','Düzeni sıfırla':'settings','‹':'previous','›':'next'}.get(kwargs.get('text'))
        if name:style.update(image=icon(name),compound='left',text='' if name in ('previous','next') else kwargs['text'])
        button=ctk.CTkButton(parent,**style)
        button._canvas.configure(takefocus=1)
        button._canvas.bind('<Return>',lambda e:button.invoke(),add='+')
        button._canvas.bind('<space>',lambda e:button.invoke(),add='+')
        button._canvas.bind('<FocusIn>',lambda e:button.configure(border_width=1,border_color=brand.FOCUS),add='+')
        button._canvas.bind('<FocusOut>',lambda e:button.configure(border_width=0),add='+')
        return button

    def disclosure(self,parent,label,command):
        from edit_icons import icon
        button=ctk.CTkButton(parent,text=label,image=icon('chevron_right'),anchor='w',compound='left',
            command=command,fg_color='transparent',hover_color=brand.SEPARATION,border_width=0,
            corner_radius=3,height=30,text_color=brand.TEXT_PRIMARY,font=ctk.CTkFont(size=12,weight='bold'))
        button._canvas.configure(takefocus=1)
        button._canvas.bind('<Return>',lambda e:button.invoke(),add='+')
        button._canvas.bind('<space>',lambda e:button.invoke(),add='+')
        button._canvas.bind('<FocusIn>',lambda e:button.configure(border_width=1,border_color=brand.FOCUS),add='+')
        button._canvas.bind('<FocusOut>',lambda e:button.configure(border_width=0),add='+')
        return button

    @property
    def clips(self):return list(self.edits.clips)

    @clips.setter
    def clips(self,clips):
        self.edits.sources={key:r['model'] for key,r in self.records.items() if r['model']}
        self.edits.commit(clips)

    def sequence_preview(self,index,frame):
        self.preview_context='sequence';self.context_label.configure(text='Kurgu önizlemesi')
        if self.player:self.player.player.set_pause(1)
        self.playback_surface.place_forget()
        sid=self.clips[index].source_id
        self.request_preview(frame,sid=sid,context='sequence')

    def toggle_source_controls(self):
        if self.source_controls.winfo_manager():self.source_controls.pack_forget()
        else:self.source_controls.pack(fill='x',after=self.source_toggle)
        from edit_icons import icon
        self.source_toggle.configure(image=icon('chevron_down' if self.source_controls.winfo_manager() else 'chevron_right'))

    def toggle_cards(self):
        if self.sequence.winfo_manager():self.sequence.pack_forget()
        else:self.sequence.pack(fill='x',after=self.cards_toggle)
        from edit_icons import icon
        self.cards_toggle.configure(image=icon('chevron_down' if self.sequence.winfo_manager() else 'chevron_right'))

    def toggle_view(self):
        self.view_mode.set('%100' if self.view_mode.get()=='Sığdır' else 'Sığdır')
        self.center_pixel_preview=self.view_mode.get()=='%100'
        self.view_button.configure(text='%100 · Sürükleyerek gezin' if self.view_mode.get()=='%100' else 'Sığdır / %100')
        if hasattr(self,'displayed_preview'):
            sid,frame,context=self.displayed_preview;self.request_preview(frame,sid=sid,context=context)
        else:self.paint_preview()

    def paint_preview(self):
        if self.preview_pixels is None:return
        image=self.preview_pixels;w=max(1,self.preview.winfo_width()-8);h=max(1,self.preview.winfo_height()-8)
        if self.view_mode.get()=='%100':
            self.pixel_surface.place(relx=0,rely=0,relwidth=1,relheight=1)
            self.pixel_surface.delete('all');self.pixel_image=ImageTk.PhotoImage(image,master=self)
            self.pixel_surface.create_image(max(w,image.width)/2,max(h,image.height)/2,image=self.pixel_image)
            self.pixel_surface.configure(scrollregion=(0,0,max(w,image.width),max(h,image.height)))
            if getattr(self,'center_pixel_preview',False):
                self.pixel_surface.xview_moveto(max(0,(image.width-w)/2/max(w,image.width)))
                self.pixel_surface.yview_moveto(max(0,(image.height-h)/2/max(h,image.height)))
                self.center_pixel_preview=False
            return
        self.pixel_surface.place_forget()
        scale=min(w/image.width,h/image.height)
        size=(max(1,int(image.width*scale)),max(1,int(image.height*scale)))
        self._image=ctk.CTkImage(image,size=size);self.preview.configure(image=self._image,text='')

    def save_layout(self):
        from settings_store import save_settings
        try:save_settings(self.master.settings_path,{
            'edit_pane_ratio':self.vertical.sash_coord(0)[1]/max(1,self.vertical.winfo_height()),
            'edit_source_ratio':self.splitter.sash_coord(0)[0]/max(1,self.splitter.winfo_width())})
        except (OSError,ValueError,tk.TclError) as exc:self.status.configure(text=Message('Ayarlar kaydedilemedi: {0}',str(exc)))

    def restore_layout(self):
        ratio=self.master.ayarlari_oku().get('edit_pane_ratio',.6)
        try:ratio=max(.3,min(.75,float(ratio)))
        except (ValueError,TypeError):ratio=.6
        self.vertical.sash_place(0,0,int(self.vertical.winfo_height()*ratio))
        width=self.splitter.winfo_width()
        horizontal=self.master.ayarlari_oku().get('edit_source_ratio')
        if horizontal is not None:
            try:position=int(width*max(0,min(1,float(horizontal))))
            except (ValueError,TypeError):position=230
            self.splitter.sash_place(0,max(170,min(width-472-(272 if self.inspector_visible else 0),position)),0)

    def reset_layout(self):
        self.vertical.sash_place(0,0,int(self.vertical.winfo_height()*.6))
        self.splitter.sash_place(0,230,0);self.save_layout()

    def play_sequence(self):
        if not self.clips or self.busy:return
        self.pixel_surface.place_forget();self.final_timeline.manual_pan=False
        key=repr(self.plan())
        if self.player and self.proxy_key==key and not self.proxy_busy:
            selected_position=self.final_timeline.position
            was_visible=self.playback_surface.winfo_ismapped()
            self.playback_surface.place(relx=0,rely=0,relwidth=1,relheight=1)
            if was_visible:self.player.pause()
            else:self.player.play_from(selected_position)
            return
        if self.proxy_busy:return
        try:
            from sequence_playback import SequencePlayer
            if not self.player:self.player=SequencePlayer(self.playback_surface)
        except Exception as exc:
            self.status.configure(text=Message('Sesli önizleme kullanılamıyor: {0}',str(exc)));return
        plan=self.plan();w=plan.output.width or plan.sources[0].width;h=plan.output.height or plan.sources[0].height;ratio=min(1,640/max(w,h))
        plan=replace(plan,output=replace(plan.output,container='MP4',video_codec='H.264',audio_codec='AAC',width=max(2,int(w*ratio)//2*2),height=max(2,int(h*ratio)//2*2),video_bitrate=1200))
        from platform_compat import user_directory
        folder=user_directory('cache')/'sequence-preview'
        self.proxy_busy=True;self.proxy_key=key;self.proxy_renderer=EditRenderer()
        self.cancel_button.configure(state="normal");self.export_button.configure(state="disabled")
        self.status.configure(text='Final kurgu önizlemesi hazırlanıyor…')
        self._run('proxy',key,lambda:self.proxy_renderer.render(plan,folder,'preview-'+uuid.uuid4().hex[:8]))

    def toggle_options(self):
        if self.options_frame.winfo_manager():
            self.options_frame.pack_forget();self.options_toggle.configure(text='▸ Çıktı ayarları')
        else:
            self.options_frame.pack(fill='x',pady=(0,8),after=self.options_toggle);self.options_toggle.configure(text='▾ Çıktı ayarları')

    def source_labels(self):
        for record in self.records.values():
            stream=record['index'].stream if record['index'] else {}
            try:fps=f"{float(Fraction(stream.get('avg_frame_rate','0'))):.3f}".rstrip('0').rstrip('.')
            except (ValueError,ZeroDivisionError):fps='—'
            width=max(20,int(self.source_list.winfo_width()/7)-3)
            name=Path(record['path']).name
            name=name if len(name)<=width else name[:width-1]+'…'
            detail=f"{fps} fps · {stream['width']}×{stream['height']} · {stream.get('codec_name','')}" if stream else tr('Analiz ediliyor…')
            text=name+'\n'+detail
            if record.get('display_label')!=text:
                record['display_label']=text
                record['button'].configure(text=RawText(text))

    def _run(self, kind, token, function):
        def work():
            try:self.events.put((kind, token, function(), None))
            except Exception as exc:self.events.put((kind, token, None, exc))
        threading.Thread(target=work, daemon=True).start()

    def choose_sources(self):
        paths = filedialog.askopenfilenames(parent=self, title=tr('Video Ekle'), filetypes=[('Video', '*.mp4 *.mkv *.mov *.webm *.avi *.m4v *.mts *.m2ts'), ('*','*.*')])
        self.add_sources(paths)

    def timeline_drop_feedback(self,on):
        canvas=self.final_timeline.canvas;canvas.delete('file-drop')
        if on:
            x=canvas.canvasx(0);y=canvas.canvasy(0)
            canvas.create_rectangle(x+2,y+2,x+canvas.winfo_width()-2,y+canvas.winfo_height()-2,outline=brand.REORDER_GREEN,width=2,tags='file-drop')
        return 'copy'

    def drop_timeline_files(self,paths):
        """OS drops use the same local source/index and audio admission paths."""
        self.timeline_drop_feedback(False)
        if self.closed or self.busy or self.proxy_busy or self.pending_drop:return
        from native_drop import single_path,VIDEO_EXTENSIONS,PHOTO_EXTENSIONS,AUDIO_EXTENSIONS
        if len(paths)>64:
            self.status.configure(text='Bir defada en fazla 64 dosya bırakın.');return
        visual=[];audio=[];errors=[]
        for value in dict.fromkeys(paths):
            try:
                path=single_path([value],VIDEO_EXTENSIONS|PHOTO_EXTENSIONS|AUDIO_EXTENSIONS)
                (audio if Path(path).suffix.lower() in AUDIO_EXTENSIONS else visual).append(path)
            except (OSError,ValueError) as exc:errors.append(str(exc))
        if not visual and not self.clips and audio:
            self.status.configure(text='Ses eklemek için önce timeline’a video veya fotoğraf ekleyin.');return
        if not visual and not audio:
            self.status.configure(text='Dosyalar eklenemedi.');return
        if visual:self.add_sources(visual)
        self.pending_drop=(visual,audio,errors)
        self.finish_timeline_drop()

    def finish_timeline_drop(self):
        if not self.pending_drop or self.busy or self.proxy_busy:return
        visual,audio,errors=self.pending_drop
        records={r['path']:(sid,r) for sid,r in self.records.items()}
        if any(p in records and not records[p][1]['model'] and not records[p][1]['error'] for p in visual):return
        clips=list(self.clips)
        for path in visual:
            if path not in records or not records[path][1]['model']:
                errors.append(Path(path).name);continue
            sid,record=records[path];clips.append(EditClip(sid,0,len(record['model'].pts)))
        self.pending_drop=None
        if len(clips)!=len(self.clips):self.clips=clips;self.refresh_sequence()
        if audio and self.clips:self.add_audio(audio)
        self.status.configure(text='Bazı dosyalar eklenemedi.' if errors else 'Ses dosyaları hazırlanıyor…' if audio else 'Dosyalar timeline’a eklendi.')

    def add_sources(self, paths):
        if self.busy or self.closed:return
        from native_drop import validated_videos
        from native_photo_source import PHOTO_EXTENSIONS
        photos=[str(Path(p).resolve()) for p in paths if Path(p).suffix.lower() in PHOTO_EXTENSIONS and Path(p).is_file()]
        if len(photos)>64:
            self.status.configure(text='Bir defada en fazla 64 fotoğraf eklenebilir.');return
        try:
            photo_seconds=float(self.photo_seconds.get())
            if not .1<=photo_seconds<=60:raise ValueError()
        except ValueError:
            if photos:self.status.configure(text='Fotoğraf süresi 0.1–60 saniye olmalı.');return
            photo_seconds=5
        videos,errors=validated_videos([p for p in paths if str(Path(p).resolve()) not in photos])
        paths=list(dict.fromkeys(videos+photos))
        if errors:messagebox.showwarning('Video Ekle',Message('Bazı dosyalar eklenemedi:\n{0}','\n'.join(errors)),parent=self)
        for path in paths:
            resolved = str(Path(path).resolve())
            if any(r['path'] == resolved for r in self.records.values()):continue
            sid = uuid.uuid4().hex
            button = ctk.CTkButton(self.source_list, text=RawText(Path(path).name), anchor='w', width=1, height=52, corner_radius=8, font=ctk.CTkFont(size=11), fg_color='transparent', hover_color=brand.SEPARATION, command=lambda s=sid:self.source_clicked(s))
            button.pack(fill='x', padx=8, pady=4)
            button.bind('<Button-1>',lambda e,s=sid:self.source_drag_start(e,s),add='+')
            button.bind('<B1-Motion>',self.source_drag_motion,add='+')
            button.bind('<ButtonRelease-1>',self.source_drag_end,add='+')
            record = {'path':resolved, 'button':button, 'index':None, 'model':None, 'error':None}
            self.records[sid] = record
            if self.file_drop:self.file_drop.register(button)
            # Preparation caches exact indices across Convert and Edit without sharing UI state.
            photo_owner=EditRenderer()
            if resolved in photos:self.photo_preparers.append(photo_owner)
            def prepare(p=resolved,seconds=photo_seconds,photo=resolved in photos,owner=photo_owner):
                original=p
                if photo:
                    from native_photo_source import prepare_still
                    p=str(prepare_still(p,seconds,owner))
                job = prepare_source(p, media_engine('ffmpeg'), media_engine('ffprobe'), Path.cwd()/'edit-index-logs')
                job['ready'].wait()
                if job['error']:raise job['error']
                from desktop_quota import accept_source,register_derived
                accept_source(original)
                if photo:register_derived(p,original)
                return job['source']
            self._run('prepared', sid, prepare)
            if self.current is None:self.select_source(sid)

    def source_clicked(self,sid):
        if not getattr(self,'source_drag_moved',False) and self.current!=sid:self.select_source(sid)

    def source_drag_start(self,event,sid):
        self.source_drag_moved=False
        if self.current!=sid:self.select_source(sid)
        self.source_drag=(sid,event.x_root,event.y_root)

    def source_drag_motion(self,event):
        drag=getattr(self,'source_drag',None)
        if not drag:return
        self.source_drag_moved=abs(event.x_root-drag[1])+abs(event.y_root-drag[2])>6
        canvas=self.final_timeline.canvas;canvas.delete('source-drop')
        x=event.x_root-canvas.winfo_rootx();y=event.y_root-canvas.winfo_rooty()
        if self.source_drag_moved and 0<=x<canvas.winfo_width() and 0<=y<canvas.winfo_height():
            canvas.create_rectangle(2,2,canvas.winfo_width()-2,110,outline=brand.REORDER_GREEN,width=2,tags='source-drop')

    def source_drag_end(self,event):
        canvas=self.final_timeline.canvas;canvas.delete('source-drop')
        x=event.x_root-canvas.winfo_rootx();y=event.y_root-canvas.winfo_rooty()
        if getattr(self,'source_drag_moved',False) and 0<=x<canvas.winfo_width() and 0<=y<canvas.winfo_height():
            self.add_clip()  # Same selected IN/OUT and append semantics as Kesit Ekle.
        self.source_drag=None
        self.after_idle(lambda:setattr(self,'source_drag_moved',False))

    def select_source(self, sid):
        self.preview_context='source';self.context_label.configure(text='Kaynak')
        if self.player:
            self.player.player.set_pause(1);self.playback_surface.place_forget()
        self.current = sid; self.preview_serial += 1
        for key,r in self.records.items():r['button'].configure(fg_color=brand.SEPARATION if key==sid else 'transparent')
        self.preview.configure(image=self.blank_preview, text='Önizleme hazırlanıyor…'); self._image = None
        self.refresh_source()
        record = self.records[sid]
        if record['index']:self.request_preview(0, exact=record['model'] is not None)

    def refresh_source(self):
        if self.current is None:return
        record = self.records[self.current]; index = record['index']; model = record['model']
        self.clip_button.configure(state='normal' if model else 'disabled')
        self.apply_button.configure(state='normal' if model else 'disabled')
        if index:
            stream=index.stream
            self.info.configure(text=f"{Path(record['path']).name}\n{timecode(index.duration)} · {stream['width']}×{stream['height']} · {stream.get('avg_frame_rate','?')} fps · {stream.get('codec_name','?')}", justify='left')
        else:self.info.configure(text=Path(record['path']).name)
        if record['error']:
            self.status.configure(text=Message('Kaynak açılamadı: {0}', str(record['error']))); return
        if model:
            self.status.configure(text='')
            self.timeline.set_duration(len(model.pts)); self.range_changed(0,len(model.pts))
        else:self.status.configure(text='Kesin kare indeksi hazırlanıyor. Önizleme yaklaşık olabilir.')

    def model(self):
        return self.records[self.current]['model'] if self.current else None

    def range_changed(self, start, end):
        model=self.model()
        if not model:return
        start=max(0,min(int(start),len(model.pts)-1)); end=max(start+1,min(int(end),len(model.pts)))
        self.timeline.in_point=start;self.timeline.out_point=end;self.timeline.ciz()
        for entry,value in ((self.in_entry,start),(self.out_entry,end-1)):
            entry.delete(0,'end');entry.insert(0,frame_input(model.pts,value))
        self.range_label.configure(text=Message('IN {0}  →  OUT {1}\n{2}: {3}',frame_label(model.pts,start),frame_label(model.pts,end-1),Message('Kesit'),duration_message(model.boundary(end)-model.pts[start])),justify='left')
        if self.timeline.drag_handle:self.edge.set('OUT' if self.timeline.drag_handle=='out' else 'IN')
        self.show_edge()

    def show_edge(self):
        if self.model():
            if self.player:self.player.player.set_pause(1)
            self.playback_surface.place_forget();self.pixel_surface.place_forget()
            self.preview_context='source';self.context_label.configure(text='Kaynak')
            self.request_preview(self.timeline.in_point if self.edge.get()=='IN' else self.timeline.out_point-1)

    def source_key(self,event):
        action=self.master.edit_shortcuts.match(event,'source')
        if not action or not self.model():return
        if hasattr(self,'displayed_preview') and self.displayed_preview[0]==self.current and self.displayed_preview[2]=='source':
            frame=self.displayed_preview[1]
            if action=='source_in':self.range_changed(min(frame,self.timeline.out_point-1),self.timeline.out_point)
            else:self.range_changed(self.timeline.in_point,max(self.timeline.in_point+1,frame+1))
        return 'break'

    def apply_range(self):
        model=self.model()
        if not model:return
        try:
            start=parse_frame_input(self.in_entry.get(),model.pts);last=parse_frame_input(self.out_entry.get(),model.pts)
            if not 0<=start<=last<len(model.pts):raise ValueError()
        except ValueError:
            messagebox.showerror('Kurgu', 'Zaman ve o saniyedeki kareyi girin: 00:09 • 12', parent=self);return
        self.range_changed(start,last+1)

    def step(self, delta):
        if not self.model():return
        start,end=self.timeline.in_point,self.timeline.out_point
        if self.edge.get()=='IN':start=max(0,min(end-1,start+delta))
        else:end=max(start+1,min(len(self.model().pts),end+delta))
        self.range_changed(start,end)

    def request_preview(self, frame, exact=True, sid=None, context='source'):
        sid=sid or self.current
        self.preview_serial+=1;token=(sid,self.preview_serial);record=self.records[sid]
        self.preview_request=token
        reduced=self.view_mode.get()!='%100'
        self.preview_caption.configure(text='Önizleme hazırlanıyor…')
        def work():
            if self.closed or token!=self.preview_request:return
            try:
                image=record['index'].image(frame,preview=reduced) if exact else record['index'].fast_preview(0)
                self.events.put(('preview',token,(image,frame,exact,context),None))
            except Exception as exc:self.events.put(('preview',token,None,exc))
        self.pending_preview_work=work
        if self.preview_timer:return
        def submit():self.preview_timer=None;self.executor.submit(self.pending_preview_work)
        self.preview_timer=self.after(45,submit)

    def add_clip(self):
        if not self.model():return
        self.clips=self.clips+[EditClip(self.current,self.timeline.in_point,self.timeline.out_point)];self.refresh_sequence()

    def extend_photo(self, index, desired):
        """Extend a still after pointer release, never encode on mouse motion."""
        from native_photo_source import PHOTO_EXTENSIONS,prepare_still
        clip=self.clips[index];record=self.records[clip.source_id]
        if Path(record['path']).suffix.lower() not in PHOTO_EXTENSIONS:return False
        if self.busy or self.proxy_busy:return True
        frames=max(clip.start_frame+1,min(1800,round(desired*30)))
        if frames<=len(record['model'].pts):return False
        snapshot=self.edits.clips;owner=EditRenderer();self.photo_resize_owner=owner
        self.photo_preparers.append(owner);self.busy=True
        self.export_button.configure(state='disabled');self.cancel_button.configure(state='normal')
        self.status.configure(text='Fotoğraf süresi hazırlanıyor…')
        def prepare():
            path=prepare_still(record['path'],frames/30,owner)
            from desktop_quota import register_derived
            register_derived(path,record['path'])
            job=prepare_source(path,media_engine('ffmpeg'),media_engine('ffprobe'),Path.cwd()/'edit-index-logs')
            job['ready'].wait()
            if job['error']:raise job['error']
            source=job['source'];source.index_done.wait()
            if owner.cancelled.is_set():raise RenderCancelled()
            return source,source_from_index(source,clip.source_id)
        self._run('photo_resize',(index,clip,snapshot,frames),prepare)
        return True

    def move_clip(self, index, delta):
        other=index+delta
        if 0<=other<len(self.clips):self.move_linked_video(index,other)

    def delete_clip(self, index):
        if self.linked_edit_guard(('video',index)):return
        self.edits.delete(index);self.refresh_sequence()

    def refresh_sequence(self):
        self.final_timeline.selection.clear()
        if self.player:
            self.player.player.set_pause(1);self.playback_surface.place_forget();self.proxy_key=None
        if self.proxy_busy and self.proxy_renderer:self.proxy_renderer.cancel()
        self.final_timeline.position=min(self.final_timeline.position,self.final_timeline.total())
        self.final_timeline.draw()
        self.prepare_assets()
        for child in self.sequence.winfo_children():child.destroy()
        total=0;self.sequence_rows=[];self.drag_index=None;self.drop_line=None
        for i,clip in enumerate(self.clips):
            source=self.records[clip.source_id]['model'];duration=source.boundary(clip.end_frame)-source.boundary(clip.start_frame);total+=duration
            row=ctk.CTkFrame(self.sequence,fg_color=brand.SURFACE,corner_radius=5,border_width=1,border_color=brand.SEPARATION);row.pack(fill='x',pady=3);self.sequence_rows.append(row)
            handle=ctk.CTkLabel(row,text='⇅',width=24,text_color=brand.TEXT_SECONDARY,cursor='sb_v_double_arrow');handle.pack(side='left',padx=(8,2))
            for widget in (handle,row):
                widget.bind('<Button-1>',lambda e,n=i:self.drag_start(n))
                widget.bind('<B1-Motion>',self.drag_motion)
                widget.bind('<ButtonRelease-1>',self.drag_stop)
            for symbol,callback in [('✕',lambda n=i:self.delete_clip(n))]:
                self.secondary(row,text=symbol,width=24,height=26,fg_color='transparent',text_color=DANGER_RED if symbol=='✕' else brand.TEXT_SECONDARY,command=callback).pack(side='right',padx=1)
            content=ctk.CTkFrame(row,fg_color='transparent');content.pack(side='left',fill='x',expand=True,padx=8,pady=7)
            ctk.CTkLabel(content,text=f'{i+1}. {Path(source.path).name}',height=18,anchor='w',font=ctk.CTkFont(size=11,weight='bold')).pack(fill='x')
            text=Message('{0} → {1}  ·  {2}',frame_label(source.pts,clip.start_frame),frame_label(source.pts,clip.end_frame-1),duration_message(duration))
            ctk.CTkLabel(content,text=text,height=18,anchor='w',text_color=brand.TEXT_SECONDARY,font=ctk.CTkFont(size=10)).pack(fill='x')
            caption=ctk.CTkEntry(content,placeholder_text='Kesite bağlı yazı · güvenli alan %10')
            caption.insert(0,clip.text);caption.pack(fill='x',pady=3)
            self.secondary(content,text='Yazıyı uygula',command=lambda n=i,w=caption:self.set_clip_text(n,w.get())).pack(anchor='e')
        self.total.configure(text=Message('{0} kesit · {1} toplam',len(self.clips),duration_message(total)))
        if self.clips and self.final_timeline.selected is not None:
            self.final_timeline.seek(self.final_timeline.position)

    def set_clip_text(self,index,text):
        if self.busy:return
        clips=self.clips;clips[index]=replace(clips[index],text=text)
        try:replace(self.plan(),clips=tuple(clips)).validate(layer_duration_limit=None)
        except ValueError as exc:
            self.status.configure(text=str(exc));return
        self.clips=clips;self.refresh_sequence()

    def prepare_assets(self):
        from sequence_assets import audio_envelope
        entries=self.audio_entries();live={t['id'] for t in entries}
        self.track_waves={k:v for k,v in self.track_waves.items() if k in live}
        for track in entries:
            try:
                stat=Path(track['path']).stat();key=(track['path'],stat.st_size,stat.st_mtime_ns,track.get('source_start',0),track['duration'])
            except OSError:continue
            tid=track['id']
            if self.track_waves.get(tid,(None,))[0]==key or tid in self.track_wave_pending:continue
            if len(self.track_wave_pending)>=2:break
            self.track_wave_pending.add(tid)
            def wave_work(tid=tid,k=key):
                try:value=audio_envelope(k[0],k[3],k[4],self.asset_cancel,self.asset_processes,self.asset_lock);error=None
                except Exception as exc:value=();error=exc
                self.events.put(('track_wave',(tid,k),value,error))
            self.asset_executor.submit(wave_work)
        from sequence_assets import clip_assets
        # At most two submitted jobs; stale clips do not grow an unbounded queue.
        for clip in self.final_timeline.visible_clips():
            if len(self.asset_pending)>=2:break
            if clip in self.asset_cache or clip in self.asset_pending:continue
            self.asset_pending.add(clip);record=self.records[clip.source_id]
            def work(c=clip,r=record):
                try:value=clip_assets(r['model'],r['index'],c,self.asset_cancel,self.asset_processes,self.asset_lock);error=None
                except Exception as exc:value=None;error=exc
                self.events.put(('assets',c,value,error))
            self.asset_executor.submit(work)

    def drag_start(self,index):
        self.drag_index=index;self.drop_index=index
        mark_drag(self.sequence_rows[index])

    def drag_motion(self,event):
        if self.drag_index is None:return
        self.drop_index=len(self.sequence_rows)
        for i,row in enumerate(self.sequence_rows):
            if event.y_root<row.winfo_rooty()+row.winfo_height()/2:self.drop_index=i;break
        if self.drop_index in (self.drag_index,self.drag_index+1):
            if self.drop_line:self.drop_line.pack_forget()
        else:self.drop_line=insertion_line(self.sequence,self.sequence_rows,self.drop_index,self.drop_line)

    def drag_stop(self,event):
        if self.drag_index is None:return
        start,end=self.drag_index,self.drop_index
        self.move_linked_video(start,end-(end>start))
        if end not in (start,start+1):confirm_drop(self.sequence,self.sequence_rows,end-(end>start))

    def option_changed(self, key):
        if key=='container' and self.available:
            choices=self.available[self.options['container'].get()]
            for k in ('video','audio'):
                menu=self.options[k];menu.configure(values=choices[k]);menu.set(choices[k][0])
        audio=self.options['audio'].get();values=list(map(str,audio_bitrates(audio)))
        self.options['audio_bitrate'].configure(values=values,state='disabled' if audio in LOSSLESS_AUDIO else 'normal')
        if self.options['audio_bitrate'].get() not in values:self.options['audio_bitrate'].set('192')
        self.video_bitrate.configure(state='disabled' if self.options['video'].get() in FIXED_QUALITY_VIDEO else 'normal')
        self.output_summary.configure(text=' · '.join(self.options[k].get() for k in ('container','video','audio')))

    def open_layers(self):
        if self.busy or self.proxy_busy:return
        if self.layer_dialog and self.layer_dialog.winfo_exists():self.layer_dialog.lift();return
        from native_layers import LayerDialog
        self.layer_dialog=LayerDialog(self)

    def apply_layers(self,config,dialog):
        if self.busy or self.proxy_busy:return
        base=self.plan();duration=base.duration();canvas=None if config['canvas']=='İlk kaynak' else tuple(map(int,config['canvas'].split('x')))
        self.renderer=EditRenderer();owner=self.renderer;self.busy=True;self.export_button.configure(state='disabled');self.cancel_button.configure(state='normal')
        (dialog.status if dialog else self.status).configure(text='Dosyalar doğrulanıyor…')
        from platform_compat import user_directory
        folder=user_directory('cache')/'edit-layers'/uuid.uuid4().hex
        def work():
            from native_layers import prepare
            metadata={}
            layers=prepare(config,duration,owner,folder,metadata=metadata)
            output=replace(base.output,width=canvas[0] if canvas else None,height=canvas[1] if canvas else None)
            replace(base,output=output,layers=layers).validate(layer_duration_limit=None)
            return layers,config,canvas,metadata
        self._run('layers',dialog,work)

    def plan(self):
        return EditPlan(tuple(r['model'] for r in self.records.values() if r['model']),tuple(self.clips),
                        EditOutput(self.options['container'].get(),self.options['video'].get(),self.options['audio'].get(),int(self.options['audio_bitrate'].get()),int(self.video_bitrate.get()),
                                   width=self.layer_canvas[0] if self.layer_canvas else None,height=self.layer_canvas[1] if self.layer_canvas else None,audio_settings=self.normalization.settings(),frame_rate=self.project_fps.get(),
                                   include_audio=bool(self.native_layers and self.native_layers.audio_items()) or any(r['model'] and r['model'].has_audio and any(c.source_id==sid for c in self.clips) for sid,r in self.records.items())),self.native_layers)

    def export(self, folder=None):
        if self.busy or self.proxy_busy:return
        try:plan=self.plan();plan.validate(layer_duration_limit=None)
        except (ValueError,StopIteration) as exc:
            messagebox.showerror('Kurgu',Message('Kurgu ayarlarını kontrol edin: {0}',str(exc)),parent=self);return
        if folder is None:folder=filedialog.askdirectory(parent=self,title=tr('Çıktı Klasörünü Seç'))
        if not folder:return
        self.renderer=EditRenderer();self.busy=True;self.progress.set(0);self.result.configure(text='Dışa aktarılıyor…')
        self.export_button.configure(state='disabled');self.cancel_button.configure(state='normal')
        def work():
            jid=self.durable_queue.add(plan,folder)
            return self.durable_queue.run(jid,self.renderer,lambda p:self.events.put(('progress',None,p,None)))
        self._run('render',None,work)

    def recover_queue(self):
        if self.busy or self.proxy_busy:return
        window=ctk.CTkToplevel(self);window.title('Kalıcı kurgu kuyruğu');window.geometry('560x360')
        body=ctk.CTkScrollableFrame(window);body.pack(fill='both',expand=True)
        ctk.CTkLabel(body,text='Kaynaklar doğrulanır; işlem baştan kodlanır. Yarım çıktı kullanılmaz.',wraplength=490).pack(pady=10)
        rows=self.durable_queue.pending()
        if not rows:ctk.CTkLabel(body,text='Bekleyen kurgu yok.').pack()
        def resume(jid):
            if self.busy:return
            self.renderer=EditRenderer();self.busy=True;self.progress.set(0)
            self.export_button.configure(state='disabled');self.cancel_button.configure(state='normal');window.destroy()
            self._run('render',None,lambda:self.durable_queue.run(jid,self.renderer,lambda p:self.events.put(('progress',None,p,None))))
        for row in rows:
            self.secondary(body,text=f"{row['id'][:8]} · {row['state']} · Yeniden başlat",command=lambda j=row['id']:resume(j)).pack(fill='x',pady=4)

    def size_tick(self):
        if self.closed:return
        try:
            from size_estimate import estimate,describe
            plan=self.plan();source=plan.sources[0];output=plan.output
            audio=output.audio_bitrate if output.include_audio else 0
            if output.include_audio and output.audio_codec.startswith('PCM'):audio=48000*2*(32 if '32' in output.audio_codec else 16)/1000
            self.size_summary.configure(text=RawText(describe(estimate(plan.duration(),output.video_bitrate,audio,video_codec=output.video_codec,audio_codec=output.audio_codec,container=output.container,width=output.width or source.width,height=output.height or source.height,fps=self.plan().output.frame_rate if self.project_fps.get()!='Kaynağı koru' else source.fps_label))))
        except (ValueError,IndexError,StopIteration):self.size_summary.configure(text='')
        self.after(600,self.size_tick)

    def cancel(self):
        if getattr(self,'photo_resize_owner',None):self.photo_resize_owner.cancel()
        if self.renderer:self.renderer.cancel()
        if self.proxy_renderer:self.proxy_renderer.cancel()

    def poll(self):
        if self.closed:return
        from edit_icons import refresh
        refresh()
        while not self.events.empty():
            kind,token,value,error=self.events.get()
            if kind=='photo_resize':
                self.busy=False;self.photo_resize_owner=None
                self.export_button.configure(state='normal');self.cancel_button.configure(state='disabled')
                index,clip,snapshot,frames=token
                if error:self.status.configure(text='İşlem iptal edildi.' if isinstance(error,RenderCancelled) else Message('Fotoğraf hazırlanamadı: {0}',str(error)))
                elif self.edits.clips==snapshot and clip.source_id in self.records:
                    record=self.records[clip.source_id];record['index'],record['model']=value
                    self.edits.sources[clip.source_id]=value[1]
                    self.edits.trim(index,clip.start_frame,frames)
                    if self.current==clip.source_id:self.refresh_source()
                    self.refresh_sequence();self.status.configure(text='')
                else:self.status.configure(text='Kurgu değişti; fotoğraf süresini yeniden ayarlayın.')
            elif kind=='layers':
                self.busy=False;self.export_button.configure(state='normal');self.cancel_button.configure(state='disabled')
                if not error:
                    self.edits.commit(self.pending_audio_clips or self.clips,force=True)
                    self.native_layers,self.layer_config,self.layer_canvas,metadata=value;self.proxy_key=None
                    self.music_source_duration=metadata.get('music_duration')
                    self.audio_durations=metadata.get('audio_durations',{})
                    if self.music_source_duration:self.audio_durations['legacy-music']=self.music_source_duration
                    if self.player:self.player.player.set_pause(1)
                    self.playback_surface.place_forget()
                    self.layer_summary.configure(text='Katmanlar etkin · zaman çizelgesinden final önizlemesini yeniden oluşturun.' if self.native_layers else 'Katman yok')
                self.pending_audio_clips=None
                self.prepare_assets();self.final_timeline.draw()
                self.final_timeline.detail.configure(text='')
                if token is not None and token.winfo_exists():token.status.configure(text=RawText(str(error)) if error else 'Uygulandı. Pencereyi kapatıp final önizlemesini oynatın.')
                elif error:self.status.configure(text='Ses aralığı uygulanamadı; kaynak süresini ve yumuşak geçiş sürelerini kontrol edin.')
                else:self.status.configure(text='Ses aralığı güncellendi.')
            elif kind=='proxy':
                self.proxy_busy=False
                self.cancel_button.configure(state='disabled');self.export_button.configure(state='normal')
                if error:self.status.configure(text=Message('Önizleme açılamadı: {0}',str(error)))
                elif token==self.proxy_key:
                    self.playback_surface.place(relx=0,rely=0,relwidth=1,relheight=1)
                    self.preview_caption.configure(text='')
                    self.player.open(value['path'],self.final_timeline.position)
                    self.status.configure(text='Final kurgu · düşük çözünürlüklü önizleme')
            elif kind=='audio_add':
                self.busy=False
                if error:self.status.configure(text=str(error));self.cancel_button.configure(state='disabled')
                else:self.apply_layers(value,None)
            elif kind=='track_wave':
                tid,key=token;self.track_wave_pending.discard(tid)
                track=next((t for t in self.audio_entries() if t['id']==tid),None)
                if track:
                    try:
                        st=Path(track['path']).stat();current=(track['path'],st.st_size,st.st_mtime_ns,track.get('source_start',0),track['duration'])
                    except OSError:current=None
                    if current==key:self.track_waves[tid]=(key,value if not error else ())
                self.prepare_assets();self.final_timeline.draw()
            elif kind=='assets':
                self.asset_pending.discard(token)
                if error:self.status.configure(text=Message('Medya önizlemesi hazırlanamadı: {0}',str(error)))
                self.asset_cache[token]=(ImageTk.PhotoImage(value[0],master=self),value[1]) if not error else (None,())
                while len(self.asset_cache)>100:self.asset_cache.pop(next(iter(self.asset_cache)))
                self.final_timeline.draw();self.prepare_assets()
            elif kind=='capabilities':
                if not error:
                    self.available={k:v for k,v in value.items() if v['video'] and v['audio']}
                    self.options['container'].configure(values=list(self.available));self.option_changed('container')
                else:self.result.configure(text=str(error))
            elif kind=='prepared':
                r=self.records[token];r['index']=value;r['error']=error
                if not error:
                    self.source_labels()
                    def finish(index=value,sid=token):
                        index.index_done.wait();return source_from_index(index,sid)
                    self._run('indexed',token,finish)
                if token==self.current:
                    self.refresh_source()
                    if not error:self.request_preview(0,exact=False)
            elif kind=='indexed':
                r=self.records[token];r['model']=value;r['error']=error
                if token==self.current:self.refresh_source()
            elif kind=='preview' and token==self.preview_request:
                if not error and value is not None:
                    image,frame,exact,context=value
                    self.displayed_preview=(token[0],frame,context)
                    self.preview_pixels=image;self.paint_preview()
                    model=self.records[token[0]]['model']
                    self.preview_caption.configure(text=Message('{0} · {1}',Message('Kaynak'),frame_label(model.pts,frame)) if exact else 'Yaklaşık önizleme')
                elif error:self.status.configure(text=Message('Önizleme açılamadı: {0}',str(error)))
            elif kind=='progress':self.progress.set(value)
            elif kind=='render':
                self.busy=False;self.export_button.configure(state='normal');self.cancel_button.configure(state='disabled')
                self.result.configure(text='İşlem iptal edildi.' if isinstance(error,RenderCancelled) else Message('Dışa aktarma başarısız: {0}',str(error)) if error else Message('Video hazır: {0}',value['path']))
                if not error and value.get('warnings'):
                    self.result.configure(text=tr(Message('Video hazır: {0}',value['path']))+'\n'+'\n'.join(tr(w) for w in value['warnings']))
        self.finish_timeline_drop()
        if self.player and self.playback_surface.winfo_ismapped():
            self.final_timeline.position=min(self.final_timeline.total(),self.player.tick());self.final_timeline.follow_position();self.final_timeline.draw()
        self.after(80,self.poll)

    def shutdown(self):
        for owner in self.photo_preparers:owner.cancelled.set()
        self.final_timeline.cancel_gesture()
        if self.preview_timer:self.after_cancel(self.preview_timer);self.preview_timer=None
        if self.proxy_renderer:self.proxy_renderer.cancel()
        if self.player:self.player.close();self.player=None
        self.asset_cancel.set()
        with self.asset_lock:
            for p in self.asset_processes:
                if p.poll() is None:p.terminate()
        self.asset_executor.shutdown(wait=False,cancel_futures=True)
        self.closed=True;self.preview_serial+=1;self.cancel();self.executor.shutdown(wait=False,cancel_futures=True)


