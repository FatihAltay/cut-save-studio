"""Modern source defaults and explicit, account-scoped local preferences."""
import json,hashlib,os
from pathlib import Path
import localized_widgets as ctk
from localization import RawText,Message
from platform_compat import modern_preference_file
from source_settings import source_defaults
from codec_options import FORMATS
from media_resize import validate_resize

class SourceSettings:
    def __init__(self,app):
        self.app=app;self.identity=None;self.baseline=None;self.overrides={};self.applying=False
        self.path=(Path(os.environ['SCS_DEV_STATE_DIR'])/'conversion-preferences-v1.json') if os.environ.get('SCS_DEV_STATE_DIR') else modern_preference_file('conversion-preferences-v1.json')
        self.note=ctk.CTkLabel(app.panel_convert,text='',justify='left',wraplength=560)
        self.note.pack(before=app.native_size_summary,fill='x',padx=20,pady=5)
        self.reset_button=ctk.CTkButton(app.panel_convert,text='Bu videonun ayarlarına dön',command=self.reset)
        self.reset_button.pack(before=self.note,fill='x',padx=20,pady=4)
    def scope(self):
        # Free desktop edition: no accounts. Keep the former guest key so
        # previously remembered settings stay valid.
        return hashlib.sha256(b'guest').hexdigest()+':'+self.app.combo_c_kategori.get()
    def read(self):
        try:
            if self.path.stat().st_size>65536:return {}
            data=json.loads(self.path.read_text(encoding='utf-8'))
            return data if isinstance(data,dict) else {}
        except (OSError,ValueError):return {}
    def save(self):
        data=self.read();data[self.scope()]=self.overrides
        self.path.parent.mkdir(parents=True,exist_ok=True)
        temporary=self.path.with_suffix('.tmp');temporary.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8');temporary.replace(self.path)
    def snapshot(self):
        app=self.app;selection=app.codec_options.snapshot() or {}
        return {'format':app.combo_c_hedef_fmt.get(),'resize':app.conversion_resize.snapshot(),
                'video':selection.get('video'),'audio':selection.get('audio'),'bitrate':selection.get('bitrate'),
                'video_bitrate':selection.get('video_bitrate',''),'compression':bool(app.chk_sikistir_aktif.is_on),
                'compression_rate':app.entry_tbitrate.get()}
    def capture(self):
        if not self.baseline or self.applying or not self.identity or self.identity[0]!=self.scope():return
        try:now=self.snapshot()
        except ValueError:return
        changes={key:value for key,value in now.items() if value!=self.baseline.get(key)}
        if changes:self.overrides.update(changes);self.save()
        self.baseline=now
    def remember(self,keys):
        if self.applying:return
        try:now=self.snapshot()
        except ValueError:return
        if not self.identity or self.identity[0]!=self.scope():
            stored=self.read().get(self.scope(),{});self.overrides=stored if isinstance(stored,dict) else {}
        self.overrides.update({key:now[key] for key in keys});self.save()
        if self.identity and self.identity[0]==self.scope():self.baseline=now
    def update(self,meta,key):
        identity=(self.scope(),key)
        if not meta.get('kind'):return
        if identity==self.identity:self.capture();return
        if self.app.btn_donustur_baslat.cget('state')=='disabled':return
        # Encoder discovery is already asynchronous in the existing controls.
        panel=self.app.codec_options
        if meta['kind']=='video' and not panel.available:
            panel.enabled.set(True);panel.toggle();return
        self.identity=identity;stored=self.read().get(self.scope(),{})
        self.overrides=stored if isinstance(stored,dict) else {}
        self.apply(meta)
    def apply(self,meta):
        app=self.app;self.applying=True
        try:
            warnings=[];selection={}
            if app.combo_c_kategori.get()=='Video Dönüştür':
                selection,warnings=source_defaults(meta,app.codec_options.available or {})
                reverse={v:k for k,v in FORMATS.items()};fmt=self.overrides.get('format',reverse.get(selection['format'],'MP4 (Evrensel)'))
                if fmt not in FORMATS:fmt='MP4 (Evrensel)';warnings.append('source_container_unavailable')
                app.combo_c_hedef_fmt.set(fmt);app.converter_format_degisti(fmt)
                panel=app.codec_options;panel.enabled.set(True);panel.toggle()
                for key,base in [('video',selection['video_codec']),('audio',selection['audio_codec'])]:
                    chosen=self.overrides.get(key,base);allowed=panel.available[FORMATS[fmt]][key]
                    if chosen not in allowed:warnings.append('codec_container_unavailable');chosen=allowed[0]
                    panel.menus[key].set(chosen)
                panel.menus['bitrate'].set(str(self.overrides.get('bitrate',selection['audio_bitrate'])));panel.audio_changed()
                panel.video_bitrate.delete(0,'end');panel.video_bitrate.insert(0,str(self.overrides.get('video_bitrate','')))
                app.chk_sikistir_aktif.set_state(bool(self.overrides.get('compression',False)))
                app.entry_tbitrate.delete(0,'end');app.entry_tbitrate.insert(0,str(self.overrides.get('compression_rate','4000')))
            resize=self.overrides.get('resize')
            try:validate_resize(resize)
            except ValueError:resize=None;warnings.append('invalid_saved_resize')
            panel=app.conversion_resize;panel.preset.set('Özel' if resize else 'Orijinal');panel.choose(panel.preset.get())
            if resize:
                for widget,k in ((panel.width,'width'),(panel.height,'height')):widget.delete(0,'end');widget.insert(0,str(resize[k]))
            panel.mode.set({'fit':'Oranı koru / sığdır','pad':'Kenarlık ekle','crop':'Ortadan kırp','stretch':'Esnet'}[(resize or {}).get('mode','fit')])
            panel.ratio.set('Kaynak / serbest')
            audio=Message('Ses yok') if not meta.get('has_audio') else (Message('{0} kbps (kaynak ölçümü)',round(meta['audio_bitrate_bps']/1000,1)) if meta.get('audio_bitrate_bps') else Message('Ses bitrate bilgisi yok; otomatik'))
            lines=[Message('Kaynak: {0} · {1} / {2} · {3}',RawText(meta.get('container') or meta.get('format_name') or '?'),RawText(meta.get('video_codec') or '—'),RawText(meta.get('audio_codec') or '—'),audio),Message('Yalnız elle değiştirilen ayarlar bu hesap için hatırlanır. 0 ses bitrate = otomatik kodlayıcı ayarı; aynı codec bit düzeyinde kopya değildir.')]
            if warnings:lines.append(Message('Kaynak ayarının tamamı desteklenmiyor; gösterilen uyumlu çıktı / otomatik ses ayarı kullanılacak.'))
            self.note.configure(text=Message('\n'.join('{%d}'%i for i in range(len(lines))),*lines));self.baseline=self.snapshot()
        finally:self.applying=False
    def reset(self):
        self.overrides={};self.save();self.apply(getattr(self.app,'conversion_source_metadata',{}))

