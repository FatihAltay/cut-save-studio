"""Pixel art controls for Modern: image conversion, photo downloads and thumbnails.

One shared section (settings + before/after preview) is used wherever pixel art
can be chosen. The pixel_art engine is imported only when a section is opened,
so start-up is unchanged and Classic never loads any of this.
"""
import os
import threading
import tkinter as tk
import localized_widgets as ctk
from localization import Message, RawText

BUILTIN_FORMATS=('PNG','JPG / JPEG','WEBP','BMP','TIFF','ICO')
IMAGE_CATEGORY='Görsel Formatı Değiştir'
PHOTO_KIND='Sadece Fotoğraf'
TEXT_WIDTH=330
PREVIEW_BOX=(330,200)
PREVIEW_TALL=320  # portrait pictures may grow to this height instead of shrinking
DEBOUNCE_MS=150
SAMPLE_NOTE='Örnek görsel: bağlantıdaki görseller indirilmeden önizlenemez. Birden çok görselli gönderilerde seçim penceresi görselleri pixel art olarak gösterir.'


def _palette(widget):
    from desktop_workspace_colors import PALETTES
    app=widget.winfo_toplevel()
    return PALETTES.get(getattr(getattr(app,'theme_transition',None),'value','dark'),PALETTES['dark'])


