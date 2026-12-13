"""Modern-only layer controls; file probing/render preparation runs off Tk."""
from pathlib import Path
import copy
import localized_widgets as ctk
from tkinter import filedialog
from ui_theme import primary_style,secondary_style
from localization import RawText

def prepare(config,duration,owner,folder,*,metadata=None):
    from native_layer_media import prepare as prepare_native
    return prepare_native(config,duration,owner,folder,metadata=metadata)

class LayerDialog(ctk.CTkToplevel):
    def __init__(self,panel):
        super().__init__(panel);self.panel=panel;self.title('Görüntü katmanı ve müzik');self.geometry('780x720');self.minsize(560,480)
        if panel.winfo_toplevel().state()=='withdrawn':self.withdraw()
        self.protocol('WM_DELETE_WINDOW',self.close)
        self.config_snapshot=copy.deepcopy(getattr(panel,'layer_config',None) or {'source_gain_db':0})
        self.drop_frames={}
        self.paths={key:(self.config_snapshot.get(key) or {}).get('path','') for key in ('visual','music')};self.fields={};self.path_labels={}
        body=ctk.CTkScrollableFrame(self);body.pack(fill='both',expand=True,padx=12,pady=12)
        ctk.CTkLabel(body,text='Görüntü katmanı ve temel ses ayarları. Çoklu sesleri timeline üzerindeki Ses ekle ile ekleyin. 1080p piksel bütçesi.\nİşlem yerel bilgisayarda yapılır; kullanılabilir bellek ve disk alanı gerekir.\nZamanlar final çıktıya göredir; kesitleri değiştirince önizlemeyi yeniden üretin.',wraplength=690,justify='left').pack(fill='x',pady=8)
        for key,title in [('visual','Fotoğraf, logo veya ikinci video'),('music','Müzik veya ses dosyası')]:
            frame=ctk.CTkFrame(body);frame.pack(fill='x',pady=6);frame.grid_columnconfigure(1,weight=1);self.drop_frames[key]=frame
            ctk.CTkLabel(frame,text=title,font=ctk.CTkFont(size=15,weight='bold')).grid(row=0,column=0,columnspan=2,sticky='w',padx=10,pady=6)
            buttons=ctk.CTkFrame(frame,fg_color='transparent');buttons.grid(row=1,column=0,columnspan=2,sticky='ew',padx=10)
            ctk.CTkButton(buttons,text='Dosya seç / sürükle-bırak',command=lambda k=key:self.choose(k),**secondary_style()).pack(side='left')
            ctk.CTkButton(buttons,text='Kaldır',command=lambda k=key:self.choose(k,''),**secondary_style()).pack(side='right')
            label=ctk.CTkLabel(frame,text=RawText(Path(self.paths[key]).name if self.paths[key] else 'Dosya seçilmedi'),anchor='w',wraplength=650);label.grid(row=2,column=0,columnspan=2,sticky='ew',padx=10);self.path_labels[key]=label
            defaults={'start':0,'duration':min(5,max(.04,panel.plan().duration())) if panel.clips else 1,'source_start':0}
            defaults.update({'x':.65,'y':.05,'width':.3,'height':.3} if key=='visual' else {'gain_db':-12,'fade_in':.1,'fade_out':.1})
            defaults.update({k:v for k,v in (self.config_snapshot.get(key) or {}).items() if k!='path'})
            labels={'start':'Çıktıda başlangıç (sn)','duration':'Süre (sn)','source_start':'Dosyadan başlangıç (sn; fotoğrafta 0)','x':'Soldan (%)','y':'Üstten (%)','width':'Kutu genişliği (%)','height':'Kutu yüksekliği (%)','gain_db':'Ek ses seviyesi (−60…0 dB)','fade_in':'Yumuşak giriş (sn)','fade_out':'Yumuşak çıkış (sn)'}
            for row,(field,value) in enumerate(defaults.items(),3):
                ctk.CTkLabel(frame,text=labels[field],anchor='w').grid(row=row,column=0,sticky='w',padx=10,pady=3)
                entry=ctk.CTkEntry(frame);entry.insert(0,str(value*100 if field in ('x','y','width','height') else value));entry.grid(row=row,column=1,sticky='ew',padx=10,pady=3);self.fields[key,field]=entry
        ctk.CTkLabel(body,text='Video katmanının sesi kullanılmaz. Fotoğraf oranı ve saydamlığı korunur.\nFotoğrafta 8 MP güvenlik bütçesi; yerel dosyalarda web yükleme ve süre kotaları uygulanmaz.\nMikste −3 dB limiter; varsa normalizasyon toplam miks üzerine uygulanır.',wraplength=690,justify='left').pack(fill='x',pady=8)
        row=ctk.CTkFrame(body,fg_color='transparent');row.pack(fill='x')
        ctk.CTkLabel(row,text='Kaynak video sesi (−60…0 dB)').pack(side='left');self.gain=ctk.CTkEntry(row,width=100);self.gain.insert(0,str(self.config_snapshot['source_gain_db']));self.gain.pack(side='right')
        self.canvas=ctk.CTkOptionMenu(body,values=['İlk kaynak','1920x1080','1080x1920','1080x1080']);self.canvas.set(self.config_snapshot.get('canvas','İlk kaynak'));self.canvas.pack(fill='x',pady=8)
        self.status=ctk.CTkLabel(body,text='',wraplength=680);self.status.pack(fill='x')
        self.apply_button=ctk.CTkButton(body,text='Katmanları uygula',command=self.apply,**primary_style());self.apply_button.pack(pady=8)
        from native_drop import attach
        self.file_drops=[attach(frame,lambda paths,k=key:self.drop_files(k,paths),self.status) for key,frame in self.drop_frames.items()]
    def drop_files(self,key,paths):
        if self.panel.busy:return
        from native_drop import single_path,VIDEO_EXTENSIONS,PHOTO_EXTENSIONS,AUDIO_EXTENSIONS
        try:self.choose(key,single_path(paths,AUDIO_EXTENSIONS if key=='music' else VIDEO_EXTENSIONS|PHOTO_EXTENSIONS))
        except (ValueError,OSError) as exc:self.status.configure(text=RawText(str(exc)))
    def choose(self,key,path=None):
        if self.panel.busy:return
        if path is None:
            path=filedialog.askopenfilename(parent=self,title='Katman dosyası',filetypes=[('Medya','*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff *.mp4 *.mov *.mkv *.webm *.avi' if key=='visual' else '*.wav *.flac *.mp3 *.m4a *.aac *.ogg *.opus')])
            if not path:return
        if path:
            from native_drop import single_path,VIDEO_EXTENSIONS,PHOTO_EXTENSIONS,AUDIO_EXTENSIONS
            try:path=single_path([path],AUDIO_EXTENSIONS if key=='music' else VIDEO_EXTENSIONS|PHOTO_EXTENSIONS)
            except (ValueError,OSError) as exc:self.status.configure(text=RawText(str(exc)));return
        self.paths[key]=str(path);self.path_labels[key].configure(text=RawText(Path(path).name if path else 'Dosya seçilmedi'))
    def apply(self):
        if self.panel.busy:return
        try:
            config={'source_gain_db':float(self.gain.get()),'canvas':self.canvas.get(),'audio_tracks':copy.deepcopy(self.config_snapshot.get('audio_tracks',[]))}
            for key,path in self.paths.items():
                if path:config[key]={'path':str(Path(path).resolve()),**{field:float(entry.get())/(100 if field in ('x','y','width','height') else 1) for (kind,field),entry in self.fields.items() if kind==key}}
            if not self.panel.clips:raise ValueError('Önce kurguya bir kesit ekleyin.')
            self.panel.apply_layers(config,self)
        except (ValueError,OSError) as exc:self.status.configure(text=RawText(str(exc)))
    def close(self):
        if getattr(self.panel,'layer_dialog',None) is self and self.panel.busy:self.panel.cancel()
        self.destroy()

