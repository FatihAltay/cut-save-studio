"""Latest-only local frame decoder. Reuses FrameSource, never accepts remote URLs."""
import threading,queue,time,bisect
from pathlib import Path
from frame_extract import FrameSource
from edit_engine import source_from_index
from runtime_paths import media_engine

class PreviewFrames:
    def __init__(self,path,logs):
        self.events=queue.Queue();self.condition=threading.Condition();self.pending=None;self.serial=0
        self.closed=False;self.source=None;self.model=None;self.done=threading.Event()
        self.thread=threading.Thread(target=self.work,args=(path,logs),daemon=True);self.thread.start()
    def work(self,path,logs):
        try:
            source=FrameSource(path,media_engine('ffmpeg'),media_engine('ffprobe'),logs,progressive=True)
            self.source=source
            while not source.index_done.wait(.03):
                if self.closed:source.cancel()
            if self.closed:return
            if source.index_error:raise source.index_error
            self.model=source_from_index(source,'url-preview');self.events.put(('ready',0,self.model))
            while not self.closed:
                with self.condition:
                    if self.pending is None:self.condition.wait(.2)
                    if self.closed:return
                    request=self.pending;self.pending=None
                if request is None:continue
                serial,frame,fast=request;started=time.monotonic()
                try:
                    im=source.fast_preview(source.timestamps[frame]) if fast else source.image(frame)
                    if serial==self.serial and not self.closed:self.events.put(('image',serial,(frame,im,not fast,time.monotonic()-started)))
                except Exception:
                    if serial==self.serial and not self.closed:self.events.put(('error',serial,None))
                finally:
                    # Bound only this preview's private diagnostics, never media.
                    files=sorted(Path(logs).glob('*.json'),key=lambda p:p.stat().st_mtime_ns)
                    for old in files[:-64]:
                        try:old.unlink()
                        except OSError:pass
        except Exception:
            if not self.closed:self.events.put(('error',0,None))
        finally:
            if self.source:
                self.source.cancel()
                from frame_extract import _sources
                if self.source in _sources:_sources.remove(self.source)
                self.source.preview_cache.clear()
            self.done.set()
    def request(self,frame,fast=False):
        with self.condition:
            self.serial+=1;self.pending=(self.serial,frame,fast)
            # Cancel only this indexed source's obsolete image decoding processes.
            if self.source and self.model:
                with self.source.lock:
                    for proc in list(self.source.processes):
                        if proc.poll() is None:
                            try:proc.terminate()
                            except OSError:pass
            self.condition.notify()
        return self.serial
    def close(self):
        self.closed=True
        if self.source:self.source.cancel()
        with self.condition:self.condition.notify()
    def discard(self):
        with self.condition:
            self.serial+=1;self.pending=None

class PositionHistory:
    def __init__(self):self.items=[]
    def save(self,frame):
        if not self.items or self.items[-1]!=frame:self.items.append(frame);self.items=self.items[-100:]
    def undo(self):return self.items.pop() if self.items else None
