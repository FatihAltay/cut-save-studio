"""Explicit Download encoding; None leaves the original command untouched."""
import ui_theme as brand
import localized_widgets as ctk
from codec_options import CodecOptions,apply_codecs,verify_codecs

def download_command(command,selection):
    if selection is None:return command
    result=apply_codecs(command,selection)
    for option in ('-f','-movflags','-strict'):
        if option in result:
            i=result.index(option);del result[i:i+2]
    if '-y' in result:result[result.index('-y')]='-n'
    if selection['container'] in ('MP4','MOV'):result[-1:-1]=['-movflags','+faststart']
    result[-1:-1]=['-f',{'MP4':'mp4','MOV':'mov','MKV':'matroska','WebM':'webm'}[selection['container']]]
    return result

class DownloadCodecOptions(ctk.CTkFrame):
    def __init__(self,parent):
        super().__init__(parent,fg_color='transparent')
        self.mode=ctk.CTkOptionMenu(self,values=['Orijinali Koru','Özel codec ayarları'],height=28,width=190,command=lambda _:self.changed())
        self.mode.pack(anchor='w')
        self.details=ctk.CTkFrame(self,fg_color='transparent')
        self.container=ctk.CTkOptionMenu(self.details,values=['MP4','MKV','MOV','WebM'],height=28,width=120,command=lambda _:self.container_changed())
        self.container.pack(anchor='w',pady=(6,0))
        self.editor=CodecOptions(self.details);self.editor.enable_check.pack_forget();self.editor.pack(fill='x')
        self.editor.container='MP4'
        self.note=ctk.CTkLabel(self,text='Orijinali Koru: ek codec dönüşümü yapılmaz. Kesit ve ses işlemleri gerektiğinde kodlanır.',wraplength=400,justify='left',font=ctk.CTkFont(size=9),text_color=brand.TEXT_SECONDARY)
        self.note.pack(fill='x',pady=4)
        self.on_change=lambda:None
        self.pending=None
    def changed(self):
        enabled=self.mode.get()!='Orijinali Koru';self.editor.enabled.set(enabled)
        if enabled:self.details.pack(fill='x',after=self.mode);self.editor.toggle()
        else:self.details.pack_forget();self.editor.toggle()
        self.on_change()
    def container_changed(self):
        self.editor.container=self.container.get();self.editor.refresh()
    def snapshot(self):return self.editor.snapshot()

    def restore(self,selection):
        self.pending=dict(selection) if selection else None
        self.mode.set('Özel codec ayarları' if selection else 'Orijinali Koru')
        if selection:self.container.set(selection['container']);self.editor.container=selection['container']
        self.changed()
        if selection:self.after(80,self.restore_ready)

    def restore_ready(self):
        if not self.pending:return
        if self.editor.loading:self.after(80,self.restore_ready);return
        if not self.editor.available:return
        selection=self.pending;self.pending=None;self.editor.refresh()
        for key,menu in self.editor.menus.items():menu.set(selection[key])
        self.editor.video_bitrate.configure(state='normal');self.editor.video_bitrate.delete(0,'end')
        self.editor.video_bitrate.insert(0,selection.get('video_bitrate',''));self.editor.audio_changed()
