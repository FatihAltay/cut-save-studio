"""Resolution controls inside Modern conversion; Classic remains independent."""
import localized_widgets as ctk
from localization import RawText,Message
from media_resize import validate_resize,resolve_resize

ERRORS={'resize_dimensions_invalid':'Boyutlar 2–8192 tam sayı ve kutu en fazla 8,39 MP olmalı.','resize_mode_invalid':'Boyutlar 2–8192 tam sayı ve kutu en fazla 8,39 MP olmalı.','resize_pixel_budget':'Oran / boyut geçersiz veya 8,39 MP sınırını aşıyor.','resize_aspect_too_narrow':'Bu oranla çıktı çok dar olur; başka bir oran seçin.','resize_source_invalid':'Kaynağın boyutları okunamadı.'}

def error_text(error):
    text=str(error);return text if text in ERRORS.values() else ERRORS.get(text,RawText(text))

# At the 1050 px minimum window the conversion card leaves about 345 px for text;
# the old 520 px clipped both edges of the help text.
TEXT_WIDTH=330

PRESETS={'Orijinal':None,'640 × 360':(640,360),'1280 × 720':(1280,720),'1920 × 1080':(1920,1080),'3840 × 2160':(3840,2160),'Dikey 1080 × 1920':(1080,1920),'Kare sınır 1080 × 1080':(1080,1080),'Özel':None}

