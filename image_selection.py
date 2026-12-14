"""Shared gallery dialog. HTTP runs off-thread; all Tk work runs on its event loop."""
import ui_theme as brand
import io, queue, threading
import localized_widgets as ctk
from PIL import Image
from text_action import TextActionButton
from localization import Message

class ImageSelection(ctk.CTkToplevel):
    def __init__(self, app, items, fetch, done, transform=None):
        super().__init__(app)
        self.title('Görsel Seçimi'); self.geometry('680x560'); self.minsize(560,400)
        self.transient(app); self.configure(fg_color=brand.SURFACE)
        self.items=items; self.done=done; self.finished=False; self.stop=threading.Event()
        self.results=queue.SimpleQueue(); self.vars=[]; self.labels=[]; self.images=[]
        ctk.CTkLabel(self,text='İndirmek istediğiniz görselleri seçin',font=ctk.CTkFont(size=16,weight='bold')).pack(anchor='w',padx=16,pady=16)
        body=ctk.CTkScrollableFrame(self,fg_color=brand.SURFACE); body.pack(fill='both',expand=True,padx=16)
        for item in items:
            row=ctk.CTkFrame(body,fg_color='transparent'); row.pack(fill='x',pady=4)
            label=ctk.CTkLabel(row,text='…',width=90,height=78); label.pack(side='left',padx=8)
            check=ctk.CTkCheckBox(row,text=Message('Görsel {0}',item['index']))
            check.pack(side='left',padx=12); check.select(); self.vars.append(check); self.labels.append(label)
        controls=ctk.CTkFrame(self,fg_color='transparent'); controls.pack(fill='x',padx=16,pady=12)
        TextActionButton(controls,text='Tümünü Seç',width=100,command=lambda:self.select_all(True)).pack(side='left')
        TextActionButton(controls,text='Tümünü Kaldır',width=110,command=lambda:self.select_all(False)).pack(side='left')
        TextActionButton(controls,text='İptal',width=60,command=lambda:self.finish(None)).pack(side='left')
        self.submit=ctk.CTkButton(controls,text='Seçilenleri İndir',command=self.accept,fg_color=brand.BRAND_BLUE)
        self.submit.pack(side='right')
        self.protocol('WM_DELETE_WINDOW',lambda:self.finish(None))
        self.after_id=self.after(100,self.poll)
        def load():
            for i,item in enumerate(items):
                if self.stop.is_set(): break
                try:
                    payload=fetch(item)
                    with Image.open(io.BytesIO(payload)) as im:
                        im.load(); size=im.size
                        # Pixel art downloads show each candidate as it will be saved.
                        shown=transform(im) if transform else im
                        shown.thumbnail((86,76),Image.Resampling.NEAREST if transform else Image.Resampling.BICUBIC); thumbnail=shown.copy()
                    self.results.put((i,thumbnail,size))
                except Exception: self.results.put((i,None,None))
        threading.Thread(target=load,daemon=True).start()

    def select_all(self,value):
        for check in self.vars: check.select() if value else check.deselect()

    def accept(self):
        selected=[item['index'] for item,check in zip(self.items,self.vars) if check.get()]
        if selected: self.finish(selected)

    def poll(self):
        while not self.results.empty():
            i,im,size=self.results.get()
            if im is not None:
                image=ctk.CTkImage(im,size=im.size); self.images.append(image)
                self.labels[i].configure(text='',image=image)
                self.vars[i].configure(text=Message('Görsel {0} · {1}×{2}',self.items[i]['index'],*size))
        self.submit.configure(state='normal' if any(c.get() for c in self.vars) else 'disabled')
        self.after_id=self.after(100,self.poll)

    def finish(self,value):
        if self.finished:return
        self.finished=True; self.stop.set(); self.after_cancel(self.after_id)
        self.done(value); self.destroy()
