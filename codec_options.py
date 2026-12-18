"""Opt-in Convert encoder controls; defaults keep existing conversion behavior."""
import ui_theme as brand
import queue,threading
import localized_widgets as ctk
from edit_engine import capabilities,VIDEO,AUDIO,LOSSLESS_AUDIO,FIXED_QUALITY_VIDEO,audio_bitrates,video_format,quality_arguments,video_encoder,SVT_AV1_PRESET

FORMATS={'MP4 (Evrensel)':'MP4','MOV (QuickTime)':'MOV','MKV':'MKV','WebM':'WebM'}

def validate_compression(selection,compressed):
    if compressed and selection and (selection.get('video_bitrate','').strip() or selection['video'] in FIXED_QUALITY_VIDEO):
        raise ValueError('Sıkıştırma hedefi ile özel video bitrate / sabit kalite codec birlikte kullanılamaz. Birini kapatın.')

def apply_codecs(command, selection):
    container=selection['container'];video=selection['video'];audio=selection['audio'];bitrate=int(selection['bitrate'])
    allowed=capabilities().get(container,{})
    if video not in allowed.get('video',[]) or audio not in allowed.get('audio',[]) or bitrate not in audio_bitrates(audio):
        raise ValueError('Unsupported container / encoder / bitrate')
    command=list(command)
    # '-threads' is dropped too: a fixed 2 (kept from the hosted service) made a
    # 1080p60 H.264 conversion about six times slower on a many-core desktop.
    for option in ('-preset','-profile:v','-level','-coder','-context','-slicecrc','-cpu-used','-row-mt','-deadline','-x264-params','-x265-params','-threads'):
        if option in command:
            i=command.index(option);del command[i:i+2]
    def replace(option,value):
        if option in command:command[command.index(option)+1]=str(value)
        else:command[-1:-1]=[option,str(value)]
    replace('-c:v',video_encoder(video));replace('-c:a',AUDIO[audio][0])
    replace('-pix_fmt',video_format(video))
    if audio in LOSSLESS_AUDIO or not bitrate:
        if '-b:a' in command:
            i=command.index('-b:a');del command[i:i+2]
    else:replace('-b:a',str(bitrate)+'k')
    if video=='AV1':
        if video_encoder('AV1')=='libsvtav1':replace('-preset',SVT_AV1_PRESET)
        else:replace('-cpu-used',6);replace('-row-mt',1)
    if video in ('VP8','VP9'):replace('-deadline','good');replace('-cpu-used',4)
    if video=='VP9':replace('-row-mt',1)  # without it libvpx-vp9 encodes each frame on one core
    if video in ('H.264','H.265'):replace('-preset','fast')
    # MKV defaults to stream-copy; an explicit codec selection must also encode at a useful quality.
    explicit=selection.get('video_bitrate','').strip()
    if video in FIXED_QUALITY_VIDEO or explicit:
        for option in ('-crf','-b:v','-q:v'):
            if option in command:
                i=command.index(option);del command[i:i+2]
    if video in FIXED_QUALITY_VIDEO:
        command[-1:-1]=quality_arguments(video)
    elif explicit:
        if not explicit.isdigit() or int(explicit)<=0:raise ValueError('Video bitrate must be positive')
        replace('-b:v',explicit+'k')
    elif not any(k in command for k in ('-crf','-b:v','-q:v')):replace('-crf',18)
    return command

def verify_codecs(metadata, selection):
    streams=metadata['streams'];v=next(s for s in streams if s['codec_type']=='video')
    if v['codec_name']!=VIDEO[selection['video']][1]:raise ValueError('Video codec verification failed')
    audio=[s for s in streams if s['codec_type']=='audio']
    if audio and audio[0]['codec_name']!=AUDIO[selection['audio']][1]:raise ValueError('Audio codec verification failed')
    names=metadata['format']['format_name'].split(',')
    required={'MP4':'mp4','MOV':'mov','MKV':'matroska','WebM':'webm'}[selection['container']]
    if required not in names:raise ValueError('Container verification failed')