def install(app):
    controller=app.conversion_source_settings=SourceSettings(app)
    # Commit explicit UI edits immediately; a fast next-file selection must not
    # depend on the metadata polling interval.
    panel=app.conversion_resize
    for widget,keys in ((panel.width,['resize']),(panel.height,['resize']),(app.codec_options.video_bitrate,['video_bitrate']),(app.entry_tbitrate,['compression_rate'])):
        widget.bind('<KeyRelease>',lambda event,keys=keys:controller.remember(keys),add='+')
    controls=[(panel.preset,['resize']),(panel.mode,['resize']),(panel.ratio,['resize']),(app.combo_c_hedef_fmt,['format'])]
    controls.extend((menu,[key]) for key,menu in app.codec_options.menus.items())
    for menu,keys in controls:
        original_command=menu.cget('command')
        def changed(value,callback=original_command,keys=keys):
            if callback:callback(value)
            controller.remember(keys)
        menu.configure(command=changed)
    original=app.donustur_islemini_baslat
    def start():
        if controller.identity and controller.identity[0].split(':',1)[0]!=controller.scope().split(':',1)[0]:
            controller.identity=None
            meta=getattr(app,'conversion_source_metadata',{})
            path=Path(getattr(app,'secili_donusturulecek_dosya','') or '')
            if path.is_file():
                stat=path.stat();controller.update(meta,(str(path),stat.st_size,stat.st_mtime_ns))
        controller.capture();return original()
    app.donustur_islemini_baslat=start
    app.btn_donustur_baslat.configure(command=start)