class ResizeControls(ctk.CTkFrame):
    def __init__(self,app):
        super().__init__(app.panel_convert);self.app=app
        ctk.CTkLabel(self,text='Çözünürlük — küçült / büyüt').pack(anchor='w',padx=8)
        self.preset=ctk.CTkOptionMenu(self,values=list(PRESETS),command=self.choose);self.preset.pack(fill='x',padx=8)
        self.width=ctk.CTkEntry(self,placeholder_text='Sınır genişliği (2–8192)');self.width.pack(fill='x',padx=8,pady=3)
        self.height=ctk.CTkEntry(self,placeholder_text='Sınır yüksekliği (2–8192)');self.height.pack(fill='x',padx=8,pady=3)
        self.ratio=ctk.CTkOptionMenu(self,values=['Kaynak / serbest','16:9','9:16','1:1','4:3','3:4','21:9','Özel oran'],command=self.choose_ratio);self.ratio.pack(fill='x',padx=8,pady=3)
        self.ratio_width=ctk.CTkEntry(self,placeholder_text='Özel oran genişliği');self.ratio_width.insert(0,'16');self.ratio_width.pack(fill='x',padx=8,pady=3)
        self.ratio_height=ctk.CTkEntry(self,placeholder_text='Özel oran yüksekliği');self.ratio_height.insert(0,'9');self.ratio_height.pack(fill='x',padx=8,pady=3)
        ctk.CTkButton(self,text='Özel oranı uygula',command=lambda:self.choose_ratio('Özel oran')).pack(fill='x',padx=8,pady=3)
        self.mode=ctk.CTkOptionMenu(self,values=['Oranı koru / sığdır','Kenarlık ekle','Ortadan kırp','Esnet']);self.mode.pack(fill='x',padx=8,pady=3)
        self.info=ctk.CTkLabel(self,text='',justify='left',wraplength=TEXT_WIDTH);self.info.pack(fill='x',padx=8)
        self.preview_button=ctk.CTkButton(self,text='Son gerçek çıktıyı önizle',command=self.preview,state='disabled');self.preview_button.pack(fill='x',padx=8,pady=3)
        self.help=ctk.CTkLabel(self,text=('Varsayılan: oranı koruyarak sığdır. Kenarlık, ortadan kırp ve esnet açık seçimdir. Video çift piksele yuvarlanır.\nStandart Lanczos; büyütme yeni ayrıntı üretmez. İşlem sınırı 8,39 MP / 8192 px. MP = genişlik × yükseklik / 1.000.000. UHD 3840 × 2160 = 8,29 MP.\nCodec ve sıkıştırma ayarları aynı işlemde uygulanır.'),justify='left',wraplength=TEXT_WIDTH,anchor='w');self.help.pack(fill='x',padx=8,pady=5)
        self.choose('Orijinal');self.after(400,self.tick)
    def choose(self,value):
        dims=PRESETS[value]
        for widget,n in zip((self.width,self.height),dims or (1920,1080)):
            widget.configure(state='normal');widget.delete(0,'end');widget.insert(0,str(n));widget.configure(state='normal' if value=='Özel' else 'disabled')
    def choose_ratio(self,value):
        if value=='Kaynak / serbest':self.preset.set('Orijinal');self.choose('Orijinal');return
        try:
            a,b=(int(self.ratio_width.get()),int(self.ratio_height.get())) if value=='Özel oran' else map(int,value.split(':'))
            if not 1<=a<=8192 or not 1<=b<=8192:raise ValueError()
            width=int(self.width.get()) if self.preset.get()!='Orijinal' else 1920
            height=max(2,round(width*b/a));validate_resize({'width':width,'height':height})
            self.preset.set('Özel');self.choose('Özel')
            for widget,n in ((self.width,width),(self.height,height)):widget.delete(0,'end');widget.insert(0,str(n))
        except ValueError:self.info.configure(text='Oran / boyut geçersiz veya 8,39 MP sınırını aşıyor.')
    def snapshot(self):
        if self.preset.get()=='Orijinal':return None
        try:
            value={'width':int(self.width.get()),'height':int(self.height.get())}
            mode={'Oranı koru / sığdır':'fit','Kenarlık ekle':'pad','Ortadan kırp':'crop','Esnet':'stretch'}[self.mode.get()]
            if mode!='fit':value['mode']=mode
            return validate_resize(value)
        except ValueError:raise ValueError('Boyutlar 2–8192 tam sayı ve kutu en fazla 8,39 MP olmalı.')
    def dimensions(self,meta):
        if not meta.get('width') or not meta.get('height'):return None
        return resolve_resize(meta['width'],meta['height'],self.snapshot(),video=meta.get('kind')=='video')
    def tick(self):
        if not self.winfo_exists():return
        self.refresh()
        self.after(400,self.tick)
    def refresh(self):
        visible=self.app.combo_c_kategori.get() in ('Video Dönüştür','Görsel Formatı Değiştir')
        if visible and not self.winfo_manager():self.pack(before=self.app.native_size_summary,fill='x',padx=20,pady=8)
        elif not visible:self.pack_forget()
        # This runs every 400 ms: re-configuring unchanged widgets redrew them each
        # time and, while scrolling, left half-drawn copies of the help text on screen.
        def state(widget,value):
            if widget.cget('state')!=value:widget.configure(state=value)
        state(self.preview_button,'normal' if getattr(self.app,'_convert_last_output',None) else 'disabled')
        if self.app.combo_c_kategori.get()=='Görsel Formatı Değiştir':
            fmt=self.app.combo_c_hedef_fmt.get()
            state(self.app.image_quality,'normal' if fmt=='JPG / JPEG' or fmt=='WEBP' and not self.app.image_lossless.get() else 'disabled')
            state(self.app.image_lossless,'normal' if fmt=='WEBP' else 'disabled')
            state(self.app.image_alpha,'normal' if fmt in ('JPG / JPEG','BMP') else 'disabled')
        try:
            meta=getattr(self.app,'conversion_source_metadata',{});dims=self.dimensions(meta)
            if dims:
                direction='Büyütme' if dims[0]>meta['width'] or dims[1]>meta['height'] else 'Küçültme' if dims!=(meta['width'],meta['height']) else 'Orijinal'
                text=Message('Orijinal: {0} × {1} → Çıktı: {2} × {3} · {4}',meta['width'],meta['height'],dims[0],dims[1],Message(direction))
            else:text='Kaynak seçildiğinde boyutlar gösterilir.'
        except ValueError as e:text=error_text(e)
        key=(str(text),getattr(text,'values',None))
        if getattr(self,'_info_key',None)!=key:
            self._info_key=key;self.info.configure(text=text)
    def preview(self):
        from pathlib import Path
        path=getattr(self.app,'_convert_last_output',None)
        if not path or not Path(path).is_file():return
        if getattr(self,'preview_window',None) and self.preview_window.winfo_exists():
            self.preview_window.lift();return
        window=self.preview_window=ctk.CTkToplevel(self);window.title('Gerçek dönüşüm çıktısı');window.geometry('680x480')
        ctk.CTkLabel(window,text=RawText(Path(path).name),wraplength=620).pack(pady=8)
        player=None;closed=False
        def close():
            nonlocal closed
            if closed:return
            closed=True
            if player:player.close()
            if window.winfo_exists():window.destroy()
        window.protocol('WM_DELETE_WINDOW',close);window.bind('<Escape>',lambda e:close())
        window.bind('<Destroy>',lambda e:close() if e.widget==window else None,add='+')
        try:
            if Path(path).suffix.lower() in ('.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff','.ico'):
                from PIL import Image,ImageOps
                with Image.open(path) as image:im=ImageOps.exif_transpose(image).copy()
                im.thumbnail((620,340));photo=ctk.CTkImage(light_image=im,dark_image=im,size=im.size)
                label=ctk.CTkLabel(window,text='',image=photo);label.image=photo;label.pack()
            else:
                import tkinter as tk
                from sequence_playback import SequencePlayer
                surface=tk.Frame(window,bg='black',height=340);surface.pack(fill='both',expand=True);window.update_idletasks()
                player=SequencePlayer(surface);window.preview_player=player;player.open(path,end=5)
                ctk.CTkLabel(window,text='Gerçek çıktının ilk 5 saniyesi; yeniden kodlama yapılmaz.').pack()
        except Exception:
            ctk.CTkLabel(window,text='Bu çıktı yerel önizleyicide açılamadı; dosya geçmişten açılabilir.').pack()
        ctk.CTkButton(window,text='Kapat',command=close).pack(pady=8)

def install(app):app.conversion_resize=ResizeControls(app)