class CodecOptions(ctk.CTkFrame):
    def __init__(self,parent):
        super().__init__(parent,fg_color='transparent')
        self.enabled=ctk.BooleanVar(value=False);self.container=None;self.available=None;self.events=queue.Queue();self.loading=False
        self.enable_check=ctk.CTkCheckBox(self,text='Özel codec ayarları',variable=self.enabled,command=self.toggle)
        self.enable_check.pack(anchor='w',pady=4)
        self.fields=ctk.CTkFrame(self,fg_color=brand.SURFACE);self.menus={}
        for row,(key,label,values) in enumerate([('video','Video codec',['H.264']),('audio','Ses codec',['AAC']),('bitrate','Ses bitrate · kbps',['48','96','128','192','256','320'])]):
            ctk.CTkLabel(self.fields,text=label,anchor='w').grid(row=row,column=0,sticky='w',padx=8,pady=4)
            menu=ctk.CTkOptionMenu(self.fields,values=values,width=170,height=28,fg_color=brand.SURFACE,button_color=brand.SEPARATION,button_hover_color=brand.SEPARATION,dynamic_resizing=False,command=lambda v:self.audio_changed())
            menu.set('192' if key=='bitrate' else values[0]);menu.grid(row=row,column=1,sticky='w',padx=4,pady=4);self.menus[key]=menu
        ctk.CTkLabel(self.fields,text='Video bitrate · kbps',anchor='w').grid(row=3,column=0,sticky='w',padx=8,pady=4)
        self.video_bitrate=ctk.CTkEntry(self.fields,width=170,height=28,border_width=1,border_color=brand.SEPARATION,fg_color=brand.SURFACE,placeholder_text='Otomatik')
        self.video_bitrate.grid(row=3,column=1,sticky='w',padx=4,pady=4)
        self.note=ctk.CTkLabel(self.fields,text='Encoder seçenekleri hazırlanıyor…',wraplength=400,text_color=brand.TEXT_SECONDARY,font=ctk.CTkFont(size=10));self.note.grid(row=4,column=0,columnspan=2,sticky='w',padx=8)
    def set_context(self,category,fmt):
        self.container=FORMATS.get(fmt) if category=='Video Dönüştür' else None
        self.enabled.set(False);self.fields.pack_forget()
    def toggle(self):
        if not self.enabled.get():self.fields.pack_forget();return
        self.fields.pack(fill='x')
        if self.available:self.refresh();return
        if self.loading:return
        self.loading=True
        def work():
            try:self.events.put((capabilities(),None))
            except Exception as exc:self.events.put((None,exc))
        threading.Thread(target=work,daemon=True).start();self.after(80,self.poll)
    def poll(self):
        if self.events.empty():self.after(80,self.poll);return
        self.available,error=self.events.get();self.loading=False
        if error:self.note.configure(text=str(error))
        else:self.refresh()
    def refresh(self):
        if self.container not in (self.available or {}):return
        for key in ('video','audio'):
            values=self.available[self.container][key];self.menus[key].configure(values=values);self.menus[key].set(values[0] if values else '')
        self.note.configure(text='');self.audio_changed()
    def audio_changed(self):
        audio=self.menus['audio'].get();menu=self.menus['bitrate'];values=list(map(str,audio_bitrates(audio)))
        menu.configure(values=values,state='disabled' if audio in LOSSLESS_AUDIO else 'normal')
        if menu.get() not in values:menu.set('192')
        fixed=self.menus['video'].get() in FIXED_QUALITY_VIDEO
        self.video_bitrate.configure(state='disabled' if fixed else 'normal')
        self.note.configure(text='ProRes HQ · FFV1 kayıpsız · MJPEG kalite 3; bitrate kullanılmaz.' if fixed else 'Boş video bitrate: mevcut kalite ayarı')
    def snapshot(self):
        if not self.enabled.get() or not self.container:return None
        if not self.available:raise ValueError('Encoder seçenekleri hazırlanıyor…')
        value='' if self.menus['video'].get() in FIXED_QUALITY_VIDEO else self.video_bitrate.get().strip()
        if self.menus['video'].get() not in FIXED_QUALITY_VIDEO and value and (not value.isdigit() or int(value)<=0):
            raise ValueError('Video bitrate must be positive')
        return {'container':self.container,**{k:v.get() for k,v in self.menus.items()},'video_bitrate':value}