def sample_image():
    """Neutral built-in picture for previews that have no local source yet."""
    from PIL import Image,ImageDraw
    w,h=640,400
    sky=Image.linear_gradient('L').resize((w,h))
    im=Image.merge('RGB',(sky.point(lambda v:250-v//3),sky.point(lambda v:170+v//4),sky.point(lambda v:225+v//10)))
    d=ImageDraw.Draw(im)
    d.ellipse((470,50,580,160),fill=(255,206,96))
    d.polygon([(0,400),(150,230),(300,400)],fill=(86,120,96))
    d.polygon([(130,400),(330,120),(560,400)],fill=(70,88,120))
    d.polygon([(285,185),(330,120),(375,185)],fill=(244,246,250))
    d.rectangle((0,360,w,h),fill=(60,96,70))
    return im


class BeforeAfter(ctk.CTkFrame):
    """Original on the left of a draggable bar, result on the right."""

    def __init__(self,master,text='',box=PREVIEW_BOX,tall=PREVIEW_TALL):
        super().__init__(master,fg_color='transparent')
        import customtkinter
        self.scale=customtkinter.ScalingTracker.get_widget_scaling(self)
        self.box,self.tall=box,tall
        w,h=(round(v*self.scale) for v in box)
        self.canvas=tk.Canvas(self,width=w,height=h,highlightthickness=1,bd=0,takefocus=1,cursor='sb_h_double_arrow')
        self.canvas.pack(anchor='center')
        self.before=self.after_image=None;self.photo=None;self.split=0.5;self.text=text
        self.canvas.bind('<Button-1>',self.drag);self.canvas.bind('<B1-Motion>',self.drag)
        self.canvas.bind('<Left>',lambda e:self.nudge(-.05));self.canvas.bind('<Right>',lambda e:self.nudge(.05))
        self.canvas.bind('<FocusIn>',lambda e:self.draw());self.canvas.bind('<FocusOut>',lambda e:self.draw())
        self.draw()

    def set_images(self,before,after):
        self.before,self.after_image=before,after;self.text=''
        height=max(round(self.box[1]*self.scale),before.height)
        if int(self.canvas['height'])!=height:self.canvas.configure(height=height)
        self.draw()

    def set_text(self,text):
        self.before=self.after_image=None;self.text=text;self.draw()

    def drag(self,event):
        self.canvas.focus_set()
        if self.before is None:return
        left=(int(self.canvas['width'])-self.before.width)//2
        self.split=min(1,max(0,(event.x-left)/max(1,self.before.width)));self.draw()

    def nudge(self,delta):
        self.split=min(1,max(0,self.split+delta));self.draw()

    def draw(self):
        from localization import tr
        c=self.canvas;p=_palette(self);c.delete('all')
        focused=c.focus_get() is c
        c.configure(background=p['panel'],highlightbackground=p['focus'] if focused else p['divider'],highlightcolor=p['focus'])
        W,H=int(c['width']),int(c['height'])
        if self.before is None:
            c.create_text(W//2,H//2,text=tr(self.text),fill=p['muted'],width=W-24,justify='center')
            return
        from PIL import ImageTk
        b,a=self.before,self.after_image;x=round(b.width*self.split)
        composed=a.copy()
        if x>0:composed.paste(b.crop((0,0,x,b.height)),(0,0))
        self.photo=ImageTk.PhotoImage(composed,master=c)
        left,top=(W-b.width)//2,(H-b.height)//2
        c.create_image(left,top,image=self.photo,anchor='nw')
        # Monochrome bar over the picture: white with a black shadow reads on any image.
        line,shade,ring='#FFFFFF','#000000','#000000'
        bx=left+x;cy=top+b.height//2;r=round(9*self.scale)
        c.create_line(bx+1,top,bx+1,top+b.height,fill=shade,width=3)
        c.create_line(bx,top,bx,top+b.height,fill=line,width=2)
        c.create_oval(bx-r-1,cy-r-1,bx+r+1,cy+r+1,fill=ring,outline='')
        c.create_oval(bx-r,cy-r,bx+r,cy+r,fill=line,outline='')
        c.create_text(bx-r//2-1,cy,text='‹',fill=ring);c.create_text(bx+r//2+1,cy,text='›',fill=ring)
        pad=round(6*self.scale)
        for anchor,xx,label in (('nw',left+pad,tr('Önce')),('ne',left+b.width-pad,tr('Sonra'))):
            t=c.create_text(xx,top+pad,text=label,anchor=anchor,fill='#FFFFFF')
            box=c.bbox(t);bg=c.create_rectangle(box[0]-4,box[1]-2,box[2]+4,box[3]+2,fill='#000000',outline='')
            c.tag_lower(bg,t)


class PixelArtSection(ctk.CTkFrame):
    """Pixel art settings with a before/after preview.

    mode='effect': header is 'Efekt: Yok / Pixel art' (image conversion).
    mode='copy':   header is a checkbox that adds a pixel art PNG copy (downloads).
    source():      returns a local image path, a PIL image, or None.
    """

    def __init__(self,master,app,source,mode='effect',note=''):
        super().__init__(master);self.app=app;self.source=source;self.mode=mode;self.note_text=note
        self.settings=None;self._pending=None;self._generation=0
        self._cache_key=None;self._cache=None;self._lock=threading.Lock()
        if mode=='effect':
            # One click turns the effect on; no separate 'Effect: None' menu.
            self.effect=ctk.CTkCheckBox(self,text='Pixel art',command=self.toggled)
            self.effect.pack(anchor='w',padx=8,pady=(6,4))
        else:
            self.effect=ctk.CTkCheckBox(self,text='Pixel art kopyası da kaydet (PNG)',command=self.toggled)
            self.effect.pack(anchor='w',padx=8,pady=(6,4))

    def build_settings(self):
        import pixel_art
        self.engine=pixel_art;self.palette_keys=list(pixel_art.PALETTES)
        frame=self.settings=ctk.CTkFrame(self,fg_color='transparent')
        low,high=pixel_art.LEVEL_RANGE
        row=ctk.CTkFrame(frame,fg_color='transparent');row.pack(fill='x')
        ctk.CTkLabel(row,text='Pixel art düzeyi').pack(side='left')
        self.block_value=ctk.CTkLabel(row,text=RawText('3 / 10'));self.block_value.pack(side='right')
        # 0 = colours only, 10 = largest pixels; relative to each image's size.
        # Gentle default: from about 5 up, photos start to look like a censor mosaic.
        self.block=ctk.CTkSlider(frame,from_=low,to=high,number_of_steps=high-low,command=self.block_moved)
        self.block.set(3);self.block.pack(fill='x',pady=(0,2))
        ends=ctk.CTkFrame(frame,fg_color='transparent');ends.pack(fill='x',pady=(0,4))
        ctk.CTkLabel(ends,text='Yalnız renk',font=ctk.CTkFont(size=11)).pack(side='left')
        ctk.CTkLabel(ends,text='İri pikseller',font=ctk.CTkFont(size=11)).pack(side='right')
        ctk.CTkLabel(frame,text='Renk sayısı').pack(anchor='w')
        choices=[str(n) for n in pixel_art.COLOR_CHOICES]
        self.colors=ctk.CTkOptionMenu(frame,values=choices,command=lambda _v:self.changed())
        self.colors.set('32' if '32' in choices else choices[0]);self.colors.pack(fill='x',pady=(0,4))
        ctk.CTkLabel(frame,text='Palet').pack(anchor='w')
        self.palette=ctk.CTkOptionMenu(frame,values=[pixel_art.PALETTE_LABELS[k] for k in self.palette_keys],command=lambda _v:self.palette_changed())
        self.palette.set(pixel_art.PALETTE_LABELS[self.palette_keys[0]]);self.palette.pack(fill='x',pady=(0,4))
        self.dither=ctk.CTkCheckBox(frame,text='Titreme (dither)',command=self.changed);self.dither.pack(anchor='w',pady=3)
        self.native=ctk.CTkCheckBox(frame,text='Küçük çıktı (blok başına 1 piksel)',command=self.changed);self.native.pack(anchor='w',pady=3)
        self.jpeg_hint=ctk.CTkLabel(frame,text='Pixel art için PNG önerilir; JPEG pikselleri bulanıklaştırır.',justify='left',wraplength=TEXT_WIDTH,anchor='w')
        if not hasattr(self,'preview'):self.preview_frame=self.make_preview(frame)
        self.note=ctk.CTkLabel(frame,text=self.note_text,justify='left',wraplength=TEXT_WIDTH,anchor='w')
        if self.note_text:self.note.pack(fill='x',pady=(0,6))
        workspace=getattr(self.app,'design_workspace',None)
        if workspace is not None:
            workspace.colors.apply(force=True);workspace.typography.apply()

    def make_preview(self,frame):
        """Default: preview right under the settings. Returns the frame holding it."""
        ctk.CTkLabel(frame,text='Önizleme').pack(anchor='w',pady=(6,2))
        self.preview=BeforeAfter(frame,'Önizleme için bir görsel seçin.');self.preview.pack(fill='x',pady=(0,4))
        return None

    def show_preview(self,show):
        """Only for previews placed outside the settings frame."""

    def toggled(self):
        if self.active_choice():
            if self.settings is None:self.build_settings()
            before=getattr(self,'settings_before',None)
            self.settings.pack(fill='x',padx=8,pady=(0,6),**({'before':before} if before is not None else {}))
            self.show_preview(True);self.changed()
        elif self.settings is not None:
            self.settings.pack_forget();self.show_preview(self.active())
            if self.active():self.changed()
        from modern_repaint import schedule
        schedule(self.app)

    def active_choice(self):
        return bool(self.effect.get())

    def pixel_active(self):
        return self.settings is not None and self.active_choice()

    def active(self):
        """Whether the preview is in use (subclasses add other effects)."""
        return self.pixel_active()

    def extra_snapshot(self):
        """Options of a further effect drawn on top of the preview (none here)."""
        return None

    def post(self,image,extra,size):
        """Draw a further effect on the 'after' preview; returns (image, info)."""
        return image,None

    def block_moved(self,value):
        self.block_value.configure(text=RawText(f'{int(round(value))} / 10'));self.changed()

    def palette_changed(self):
        # A named palette decides its own colour count.
        self.colors.configure(state='normal' if self.palette_key()=='auto' else 'disabled');self.changed()

    def palette_key(self):
        label=self.palette.get()
        for key in self.palette_keys:
            if self.engine.PALETTE_LABELS[key]==label:return key
        return 'auto'

    def snapshot(self):
        """pixel_art options, or None when the effect is off."""
        if not self.pixel_active():return None
        return {'level':int(round(self.block.get())),'colors':int(self.colors.get()),
                'dither':bool(self.dither.get()),'palette':self.palette_key(),'native':bool(self.native.get())}

    def changed(self):
        if not self.active():return
        if self._pending is not None:
            try:self.after_cancel(self._pending)
            except Exception:pass
        self._pending=self.after(DEBOUNCE_MS,self.render)

    def render(self):
        self._pending=None
        if not self.active() or not self.winfo_exists():return
        source=self.source()
        if source is None:self.preview.set_text('Önizleme için bir görsel seçin.');return
        self._generation+=1;generation=self._generation;options=self.snapshot();extra=self.extra_snapshot()
        if self.preview.before is None:self.preview.set_text('Önizleme hazırlanıyor…')
        threading.Thread(target=self.work,args=(generation,source,options,extra),daemon=True).start()

    def load(self,source):
        """Oriented copy of the source, fitted versions cached per source."""
        import os
        from PIL import Image,ImageOps
        key=(source,os.path.getmtime(source)) if isinstance(source,str) else id(source)
        with self._lock:
            if self._cache_key==key:return self._cache
        if isinstance(source,str):
            with Image.open(source) as image:
                if getattr(image,'is_animated',False):image.seek(0)
                im=ImageOps.exif_transpose(image).copy()
        else:im=source
        box=tuple(round(v*self.preview.scale) for v in self.preview.box)
        tall=round(self.preview.tall*self.preview.scale)
        # Landscape fits the short box; portrait uses up to PREVIEW_TALL so it stays readable.
        fit=min(box[0]/im.width,(box[1] if im.width>=im.height else tall)/im.height)
        size=(max(1,round(im.width*fit)),max(1,round(im.height*fit)))
        before=im.convert('RGBA').resize(size,Image.Resampling.LANCZOS)
        with self._lock:self._cache_key,self._cache=key,(im,before)
        return im,before

    def work(self,generation,source,options,extra=None):
        try:
            from PIL import Image
            im,before=self.load(source)
            if options:
                # Native blocks scaled with NEAREST look exactly like the full output.
                small=self.engine.apply(im,**dict(options,native=True))
                after=small.convert('RGBA').resize(before.size,Image.Resampling.NEAREST)
            else:after=before.copy()
            checker=Image.new('RGBA',before.size,(128,128,128,255))
            before=Image.alpha_composite(checker,before);after=Image.alpha_composite(checker,after)
            after,info=self.post(after.convert('RGB'),extra,im.size)
            result=('image',(before.convert('RGB'),after.convert('RGB'),info))
        except Exception as exc:result=('error',str(exc))
        try:self.after(0,lambda:self.deliver(generation,result))
        except RuntimeError:pass

    def deliver(self,generation,result):
        if generation!=self._generation or not self.winfo_exists():return
        kind,value=result
        if kind=='error':self.preview.set_text(RawText(value));return
        before,after,info=value
        self.preview.set_images(before,after);self.post_delivered(info)

    def post_delivered(self,info):
        """Show what post() reported (nothing here)."""

    def show_jpeg_hint(self,show):
        if self.settings is None:return
        if show and not self.jpeg_hint.winfo_manager():self.jpeg_hint.pack(fill='x',pady=(0,4),after=self.native)
        elif not show and self.jpeg_hint.winfo_manager():self.jpeg_hint.pack_forget()


class ConvertPixelArt(PixelArtSection):
    """Effect section of 'Görsel Formatı Değiştir'."""

    def __init__(self,app):
        super().__init__(app.panel_convert,app,lambda:getattr(app,'secili_donusturulecek_dosya','') or None,'effect')
        self._last=None;self.puzzle_settings=None;self.seed=1
        # Puzzle output sits next to pixel art; pixel art settings open above it.
        self.puzzle_box=ctk.CTkCheckBox(self,text='Puzzle çıktısı',command=self.puzzle_toggled)
        self.puzzle_box.pack(anchor='w',padx=8,pady=(6,4));self.settings_before=self.puzzle_box
        self.after(400,self.tick)

    # ---- puzzle ------------------------------------------------------------
    def build_puzzle(self):
        import puzzle,puzzle_stl
        self.puzzle_engine,self.stl_engine=puzzle,puzzle_stl
        frame=self.puzzle_settings=ctk.CTkFrame(self,fg_color='transparent')
        ctk.CTkLabel(frame,text='Parça sayısı').pack(anchor='w')
        self.pieces=ctk.CTkOptionMenu(frame,values=[str(n) for n in puzzle.PIECE_CHOICES],command=lambda _v:self.changed())
        self.pieces.set('48');self.pieces.pack(fill='x',pady=(0,2))
        self.grid_label=ctk.CTkLabel(frame,text='',anchor='w');self.grid_label.pack(fill='x',pady=(0,4))
        ctk.CTkLabel(frame,text='Çizgi rengi').pack(anchor='w')
        self.style_keys=list(puzzle.STYLES)
        self.style=ctk.CTkOptionMenu(frame,values=[puzzle.STYLE_LABELS[k] for k in self.style_keys],command=lambda _v:self.changed())
        self.style.set(puzzle.STYLE_LABELS['relief']);self.style.pack(fill='x',pady=(0,4))
        ctk.CTkButton(frame,text='Şekli değiştir',command=self.new_shape).pack(anchor='w',pady=(2,4))
        ctk.CTkLabel(frame,text='Yazdırıp çizgilerden keserek kendi yapbozunuzu yapın.',justify='left',wraplength=TEXT_WIDTH,anchor='w').pack(fill='x',pady=(0,6))
        self.stl_box=ctk.CTkCheckBox(frame,text='3D yazıcı dosyası da kaydet (STL)',command=self.stl_toggled)
        self.stl_box.pack(anchor='w',pady=3)
        stl=self.stl_settings=ctk.CTkFrame(frame,fg_color='transparent')
        def menu(label,values,default):
            ctk.CTkLabel(stl,text=label).pack(anchor='w')
            shown=[RawText(f'{v:g} mm') for v in values]
            widget=ctk.CTkOptionMenu(stl,values=shown,command=lambda _v:self.stl_summary())
            widget.set(f'{default:g} mm');widget.pack(fill='x',pady=(0,4));widget._mm=values
            return widget
        self.stl_width=menu('Boyut (uzun kenar)',puzzle_stl.WIDTH_CHOICES,150)
        self.stl_thickness=menu('Kalınlık',puzzle_stl.THICKNESS_CHOICES,3)
        self.stl_clearance=menu('Parça boşluğu',puzzle_stl.CLEARANCE_CHOICES,0.25)
        self.stl_info=ctk.CTkLabel(stl,text='',anchor='w');self.stl_info.pack(fill='x')
        ctk.CTkLabel(stl,text='3D yazıcı fotoğrafı basmaz; fotoğrafı kâğıda basıp parçaların üstüne yapıştırabilirsiniz.',
                     justify='left',wraplength=TEXT_WIDTH,anchor='w').pack(fill='x',pady=(2,6))
        workspace=getattr(self.app,'design_workspace',None)
        if workspace is not None:
            workspace.colors.apply(force=True);workspace.typography.apply()

    def puzzle_active(self):
        return self.puzzle_settings is not None and bool(self.puzzle_box.get())

    def puzzle_toggled(self):
        if self.puzzle_box.get():
            if self.puzzle_settings is None:self.build_puzzle()
            if not hasattr(self,'preview'):self.preview_frame=self.make_preview(None)
            self.puzzle_settings.pack(fill='x',padx=8,pady=(0,6),after=self.puzzle_box)
            self.show_preview(True);self.changed()
        elif self.puzzle_settings is not None:
            self.puzzle_settings.pack_forget();self.show_preview(self.active())
            if self.active():self.changed()

    def stl_toggled(self):
        if self.stl_box.get():self.stl_settings.pack(fill='x',after=self.stl_box);self.stl_summary()
        else:self.stl_settings.pack_forget()

    def new_shape(self):
        self.seed+=1;self.changed()

    def style_key(self):
        label=self.style.get()
        return next((k for k in self.style_keys if self.puzzle_engine.STYLE_LABELS[k]==label),'relief')

    def puzzle_snapshot(self):
        """puzzle options for image_convert, or None."""
        if not self.puzzle_active():return None
        return {'pieces':int(self.pieces.get()),'style':self.style_key(),'seed':self.seed}

    def stl_snapshot(self):
        if not self.puzzle_active() or not self.stl_box.get():return None
        def mm(widget):return widget._mm[[f'{v:g} mm' for v in widget._mm].index(widget.get())]
        return {'width_mm':mm(self.stl_width),'thickness_mm':mm(self.stl_thickness),'clearance_mm':mm(self.stl_clearance)}

    def stl_summary(self):
        stl=self.stl_snapshot();size=getattr(self,'_source_size',None)
        if not stl or not size:self.stl_info.configure(text='');return
        long=stl['width_mm'];w,h=size
        mm=(long,round(long*h/w)) if w>=h else (round(long*w/h),long)
        self.stl_info.configure(text=Message('{0} × {1} mm · {2} mm kalınlık',mm[0],mm[1],RawText(f"{stl['thickness_mm']:g}")))

    def active(self):
        return self.pixel_active() or self.puzzle_active()

    def extra_snapshot(self):
        return self.puzzle_snapshot()

    def post(self,image,extra,size):
        if not extra:return image,None
        import math
        from PIL import Image
        cols,rows=self.puzzle_engine.grid(size[0],size[1],extra['pieces'])
        error=None
        if size[0]/cols<self.puzzle_engine.MIN_PIECE or size[1]/rows<self.puzzle_engine.MIN_PIECE:
            error=Message('Görsel puzzle için çok küçük; her parça en az {0} piksel olmalı.',self.puzzle_engine.MIN_PIECE)
        # The preview is small: draw on an enlarged copy so every piece has room,
        # then scale back. The pattern is in normalised coordinates, so it matches the output.
        need=max(1,math.ceil(self.puzzle_engine.MIN_PIECE*2*cols/image.width),math.ceil(self.puzzle_engine.MIN_PIECE*2*rows/image.height))
        big=image.resize((image.width*need,image.height*need),Image.Resampling.NEAREST) if need>1 else image
        drawn=self.puzzle_engine.apply(big,**extra)
        if need>1:drawn=drawn.resize(image.size,Image.Resampling.LANCZOS)
        return drawn,(cols,rows,error,size)

    def post_delivered(self,info):
        if self.puzzle_settings is None:return
        if not info:self.grid_label.configure(text='');return
        cols,rows,error,size=info;self._source_size=size
        self.grid_label.configure(text=error if error else Message('{0} × {1} = {2} parça',cols,rows,cols*rows))
        self.stl_summary()

    def make_preview(self,frame):
        # The left column under the source is empty: a larger preview lives there.
        # Child of the left column outside the scrolled page when it exists.
        holder=ctk.CTkFrame(getattr(self.app,'convert_left',None) or self.app.panel_convert,fg_color='transparent')
        # Same heading style as 'Kaynak' above it.
        ctk.CTkLabel(holder,text='Önizleme',anchor='w',font=ctk.CTkFont(size=18,weight='bold')).pack(fill='x',pady=(0,12))
        self.preview=BeforeAfter(holder,'Önizleme için bir görsel seçin.',box=(480,280),tall=360)
        self.preview.pack(anchor='w')
        return holder

    def show_preview(self,show):
        holder=getattr(self,'preview_frame',None)
        host=getattr(getattr(self.app,'design_workspace',None),'source',None)
        if holder is None:return
        if show and host is not None:
            # The workspace re-packs the source widgets on layout changes; stay below them.
            slaves=host.pack_slaves()
            if not holder.winfo_manager() or (slaves and slaves[-1] is not holder):
                holder.pack_forget();holder.pack(in_=host,fill='x',pady=(16,0));holder.lift()
        elif holder.winfo_manager():holder.pack_forget()

    def tick(self):
        if not self.winfo_exists():return
        self.refresh()
        self.after(400,self.tick)

    def refresh(self):
        """Its rows follow the category (also called at once when that changes)."""
        app=self.app;visible=app.combo_c_kategori.get()==IMAGE_CATEGORY
        if visible and not self.winfo_manager():
            anchor=getattr(app,'conversion_resize',None)
            # padx 16 + the children's 8 lines up with the image options above.
            if anchor is not None and anchor.winfo_manager():self.pack(before=anchor,fill='x',padx=16,pady=6)
            else:self.pack(before=app.native_size_summary,fill='x',padx=16,pady=6)
            # The workspace packs these into a later-created column: raise above it.
            self.lift()
        elif not visible and self.winfo_manager():self.pack_forget()
        self.show_preview(visible and self.active())
        if self.active():
            if self.pixel_active():self.show_jpeg_hint(app.combo_c_hedef_fmt.get()=='JPG / JPEG')
            path=self.source()
            if path!=self._last:self._last=path;self.changed()


class PhotoPixelArt(PixelArtSection):
    """'Sadece Fotoğraf' downloads: optional pixel art copy of each image."""

    def __init__(self,app):
        self._sample=None
        super().__init__(app.panel_indir,app,self.sample,'copy',SAMPLE_NOTE)

    def sample(self):
        if self._sample is None:self._sample=sample_image()
        return self._sample


def thumbnail_section(master,app,metadata):
    """Thumbnail (cover) copy in the URL download outputs."""
    def source():
        path=(metadata() or {}).get('_thumbnail')
        return path or None
    return PixelArtSection(master,app,source,'copy')


def install_stl(app):
    """After an image conversion with a puzzle, also write the 3D-printer STL next to it."""
    original=app.donustur_worker
    def work(*args,**kwargs):
        args=list(args)
        options=args[6] if len(args)>6 else kwargs.get('options')
        stl=None
        if isinstance(options,dict) and '_stl' in options:
            options=dict(options);stl=options.pop('_stl')
            if len(args)>6:args[6]=options
            else:kwargs['options']=options
        result=original(*args,**kwargs)
        if stl and isinstance(result,dict) and result.get('path') and options.get('puzzle'):
            try:
                from puzzle_stl import save_stl_copy
                made=save_stl_copy(result['path'],options['puzzle'],stl)
                path=str(made['path'] if isinstance(made,dict) else made)
                app.after(0,lambda:app.gecmise_ekle(baslik=os.path.basename(path),yol=path,eylem='Dönüştürüldü',
                                                     detaylar=f"STL | {made.get('pieces','?')} | {made.get('width_mm','?')}×{made.get('height_mm','?')} mm" if isinstance(made,dict) else 'STL'))
                result=dict(result,stl=path)
            except Exception as exc:
                from tkinter import messagebox
                text=str(exc)
                app.after(0,lambda:messagebox.showwarning('Puzzle çıktısı',text))
        return result
    app.donustur_worker=work


def install(app):
    app.conversion_pixel_art=ConvertPixelArt(app)
    install_stl(app)
    app.photo_pixel_art=PhotoPixelArt(app)
    area=getattr(app,'modern_working_area',None)
    if area is not None and app.combo_tur.get()==PHOTO_KIND:area.media(False,True)
