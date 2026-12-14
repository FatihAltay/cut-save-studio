"""Photo posts in Modern's link panel (Instagram, X, Reddit, direct images).

The link panel only handles video/audio. When a photo-type link has no video,
this box offers the existing photo downloader (photo_download.py), with the
optional pixel art copy and its before/after preview. Classic never imports it.
"""
import os
import threading
from pathlib import Path
from urllib.parse import urlparse
import localized_widgets as ctk
from localization import Message, RawText
from modern_pixel_art import SAMPLE_NOTE

PHOTO_HOSTS=('instagram.com','www.instagram.com','x.com','www.x.com','twitter.com','www.twitter.com',
             'reddit.com','www.reddit.com','old.reddit.com')
IMAGE_SUFFIXES=('.jpg','.jpeg','.png','.webp','.tiff','.bmp','.gif')
OPTIONS={'quiet':True,'no_warnings':True,'socket_timeout':30,'retries':10,
         'http_headers':{'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36'}}


def is_photo_link(url):
    try:parts=urlparse(url.strip())
    except ValueError:return False
    if parts.scheme not in ('http','https'):return False
    return (parts.hostname or '').lower() in PHOTO_HOSTS or Path(parts.path).suffix.lower() in IMAGE_SUFFIXES


class PhotoDownloadBox(ctk.CTkFrame):
    def __init__(self,panel):
        super().__init__(panel.body);self.panel=panel;self.app=panel.winfo_toplevel()
        self.url='';self.worker=None;self.cancel=threading.Event()
        ctk.CTkLabel(self,text='Bu bağlantıda video yok; görseller fotoğraf olarak indirilebilir.',justify='left',anchor='w',wraplength=560).pack(fill='x',padx=12,pady=(10,4))
        from modern_pixel_art import PixelArtSection,sample_image
        self._sample=None;self.photo=None;self._photo_url=None
        def source():
            # The link's own first photo once it has been fetched; a neutral sample until then.
            if self.photo is not None:return self.photo
            if self._sample is None:self._sample=sample_image()
            return self._sample
        self.pixel=PixelArtSection(self,self.app,source,'copy',SAMPLE_NOTE);self.pixel.pack(fill='x',padx=4)
        self.button=ctk.CTkButton(self,text='Fotoğrafları indir',command=self.start);self.button.pack(anchor='w',padx=12,pady=(6,4))
        self.result=ctk.CTkLabel(self,text='',justify='left',anchor='w',wraplength=560);self.result.pack(fill='x',padx=12,pady=(0,10))

    def offer(self,url):
        """Show the box for this link (called when the link panel found no video)."""
        if self.worker and self.worker.is_alive():return
        self.url=url;self.result.configure(text='');self.button.configure(state='normal')
        # The panel's 'source unavailable' line is wrong for a photo post.
        self.panel.status.configure(text=RawText(''))
        if not self.winfo_manager():self.pack(fill='x',pady=(0,12),after=self.panel.status);self.lift()
        if self._photo_url!=url:
            self._photo_url=url;self.photo=None;self.pixel.note_text=SAMPLE_NOTE
            if self.pixel.settings is not None and not self.pixel.note.winfo_manager():self.pixel.note.pack(fill='x',pady=(0,6))
            self.pixel.changed()
            threading.Thread(target=self.fetch_preview,args=(url,),daemon=True).start()

    def fetch_preview(self,url):
        try:
            from photo_download import first_image
            image=first_image(url,self.options())
        except Exception:return
        def show():
            if self._photo_url!=url or not self.winfo_exists():return
            self.photo=image
            if self.pixel.settings is not None and self.pixel.note.winfo_manager():self.pixel.note.pack_forget()
            self.pixel.note_text='';self.pixel.changed()
        self.app.after(0,show)

    def options(self):
        options=dict(OPTIONS)
        cookie=getattr(self.app,'cookie_dosyasi',None)
        if getattr(self.app,'cookie_enabled',True) and cookie and os.path.isfile(cookie):
            from download_preferences import cookie_options
            options.update(cookie_options(True,cookie))
        return options

    def hide(self):
        if self.worker and self.worker.is_alive():self.cancel.set()
        if self.winfo_manager():self.pack_forget()

    def start(self):
        if not self.url or self.worker and self.worker.is_alive():return
        from desktop_url_panel import text
        folder=Path(self.panel.folder);pixel=self.pixel.snapshot();url=self.url
        self.cancel.clear();self.button.configure(state='disabled');self.result.configure(text='Fotoğraflar indiriliyor…')
        saved=[]
        def check():
            if self.cancel.is_set():raise RuntimeError('İşlem kullanıcı tarafından iptal edildi.')
        def on_image(result):
            paths=[result['path']]
            if pixel:
                from pixel_art_files import save_pixel_copy
                paths.append(str(save_pixel_copy(result['path'],pixel)))
            saved.extend(paths)
            for p in paths:self.app.after(0,lambda p=p:self.history(url,p))
        def select(items,fetch):
            ready=threading.Event();chosen=[]
            def show():
                from image_selection import ImageSelection
                transform=None
                if pixel:
                    from pixel_art_files import thumbnail_transform
                    transform=thumbnail_transform(pixel)
                ImageSelection(self.app,items,fetch,lambda v:(chosen.append(v),ready.set()),transform=transform)
            self.app.after(0,show)
            while not ready.wait(.2):check()
            return chosen[0]
        def run():
            try:
                from photo_download import download_photos
                download_photos(url,folder,self.options(),check,on_image,select)
                message=RawText(str(text('saved'))+': '+', '.join(Path(p).name for p in saved))
            except Exception:
                message=text('cancelled') if self.cancel.is_set() else text('error')
            self.app.after(0,lambda:self.done(message))
        self.worker=threading.Thread(target=run,daemon=True);self.worker.start()

    def done(self,message):
        if not self.winfo_exists():return
        self.result.configure(text=message);self.button.configure(state='normal')

    def history(self,url,path):
        try:self.app.gecmise_ekle(baslik=os.path.basename(path),yol=path,eylem='İndirildi',
                                  detaylar='PNG | Pixel art' if path.endswith('_pixel.png') or '_pixel_' in os.path.basename(path) else 'Fotoğraf',
                                  ayarlar={'link':url,'tur':'Sadece Fotoğraf'})
        except Exception:pass


def install(panel):
    panel.photo_box=PhotoDownloadBox(panel)
    return panel.photo_box
