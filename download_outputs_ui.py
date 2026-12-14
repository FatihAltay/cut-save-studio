"""Multiple format choices and source thumbnail, without media-type modes."""
from pathlib import Path
import tkinter as tk
import localized_widgets as ctk
from localization import RawText
from download_output_plan import AUDIO_CODECS

def auto_label():
    """The localised word for the internal 'Auto' choice ('Otomatik' in Turkish)."""
    from desktop_url_panel import text
    return str(text('auto'))

# Every word ever shown for 'Auto': after a language change a menu still
# holds the previous language's word until refresh() re-shows it.
AUTO_LABELS={'Auto'}

def shown(value):
    if value!='Auto':return value
    label=auto_label();AUTO_LABELS.add(label);return label

def raw(value):return 'Auto' if value in AUTO_LABELS or value==auto_label() else value

class Outputs:
    def __init__(self,panel):
        self.panel=panel;self.source=None;self.photo=None
        self.frame=ctk.CTkFrame(panel.body,fg_color='transparent')
        self.choices=ctk.CTkFrame(self.frame,fg_color='transparent');self.choices.pack(anchor='center',pady=(4,12))
        self.rows=ctk.CTkFrame(self.frame,fg_color='transparent');self.rows.pack(fill='x')
        self.selected={};self.settings={};self.boxes={};self.controls={}
        from edit_engine import capabilities
        caps=capabilities()
        for index,fmt in enumerate(('MP4','MOV','MKV','WebM','MP3','WAV','FLAC','AAC','GIF','WEBP')):
            var=tk.BooleanVar(value=fmt=='MP4');self.selected[fmt]=var
            box=ctk.CTkCheckBox(self.choices,text=RawText(fmt),variable=var,width=125,height=36,command=self.layout)
            box.grid(row=index//4,column=index%4,padx=5,pady=4);self.boxes[fmt]=box
            row=ctk.CTkFrame(self.rows);self.settings[fmt]=row
            ctk.CTkLabel(row,text=RawText(fmt),width=64,anchor='w').grid(row=1,column=0,padx=10,pady=8)
            if fmt in ('GIF','WEBP'):
                # Animated output from the cut: 480 px wide, 15 fps, at most 60 s.
                ctk.CTkLabel(row,text=RawText('480 px · 15 fps · ≤ 60 s'),anchor='w').grid(row=1,column=1,sticky='w',padx=6,pady=8)
                self.controls[fmt]=[];continue
            if fmt in AUDIO_CODECS:
                choices=[list(AUDIO_CODECS[fmt]),['128k','192k','256k','320k'] if fmt in ('MP3','AAC') else ['Auto','44100 Hz','48000 Hz','96000 Hz']]
            else:choices=[['Auto',*caps[fmt]['video']],['Auto',*caps[fmt]['audio']]]
            menus=[]
            for col,values in enumerate(choices,1):
                if fmt in AUDIO_CODECS and col==2:
                    ctk.CTkLabel(row,text=RawText('kb/s' if fmt in ('MP3','AAC') else 'Hz'),anchor='w',height=20).grid(row=0,column=col,sticky='w',padx=6,pady=(6,0))
                else:panel.label(row,'audio' if fmt in AUDIO_CODECS or col==2 else 'video',anchor='w',height=20).grid(row=0,column=col,sticky='w',padx=6,pady=(6,0))
                menu=ctk.CTkOptionMenu(row,values=[shown(v) for v in values],width=170);menu._raw_values=list(values);menu.grid(row=1,column=col,sticky='ew',padx=6,pady=(0,8));row.grid_columnconfigure(col,weight=1)
                menu.set('192k' if '192k' in values else shown(values[0]));menus.append(menu)
            self.controls[fmt]=menus
        self.vertical=tk.BooleanVar(value=False)
        self.vertical_box=ctk.CTkCheckBox(self.frame,text='Dikey 9:16 (Shorts / Reels / TikTok — ortadan kırp)',variable=self.vertical)
        self.vertical_box.pack(anchor='w',padx=6,pady=(8,0))
        self.thumbnail=ctk.CTkFrame(self.frame);self.thumbnail.pack(fill='x',pady=(16,0))
        self.cover_selected=tk.BooleanVar(value=False)
        self.cover_box=ctk.CTkCheckBox(self.thumbnail,text=RawText('PNG'),variable=self.cover_selected,state='disabled')
        self.cover_box.pack(anchor='w',padx=12,pady=8)
        self.cover_preview=ctk.CTkLabel(self.thumbnail,text='—',height=100);self.cover_preview.pack(padx=12,pady=6)
        self.cover_hint=ctk.CTkLabel(self.thumbnail,text='',wraplength=580);self.cover_hint.pack(fill='x',padx=12,pady=(0,10))
        # Optional pixel art copy of the thumbnail, previewed before download.
        from modern_pixel_art import thumbnail_section
        self.cover_pixel=thumbnail_section(self.thumbnail,panel.winfo_toplevel(),lambda:self.panel.metadata)
        self.cover_pixel.effect.configure(state='disabled');self.cover_pixel.pack(fill='x',padx=4,pady=(0,8))
        self.layout()

    def layout(self):
        chosen=tuple(fmt for fmt,var in self.selected.items() if var.get())
        if getattr(self,'_chosen',None)!=chosen:
            self._chosen=chosen
            for fmt,row in self.settings.items():
                row.pack_forget()
                if fmt in chosen:row.pack(fill='x',pady=4)
        width=max(100,self.panel.body.winfo_width()/self.panel._get_widget_scaling()-24)
        columns=4 if width>=560 else 2
        if getattr(self,'_columns',None)!=columns:
            self._columns=columns
            for index,box in enumerate(self.boxes.values()):box.grid(row=index//columns,column=index%columns,padx=5,pady=4)
        for row in self.settings.values():
            for child in row.winfo_children():
                if isinstance(child,ctk.CTkOptionMenu):
                    desired=max(85,min(170,(width-100)/2))
                    if child.cget('width')!=desired:child.configure(width=desired)
        self.cover_hint.configure(wraplength=max(120,width-24))

    def refresh(self):
        from download_thumbnail_copy import hint,label
        import localization
        self.cover_hint.configure(text=RawText(hint(localization.language)))
        self.cover_box.configure(text=RawText(label(localization.language)))
        # Re-show the internal 'Auto' choice in the current interface language.
        for menus in self.controls.values():
            for menu in menus:
                values=getattr(menu,'_raw_values',None)
                if not values:continue
                current=raw(menu.get());labels=[shown(v) for v in values]
                if list(menu.cget('values'))!=labels:menu.configure(values=labels)
                if menu.get()!=shown(current):menu.set(shown(current))
        metadata=self.panel.metadata or {};source=metadata.get('_thumbnail')
        if source!=self.source:
            self.source=source;self.cover_selected.set(False)
            self.cover_box.configure(state='normal' if source else 'disabled')
            self.cover_pixel.effect.deselect();self.cover_pixel.toggled()
            self.cover_pixel.effect.configure(state='normal' if source else 'disabled')
            if source:
                from PIL import Image,ImageOps
                with Image.open(source) as original:im=ImageOps.exif_transpose(original).convert('RGB');im.thumbnail((200,112))
                self.photo=ctk.CTkImage(light_image=im,dark_image=im,size=im.size)
                self.cover_preview.configure(image=self.photo,text='')
            else:
                # CTkLabel keeps the old Tk image on image=None; clear the inner label too.
                self.cover_preview.configure(image=None,text='—');self.photo=None
                inner=getattr(self.cover_preview,'_label',None)
                if inner is not None:inner.configure(image='')
        for fmt in AUDIO_CODECS:
            disabled=metadata.get('has_audio') is False
            self.boxes[fmt].configure(state='disabled' if disabled else 'normal')
            if disabled:self.selected[fmt].set(False)
        self.layout()

    def snapshot(self):
        result=[]
        for fmt,var in self.selected.items():
            if not var.get():continue
            if fmt in ('GIF','WEBP'):
                result.append({'format':fmt,'vertical':bool(self.vertical.get())});continue
            a,b=(raw(m.get()) for m in self.controls[fmt])
            if fmt in AUDIO_CODECS:
                options={'codec':a}
                if fmt in ('MP3','AAC'):options['bitrate']=b
                elif b!='Auto':options['sample_rate']=int(b.split()[0])
                result.append({'format':fmt,'options':options})
            else:result.append({'format':fmt,'video_codec':a,'audio_codec':b,'vertical':bool(self.vertical.get())})
        pixel=self.cover_pixel.snapshot()
        if self.cover_selected.get() or pixel:
            cover={'format':'PNG'}
            if pixel:cover.update(plain=bool(self.cover_selected.get()),pixel_art=pixel)
            result.append(cover)
        return result
