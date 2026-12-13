"""Modern archive presentation. History schema and application actions stay unchanged."""
from pathlib import PureWindowsPath
import os,subprocess,tkinter as tk
import localized_widgets as ctk
import ui_theme as brand
from localization import Message,RawText
from history_presenter import details_text
from ui_tooltip import Tooltip
from ambient_surface import AmbientSurface,render_archive
from PIL import ImageTk
from media_thumbnail import request as request_thumbnail


class ArchiveSurface(AmbientSurface):
    """Low-intensity, cached glow with a neutral outer edge."""
    def paint(self,palette):
        self.palette=palette
        self.configure(background=palette['SURFACE'])
        size=(max(64,self.winfo_width()),max(64,self.winfo_height()))
        signature=(size,self.active,tuple(palette.items()))
        if signature==self.signature:return
        self.signature=signature
        self.photo=ImageTk.PhotoImage(render_archive(*size,palette,self.active),master=self)
        self.itemconfigure(self.item,image=self.photo)


def reveal(path):
    # Pass the complete Unicode path as an argument, never as shell code.
    subprocess.Popen(['explorer.exe','/select,',os.path.normpath(path)])


class LibraryRecord(ctk.CTkFrame):
    def __init__(self,parent,app,record,format_audio,format_duration,format_time):
        super().__init__(parent,fg_color=brand.SURFACE,corner_radius=16,border_width=0)
        self.app=app;self.record=record;self.last_width=0
        self.pack(fill='x',padx=0,pady=(0,12))
        self.light=ArchiveSurface(self,{k:getattr(brand,k) for k in brand.DARK})
        self.light.place(x=0,y=0,relwidth=1,relheight=1)
        self.content=ctk.CTkFrame(self,fg_color=brand.CARD_SURFACE,corner_radius=14)
        self.content.grid(row=0,column=0,sticky='ew',padx=14,pady=14)
        self.content.grid_columnconfigure(0,weight=1)
        self.grid_columnconfigure(0,weight=1)
        path=record.get('path','');action=record.get('eylem','İndirildi')
        self.failed=path=='HATA_OLUSTU' or 'İndirilemedi' in action or 'lamadı' in action
        self.exists=os.path.exists(path) and not self.failed
        self.selection=tk.BooleanVar(value=False);app.secili_ogeler[path]=self.selection
        self.header=ctk.CTkFrame(self.content,fg_color='transparent',corner_radius=0)
        self.header.grid(row=0,column=0,sticky='ew',padx=12,pady=(12,10));self.header.grid_columnconfigure(1,weight=1)
        self.thumbnail=ctk.CTkLabel(self.header,text=RawText(PureWindowsPath(path).suffix.upper().lstrip('.') or '—'),width=80,height=60,text_color=brand.TEXT_MUTED)
        self.thumbnail.grid(row=1,column=0,padx=(0,12),pady=(10,0),sticky='nw')
        self.thumbnail_ready=False;self.thumbnail_job=None
        self.thumbnail_job=self.after(100,self.load_thumbnail)
        self.select=ctk.CTkCheckBox(self.header,text='',width=18,variable=self.selection,
            command=self.selection_changed,checkbox_width=14,checkbox_height=14)
        self.select.grid(row=0,column=2,sticky='ne',padx=(8,0),pady=1)
        self.title=ctk.CTkLabel(self.header,text=RawText(record.get('title','Bilinmeyen Medya')),
            font=ctk.CTkFont(size=14,weight='bold'),anchor='w',justify='left',wraplength=240)
        self.title.grid(row=0,column=0,columnspan=2,sticky='ew');Tooltip(self.title,lambda:RawText(record.get('title','')))
        status_color=brand.DANGER_RED if self.failed else brand.REORDER_GREEN
        self.status=ctk.CTkLabel(self.header,text=Message(action),text_color=status_color,
            font=ctk.CTkFont(size=12),anchor='w',justify='left',wraplength=250)
        self.status.grid(row=1,column=1,sticky='ew',pady=(10,0))
        if not self.exists:
            self.thumbnail.grid_remove()
            self.status.grid_configure(column=0,columnspan=2)
            if not self.failed:
                self.status.configure(text='Kaynak dosya bulunamadı',text_color=brand.TEXT_SECONDARY)
        detail=details_text(record.get('detaylar','Detay yok'))
        if isinstance(detail,Message) and detail.source=='Tür: {0} | Boyut: {1} | Süre: {2}':
            detail=Message('{0} · {1}\nİşlem süresi: {2}',*detail.values)
        self.meta=ctk.CTkLabel(self.content,text=detail,text_color=brand.TEXT_SECONDARY,
            font=ctk.CTkFont(size=12),anchor='w',justify='left',wraplength=250)
        self.meta.grid(row=2,column=0,sticky='ew',padx=12,pady=(0,6))
        date=' '.join(str(record.get(k,'')) for k in ('tarih','saat')).strip()
        self.date=ctk.CTkLabel(self.content,text=RawText(date),text_color=brand.TEXT_MUTED,
            font=ctk.CTkFont(size=12),anchor='w')
        self.date.grid(row=3,column=0,sticky='ew',padx=12)
        self.path_label=ctk.CTkLabel(self.content,text=RawText('…\\'+PureWindowsPath(path).parent.name) if self.exists else
            ('İşlem iptal edildi' if action=='İptal Edildi' else 'İşlem Başarısız Oldu' if self.failed else '[Silindi / Taşındı]'),
            text_color=brand.TEXT_MUTED,font=ctk.CTkFont(size=12),anchor='w',justify='left',wraplength=250)
        self.path_label.grid(row=4,column=0,sticky='ew',padx=12,pady=(0,8))
        Tooltip(self.path_label,lambda:RawText(path))
        self.actions=ctk.CTkFrame(self.content,fg_color='transparent',corner_radius=0)
        self.actions.grid(row=5,column=0,sticky='ew',padx=12,pady=(0,12))
        self.action_buttons=[]
        def button(text,command):
            b=ctk.CTkButton(self.actions,text=text,height=32,width=95,fg_color='transparent',
                text_color=brand.PRIMARY_ACTION,hover=False,border_width=0,command=command)
            # Initial Configure may occur before this callback is bound. Actions
            # must be mapped from construction, not wait for a future resize.
            b.grid(row=len(self.action_buttons),column=0,sticky='w',padx=2,pady=1)
            self.action_buttons.append(b);return b
        if self.exists:button('Dosyayı Göster',lambda:reveal(path))
        settings=record.get('ayarlar',{})
        if settings:button('Ön Ayara Geri Git',lambda:app.on_ayara_geri_git(settings))
        cuts=settings.get('cuts',[])
        self.cut_body=None;self.cuts_open=False;self.cut_controls=None
        if cuts:
            self.cut_body=ctk.CTkScrollableFrame(self.content,fg_color=brand.CARD_SURFACE,height=app.arsiv_sekme_yuksekligi,corner_radius=0)
            for index,cut in enumerate(cuts):
                start,end=cut.get('st',0),cut.get('en',0)
                sound=format_audio(cut) if cut.get('norm') else Message('Doğal Ses')
                label=ctk.CTkLabel(self.cut_body,text=Message('#{0}: {1} - {2} ({3}){4}',index+1,
                    format_time(start),format_time(end),format_duration(end-start),Message(' · {0}',sound)),
                    justify='left',anchor='w',wraplength=240,text_color=brand.TEXT_SECONDARY)
                label.pack(fill='x',pady=5)
            button(Message('Kesitler · {0}',len(cuts)),self.toggle_cuts)
            self.cut_controls=ctk.CTkFrame(self.content,fg_color='transparent',corner_radius=0)
            grip=ctk.CTkLabel(self.cut_controls,text='↕',width=32,cursor='sb_v_double_arrow',text_color=brand.TEXT_SECONDARY)
            grip.pack(side='left');Tooltip(grip,lambda:'Yüksekliği ayarlamak için sürükleyin')
            grip.bind('<Button-1>',self.resize_start)
            grip.bind('<B1-Motion>',self.resize_cuts)
            grip.bind('<ButtonRelease-1>',lambda e:app.ayarlari_kaydet())
            self.reset_height=ctk.CTkButton(self.cut_controls,text='Sekme Uzunluğunu Sıfırla',height=28,width=180,
                fg_color='transparent',text_color=brand.PRIMARY_ACTION,hover=False,border_width=0,
                command=lambda:app.arsiv_sekme_yukseklik_sifirla(self.cut_body))
            self.reset_height.pack(side='right')
        # A DPI or page change makes Tk settle the list in many steps; every
        # card used to rewrap at each intermediate width (12 000+ events).
        self.resize_job=None
        self.bind('<Configure>',self.schedule_resize,add='+')
        self.bind('<Map>',self.schedule_resize,add='+')
        for w in (self,self.header,self.title,self.status,self.meta,self.date,self.path_label,self.actions,*self.action_buttons):
            w.bind('<Enter>',lambda e:self.light.set_active(True),add='+')
            w.bind('<Leave>',lambda e:self.light.set_active(self.selection.get()),add='+')
        self.select.bind('<FocusIn>',lambda e:self.light.set_active(True),add='+')
        self.select.bind('<FocusOut>',lambda e:self.light.set_active(self.selection.get()),add='+')
        self.after_idle(lambda:self.resize(None))
    def load_thumbnail(self):
        if not self.winfo_exists():return
        if self.winfo_ismapped():
            image,done=request_thumbnail(self.record.get('path',''))
            if done:
                self.thumbnail_ready=image is not None
                if image is not None:
                    self.thumbnail_image=ctk.CTkImage(light_image=image,dark_image=image,size=image.size)
                    self.thumbnail.configure(text='',image=self.thumbnail_image)
                return
        self.thumbnail_job=self.after(150,self.load_thumbnail)
    def destroy(self):
        if self.thumbnail_job is not None:self.after_cancel(self.thumbnail_job)
        if getattr(self,'resize_job',None) is not None:self.after_cancel(self.resize_job)
        super().destroy()
    def selection_changed(self):self.light.set_active(self.selection.get())
    def resize_start(self,event):
        self.drag_y=event.y_root;self.drag_height=self.cut_body.cget('height')
    def resize_cuts(self,event):
        height=max(60,min(360,self.drag_height+event.y_root-self.drag_y))
        self.cut_body.configure(height=height);self.app.arsiv_sekme_yuksekligi=height
    def toggle_cuts(self):
        self.cuts_open=not self.cuts_open
        if not self.cuts_open:self.cut_body.grid_remove();self.cut_controls.grid_remove()
        else:
            self.cut_body.grid(row=6,column=0,sticky='ew',padx=0,pady=(0,4))
            self.cut_controls.grid(row=7,column=0,sticky='ew',padx=0,pady=(0,8))
    def schedule_resize(self,event=None):
        if self.resize_job is None:self.resize_job=self.after(40,self.run_resize)
    def run_resize(self):
        self.resize_job=None
        if self.winfo_exists():self.resize(None)
    def resize(self,event):
        # CTkFrame.bind forwards Configure from its internal canvas.
        # The Archive pane is usually hidden. Unmapped, a card's width is its
        # own requested width, so rewrapping to it grew the list step by step
        # (314 -> 1075 px, seconds of relayout per refresh or scaling change).
        # Hidden cards wrap to the width they will have when shown; <Map>
        # rewraps to the real width.
        if self.winfo_ismapped():
            width=self.winfo_width();self.app.library_card_width=(width,self._get_widget_scaling())
        else:
            known,scale=getattr(self.app,'library_card_width',(0,1.0))
            current=self._get_widget_scaling()
            width=round(known*current/scale) if known else round(326*current)
        if width==self.last_width:return
        self.last_width=width;available=max(100,width-52)
        self.title.configure(wraplength=max(90,available-28))
        # Only the presentation is abbreviated; tooltip and record retain the name.
        full=str(self.record.get('title',''))
        capacity=max(18,int(max(90,available-28)/7)*2)
        shown=full if len(full)<=capacity else full[:capacity-9]+'…'+full[-8:]
        self.title.configure(text=RawText(shown))
        self.status.configure(wraplength=max(90,available-120))
        for label in (self.meta,self.path_label):label.configure(wraplength=available)
        columns=2 if available>=220 else 1
        for index,b in enumerate(self.action_buttons):b.grid(row=index//columns,column=index%columns,sticky='w',padx=2,pady=1)
        self.actions.grid_columnconfigure(tuple(range(columns)),weight=1)


def refresh(app,format_audio,format_duration,format_time):
    # Sixty cards are ~1 750 CTk widgets: building and laying them out took
    # 4-6 s per refresh (start-up, every finished download) and every scaling
    # change re-laid them out, although the Archive pane is usually hidden.
    # Build only when the pane is visible; its <Map> builds a deferred refresh.
    if not getattr(app,'_library_map_bound',False):
        app._library_map_bound=True
        def shown(event=None):
            if getattr(app,'library_pending',False) and app.sag_frame.winfo_ismapped():
                app.library_pending=False;refresh(app,format_audio,format_duration,format_time)
        app.sag_frame.bind('<Map>',lambda e:app.after_idle(shown),add='+')
    for widget in app.gecmis_listesi.winfo_children():widget.destroy()
    app.secili_ogeler.clear();app.library_records=[]
    if not app.sag_frame.winfo_ismapped():
        app.library_pending=True;return
    app.library_pending=False;records=app.gecmisi_oku()
    if not records:
        empty=ctk.CTkFrame(app.gecmis_listesi,fg_color='transparent',corner_radius=0)
        empty.pack(fill='x',padx=18,pady=(36,20))
        ctk.CTkLabel(empty,text='▤',font=ctk.CTkFont(size=28),text_color=brand.PRIMARY_ACTION).pack(pady=(0,14))
        ctk.CTkLabel(empty,text='Kütüphaneniz hazır',font=ctk.CTkFont(size=16,weight='bold')).pack()
        ctk.CTkLabel(empty,text='Tamamlanan işlemler burada görünür. Dosyalarınıza ve kayıtlı ayarlarınıza buradan ulaşabilirsiniz.',
            text_color=brand.TEXT_SECONDARY,wraplength=240,justify='center').pack(pady=10)
    # Build the first cards now and the rest in small batches so the pane
    # paints at once and the window stays responsive with a long history.
    generation=getattr(app,'library_generation',0)+1;app.library_generation=generation
    pending=list(records)
    def build(count):
        if getattr(app,'library_generation',0)!=generation or not app.gecmis_listesi.winfo_exists():return
        for record in pending[:count]:
            app.library_records.append(LibraryRecord(app.gecmis_listesi,app,record,format_audio,format_duration,format_time))
        del pending[:count]
        if pending:app.after(15,lambda:app.after_idle(lambda:build(8)))
    build(8)
