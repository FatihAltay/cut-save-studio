"""Native file drops on the existing Tk root; parsing never splits on spaces."""
import os
import tkinter as tk
from pathlib import Path
from urllib.parse import urlsplit, unquote
from localization import tr

VIDEO_EXTENSIONS={'.mp4','.mkv','.mov','.webm','.avi','.m4v','.mts','.m2ts','.mpg','.mpeg','.wmv','.flv','.ts','.mxf','.vob','.ogv','.3gp'}
PHOTO_EXTENSIONS={'.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff','.ico','.gif'}
AUDIO_EXTENSIONS={'.wav','.flac','.mp3','.m4a','.aac','.ogg','.opus','.aiff','.aif','.wma'}

def single_path(paths,extensions=None):
    """Shared picker/drop admission; byte probing remains in the media pipeline."""
    if len(paths)!=1:raise ValueError('Bu alana bir defada tek dosya ekleyin. / Add one file at a time.')
    path=Path(paths[0])
    if not path.is_file():raise ValueError('Klasör yerine mevcut bir dosya seçin. / Select an existing file, not a folder.')
    if extensions is not None and path.suffix.lower() not in extensions:
        raise ValueError('Bu alan için desteklenmeyen dosya türü. / Unsupported file type for this area.')
    with path.open('rb') as stream:
        if not stream.read(1):raise ValueError('Dosya boş. / The file is empty.')
    return str(path.resolve())

def conversion_extensions(category):
    if category.startswith('Video'):return VIDEO_EXTENSIONS
    if category.startswith('Ses'):return AUDIO_EXTENSIONS
    if category.startswith('Görsel') or category.startswith('Belge /'):return PHOTO_EXTENSIONS
    if category.startswith('Belge'):return {'.docx','.rtf','.odt'}
    return set()

def attach(target,callback,status):
    """Keep the picker usable if the optional native backend is unavailable."""
    try:return FileDrop(target,callback)
    except (ImportError,RuntimeError,tk.TclError):
        status.configure(text='Sürükle-bırak kullanılamıyor; dosya seçme düğmesini kullanın. / Use the file picker; drag and drop is unavailable.')
        return None
def drop_paths(tk,data):
    paths=[]
    for value in tk.splitlist(data):
        if value.startswith('file:'):
            uri=urlsplit(value)
            if uri.netloc not in ('','localhost'):value='//'+uri.netloc+unquote(uri.path)
            else:value=unquote(uri.path)
            if os.name=='nt' and len(value)>2 and value[0]=='/' and value[2]==':':value=value[1:]
        paths.append(value)
    return paths

def validated_videos(paths):
    valid=[];errors=[]
    for value in paths:
        path=Path(value)
        try:
            if not path.is_file() or path.suffix.lower() not in VIDEO_EXTENSIONS:raise ValueError(tr('Video dosyası değil'))
            with path.open('rb') as stream:stream.read(1)
            valid.append(str(path.resolve()))
        except (OSError,ValueError) as exc:errors.append(f'{path.name}: {exc}')
    return list(dict.fromkeys(valid)),errors

class FileDrop:
    def __init__(self,target,callback):
        from tkinterdnd2 import TkinterDnD
        self.target=target;self.callback=callback;self.registered=set()
        self.border=None
        try:self.border=(target.cget('border_width'),target.cget('border_color'))
        except (ValueError,tk.TclError):pass
        TkinterDnD.require(target.winfo_toplevel())
        self.register(target)
    def register(self,widget):
        # Registering makes Windows create the widget's window at once (~2 ms
        # each, also on closed pages); while the app starts that waits its turn.
        import startup_batch
        startup_batch.later(widget,lambda:self._register(widget))
    def _register(self,widget):
        from tkinterdnd2 import DND_FILES
        if str(widget) in self.registered:return
        self.registered.add(str(widget));widget.drop_target_register(DND_FILES)
        widget.dnd_bind('<<Drop>>',self.drop)
        widget.dnd_bind('<<DropEnter>>',lambda e:self.highlight(True))
        widget.dnd_bind('<<DropLeave>>',lambda e:self.highlight(False))
        for child in widget.winfo_children():self.register(child)
    def highlight(self,on):
        import ui_theme as brand
        if self.border:
            self.target.configure(border_width=max(2,self.border[0]) if on else self.border[0],border_color=brand.BRAND_BLUE if on else self.border[1])
        return 'copy'
    def drop(self,event):
        self.highlight(False);self.callback(drop_paths(self.target.tk,event.data));return 'copy'
