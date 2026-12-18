from platform_compat import CREATE_NO_WINDOW
from process_guard import adopt
import ui_theme as brand
from localization import Message, tr
from timeline import CinematicSaberTimeline
"""Local-only frame indexing and extraction for Convert. No downloader dependency."""
from pathlib import Path
import bisect,io,json,math,queue,re,subprocess,threading,traceback,uuid
from collections import OrderedDict
import localized_widgets as ctk
from localized_dialogs import messagebox
from PIL import Image

_prepared={}
_sources=[]
_preparation_lock=threading.Lock()

def prepare_source(path,ffmpeg,ffprobe,logs):
    p=Path(path);stat=p.stat();key=(str(p.resolve()),stat.st_size,stat.st_mtime_ns,ffmpeg,ffprobe)
    with _preparation_lock:
        if key in _prepared:return _prepared[key]
        item={'ready':threading.Event(),'cancel':threading.Event(),'source':None,'error':None};_prepared[key]=item
    def work():
        try:item['source']=FrameSource(path,ffmpeg,ffprobe,logs,progressive=True,cancel_event=item['cancel'])
        except Exception as exc:item['error']=exc
        finally:item['ready'].set()
    threading.Thread(target=work,daemon=True).start()
    return item

def shutdown_sources():
    for item in list(_prepared.values()):item['cancel'].set()
    for source in list(_sources):source.cancel()
    _prepared.clear()

def run(command,logs,owner=None):
    p=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=CREATE_NO_WINDOW);adopt(p)
    if owner is not None:owner.register(p)
    stdout,stderr=p.communicate()
    if owner is not None:owner.unregister(p)
    logs=Path(logs);logs.mkdir(parents=True,exist_ok=True)
    (logs/(uuid.uuid4().hex+'.json')).write_text(json.dumps({'command':command,'exit':p.returncode,'stdout_bytes':len(stdout),'stderr':stderr.decode('utf-8',errors='replace')},ensure_ascii=False,indent=2),encoding='utf-8')
    if p.returncode:raise RuntimeError(tr(Message('FFmpeg/FFprobe kod {0}: {1}', p.returncode, stderr.decode('utf-8',errors='replace')[-1200:])))
    return stdout

def decode_preview(raw):
    if not raw:
        raise ValueError('Bu konumda görüntü çözülemedi. Video sonunu veya kare numarasını kontrol edin.')
    try:
        with Image.open(io.BytesIO(raw)) as im:
            im.load();return im.copy()
    except (OSError,ValueError) as exc:
        raise ValueError('Önizleme verisi geçerli bir görüntü değil. FFmpeg günlüğünü kontrol edin.') from exc

class FrameSource:
    def __init__(self,path,ffmpeg,ffprobe,logs,progressive=False,cancel_event=None):
        self.path=Path(path);self.ffmpeg=ffmpeg;self.logs=Path(logs)
        self.preview_cache=OrderedDict();self.processes=set();self.lock=threading.Lock();self.cancelled=False
        self.cancel_event=cancel_event or threading.Event()
        _sources.append(self)
        self.index_done=threading.Event();self.index_error=None;self.timestamps=[]
        data=json.loads(run([ffprobe,'-v','error','-select_streams','v:0','-show_streams','-show_format','-of','json',str(self.path)],logs,self))
        if not data.get('streams'):raise ValueError('Seçilen yerel dosyada video akışı yok.')
        self.stream=data['streams'][0]
        self.duration=float(self.stream.get('duration') or data.get('format',{}).get('duration') or 1)
        if self.stream.get('color_transfer') in ('smpte2084','arib-std-b67') or re.search(r'(10|12|16)(le|be)$',self.stream.get('pix_fmt','')):
            raise ValueError('Bu sürüm HDR/yüksek bit derinliğini fotoğrafa koruyarak aktaramıyor; sessiz 8-bit dönüşüm yapılmadı.')
        def index():
            # ffprobe decodes on one thread unless told otherwise; the timestamps are
            # identical with more (63 s of 1080p60: 6.6 s -> 1.6 s with 8 threads).
            import os
            command=[ffprobe,'-v','error','-threads',str(max(2,min(8,os.cpu_count() or 2))),'-select_streams','v:0','-show_frames','-show_entries','frame=best_effort_timestamp_time','-of','csv=p=0',str(self.path)]
            self.logs.mkdir(parents=True,exist_ok=True)
            with (self.logs/(uuid.uuid4().hex+'-index.stderr.log')).open('wb') as err:
                proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=err,creationflags=CREATE_NO_WINDOW);adopt(proc)
                self.register(proc)
                try:
                    for line in proc.stdout:
                        token=line.decode('utf-8',errors='replace').split(',')[0].strip()
                        if not token:continue
                        try:value=float(token)
                        except ValueError:continue
                        if not math.isfinite(value) or (self.timestamps and value<=self.timestamps[-1]):raise ValueError('Güvenilir kare zaman damgaları okunamadı.')
                        self.timestamps.append(value)
                    code=proc.wait()
                    if code or not self.timestamps:raise RuntimeError('Güvenilir kare zaman damgaları okunamadı.')
                except Exception as exc:self.index_error=exc
                finally:
                    if proc.poll() is None:proc.kill();proc.wait()
                    proc.stdout.close();self.unregister(proc);self.index_done.set()
                    (self.logs/(uuid.uuid4().hex+'-index.json')).write_text(json.dumps({'command':command,'exit':proc.returncode,'frames':len(self.timestamps),'error':str(self.index_error) if self.index_error else None}),encoding='utf-8')
        if progressive:threading.Thread(target=index,daemon=True).start()
        else:
            index()
            if self.index_error:raise self.index_error
    def register(self,process):
        with self.lock:
            self.processes.add(process)
            if (self.cancelled or self.cancel_event.is_set()) and process.poll() is None:process.kill()
    def unregister(self,process):
        with self.lock:self.processes.discard(process)
    def cancel(self):
        with self.lock:
            self.cancelled=True
            self.cancel_event.set()
            for process in self.processes:
                if process.poll() is None:
                    try:process.kill()
                    except OSError:pass
    def fast_preview(self,seconds):
        if not math.isfinite(seconds) or seconds<0:raise ValueError('Zaman video sınırları dışında.')
        if self.index_done.is_set() and not self.index_error:
            seconds=min(seconds,self.timestamps[-1])
        key=('time',round(seconds,4))
        if key in self.preview_cache:
            self.preview_cache.move_to_end(key);return self.preview_cache[key].copy()
        raw=run([self.ffmpeg,'-v','error','-threads','2','-filter_threads','1','-ss',str(max(0,seconds)),'-noautorotate','-i',str(self.path),'-map','0:v:0','-vf',"scale=w='min(640,iw)':h=-1",'-frames:v','1','-c:v','png','-threads','1','-f','image2pipe','-'],self.logs,self)
        if not raw and self.index_done.is_set() and not self.index_error:
            return self.image(self.at_time(seconds),preview=True)
        result=decode_preview(raw)
        self.preview_cache[key]=result.copy()
        while len(self.preview_cache)>24:self.preview_cache.popitem(last=False)
        return result
    def at_time(self,seconds):
        if not self.timestamps[0]<=seconds<=self.timestamps[-1]:raise ValueError('Zaman video sınırları dışında.')
        return max(0,bisect.bisect_right(self.timestamps,seconds)-1)
    def image(self,index,preview=False):
        if not 0<=index<len(self.timestamps):raise ValueError('Kare numarası sınır dışında.')
        if preview and index in self.preview_cache:
            self.preview_cache.move_to_end(index)
            return self.preview_cache[index].copy()
        # Decode from the start: n is the actual decoded frame index, including VFR.
        filters=f'select=eq(n\\,{index})'
        if preview:filters+=",scale=w='min(640,iw)':h=-1"
        raw=run([self.ffmpeg,'-v','error','-threads','2','-filter_threads','1','-noautorotate','-i',str(self.path),'-map','0:v:0','-vf',filters,'-frames:v','1','-fps_mode','passthrough','-c:v','png','-threads','1','-f','image2pipe','-'],self.logs,self)
        result=decode_preview(raw)
        if preview:
            self.preview_cache[index]=result.copy()
            while len(self.preview_cache)>24:self.preview_cache.popitem(last=False)
        return result
    def export(self,index,folder,fmt='PNG',quality=95,size=None):
        if fmt not in ('PNG','JPEG','WEBP','TIFF'):raise ValueError('Desteklenmeyen fotoğraf formatı.')
        if not 1<=int(quality)<=100:raise ValueError('Kalite 1–100 olmalı.')
        im=self.image(index)
        if size:
            if len(size)!=2 or min(size)<1:raise ValueError('Çözünürlük pozitif genişlik × yükseklik olmalı.')
            im=im.resize(size,Image.Resampling.LANCZOS)
        opts={'quality':int(quality)} if fmt=='JPEG' else {'lossless':True} if fmt=='WEBP' else {'compression':'tiff_deflate'} if fmt=='TIFF' else {}
        stem=re.sub(r'[\\/*?:"<>|,]','',self.path.stem).strip().rstrip('.')[:100] or 'video'
        timestamp=f'{self.timestamps[index]:012.6f}'.replace('.','_')
        ext={'JPEG':'jpg','PNG':'png','WEBP':'webp','TIFF':'tiff'}[fmt]
        folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
        name=f'{stem}_t{timestamp}_f{index:08d}';counter=0
        while True:
            out=folder/(name+(f'_{counter}' if counter else '')+'.'+ext)
            try:
                with out.open('xb') as f:im.save(f,format=fmt,**opts)
                break
            except FileExistsError:counter+=1
        with Image.open(out) as check:
            check.load()
            if check.size!=im.size:raise RuntimeError('Dışa aktarılan çözünürlük uyuşmuyor.')
        return {'path':str(out),'frame':index,'timestamp':self.timestamps[index],'size':im.size,'format':fmt,'bytes':out.stat().st_size}

def timecode(seconds):
    milliseconds = round(seconds * 1000)
    hours, rest = divmod(milliseconds, 3600000)
    minutes, rest = divmod(rest, 60000)
    seconds, ms = divmod(rest, 1000)
    return f'{hours:02}:{minutes:02}:{seconds:02}.{ms:03}'

def compact_timecode(seconds):
    text=timecode(seconds)
    return text[3:] if text.startswith('00:') else text


class FrameWindow(ctk.CTkToplevel):
    def __init__(self,parent,path,folder,ffmpeg,ffprobe):
        super().__init__(parent)
        self.protocol('WM_DELETE_WINDOW', self.destroy)
        self.transient(parent)
        self._background_helper=True
        self.title('Convert — Video → Fotoğraf');self.geometry('960x850')
        self.configure(fg_color=brand.BACKGROUND)
        self.minsize(960, 720)
        icon = Path(__file__).parent / 'app_icon.ico'
        self._icon_after = self.after(200, lambda: self.iconbitmap(str(icon))) if icon.exists() else None
        self._focus_after=self.after(80,lambda:(self.lift(),self.focus_set()))
        self.folder=Path(folder);self.logs=self.folder/'frame-logs';self.source=None;self.rows=[];self.jobs=queue.Queue();self.busy=False
        ctk.CTkLabel(self,text=Path(path).name,font=ctk.CTkFont(size=17,weight='bold')).pack(pady=8)
        self.preview=ctk.CTkLabel(self,text='Analiz ediliyor…',height=210);self.preview.pack()
        self.position=ctk.CTkLabel(self,text='');self.position.pack()
        self.slider=CinematicSaberTimeline(self,total_duration=1,on_change=self.slide,single=True);self.slider.pack(fill='x',padx=24)
        controls=ctk.CTkFrame(self,fg_color=brand.SURFACE,corner_radius=6);controls.pack(fill='x',padx=16,pady=5)
        self.seek_mode=ctk.CTkOptionMenu(controls,values=['Kare','Zaman'],width=100,height=28,fg_color=brand.SEPARATION,button_color=brand.SEPARATION,button_hover_color=brand.SEPARATION,command=self.mode_changed)
        self.seek_mode.pack(side='left',padx=8)
        self.seek=ctk.CTkEntry(controls,width=140,border_width=1,border_color=brand.SEPARATION,fg_color=brand.SURFACE);self.seek.insert(0,'0');self.seek.pack(side='left',padx=5)
        self.seek.bind('<Return>',lambda e:self.go())
        self.button(controls,text='‹',width=28,command=lambda:self.step(-1)).pack(side='left',padx=2)
        self.button(controls,text='›',width=28,command=lambda:self.step(1)).pack(side='left',padx=2)
        self.button(controls,text='Git',width=55,command=self.go).pack(side='left',padx=3)
        self.button(controls,text='Listeye Ekle',width=100,command=self.add).pack(side='left',padx=3)
        self.frame_count=ctk.CTkLabel(self,text='Kare indeksi hazırlanıyor…',text_color=brand.TEXT_SECONDARY,font=ctk.CTkFont(size=11));self.frame_count.pack()
        self.list=ctk.CTkScrollableFrame(self,height=190,fg_color=brand.SURFACE);self.list.pack(fill='both',expand=True,padx=16,pady=5)
        opts=ctk.CTkFrame(self,fg_color=brand.SURFACE,corner_radius=6);opts.pack(fill='x',padx=16,pady=5)
        self.format=ctk.CTkOptionMenu(opts,values=['PNG','JPEG','WEBP','TIFF'],width=95);self.format.pack(side='left',padx=5)
        ctk.CTkLabel(opts,text='JPEG kalite').pack(side='left');self.quality=ctk.CTkEntry(opts,width=48);self.quality.insert(0,'95');self.quality.pack(side='left',padx=5)
        ctk.CTkLabel(opts,text='Boyut (boş = doğal)').pack(side='left');self.size=ctk.CTkEntry(opts,width=110,placeholder_text='1920x1080');self.size.pack(side='left',padx=5)
        self.button(opts,text='Anlık Kareyi Kaydet',width=135,command=lambda:self.export(False)).pack(side='left',padx=4)
        self.button(opts,text='Listeyi Kaydet',width=115,command=lambda:self.export(True)).pack(side='left',padx=4)
        ctk.CTkLabel(self,text='PNG/WebP/TIFF kayıpsız RGB • Video YUV ise fotoğraf için RGB dönüşümü gerekir. Crop yok.\nVFR: zaman, o anda gösterilen gerçek kareye eşlenir. Kare numaraları 0’dan başlar.',wraplength=900).pack(pady=3)
        self.status=ctk.CTkLabel(self,text=str(self.folder),wraplength=900);self.status.pack(pady=6)
        self.current=0;self._poll_after=self.after(100,self.poll)
        self.preparation=prepare_source(path,ffmpeg,ffprobe,self.logs)
        self._preparation_loaded=False
        self._fast_time=None
        self._index_loaded=False
    def destroy(self):
        for name in ('_poll_after', '_icon_after', '_focus_after', 'pending'):
            callback = getattr(self, name, None)
            if callback is not None:
                self.after_cancel(callback)
                setattr(self, name, None)
        super().destroy()
    def button(self,parent,**kwargs):
        return ctk.CTkButton(parent,height=26,corner_radius=4,fg_color=brand.SURFACE,hover_color=brand.SEPARATION,font=ctk.CTkFont(size=11),**kwargs)
    def submit(self,work,done):
        if self.busy:return
        self.busy=True;self.status.configure(text='İşleniyor…')
        def worker():
            try:self.jobs.put((done,work(),None))
            except Exception as exc:
                try:
                    self.logs.mkdir(parents=True,exist_ok=True)
                    (self.logs/(uuid.uuid4().hex+'-error.log')).write_text(traceback.format_exc(),encoding='utf-8')
                except OSError:pass
                self.jobs.put((done,None,str(exc)))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        if not self._preparation_loaded and self.preparation['ready'].is_set():
            self._preparation_loaded=True
            if self.preparation['error']:self.status.configure(text=Message('Hata: {0}',str(self.preparation['error'])))
            else:self.loaded(self.preparation['source'])
        try:
            done,result,error=self.jobs.get_nowait();self.busy=False
            if error:self.status.configure(text=Message('Hata: {0}', error))
            else:done(result)
        except queue.Empty:pass
        if self.source and self.source.index_done.is_set() and not self._index_loaded and not self.busy:
            self._index_loaded=True
            if self.source.index_error:self.status.configure(text=str(self.source.index_error))
            else:
                count=len(self.source.timestamps);self.slider.set_duration(count-1)
                self.frame_count.configure(text=Message('{0} kare · 0–{1}',count,count-1))
                self.show(self.current)
        self._poll_after=self.after(33,self.poll)
    def loaded(self,source):
        self.source=source;self.show_time(0)
    def show_time(self,seconds):
        if self.busy:
            self._next_time=seconds
            return
        self._fast_time=seconds
        def done(im):
            if hasattr(self,'_next_time'):
                value=self._next_time;del self._next_time;self.show_time(value);return
            self.current_image=im
            ratio=min(640/im.width,245/im.height)
            self.preview_image=ctk.CTkImage(im,size=(round(im.width*ratio),round(im.height*ratio)))
            self.preview.configure(image=self.preview_image,text='')
            self.position.configure(text=timecode(seconds))
            self.status.configure(text='Yaklaşık önizleme · kare indeksi hazırlanıyor…')
        self.submit(lambda:self.source.fast_preview(seconds),done)
    def parse(self,value,mode=None):
        value=value.strip()
        if value.startswith('#') or (mode or self.seek_mode.get())=='Kare':
            n=int(value.lstrip('#'))
            if not 0<=n<len(self.source.timestamps):raise ValueError('Kare sınır dışında.')
            return n
        parts=value.replace(',','.').split(':');seconds=0.0
        for p in parts:seconds=seconds*60+float(p)
        if not math.isfinite(seconds):raise ValueError('Geçerli bir zaman girin.')
        return self.source.at_time(seconds)
    def mode_changed(self,value):
        self.seek.delete(0,'end')
        self.seek.insert(0,str(self.current) if value=='Kare' or not self.source or not self.source.timestamps else timecode(self.source.timestamps[self.current]))
    def step(self,delta):
        if not self.source or not self._index_loaded or self.source.index_error:return
        target=getattr(self,'_wanted_frame',self.current)
        self.show(max(0,min(len(self.source.timestamps)-1,target+delta)))
    def slide(self,value):
        if not self._index_loaded or self.source.index_error:return
        self._scrub_frame=max(0,min(len(self.source.timestamps)-1,round(value)))
        # Throttle rather than waiting for dragging to stop; retain the latest request.
        if getattr(self,'pending',None) is None:
            self.pending=self.after(40,self._scrub_request)
    def _scrub_request(self):
        self.pending=None
        if self.source:self.show(self._scrub_frame)
    def go(self,on_ready=None):
        if not self.source:return
        if self.source.index_error:self.status.configure(text=str(self.source.index_error));return
        if self.busy:return
        value=self.seek.get();mode=self.seek_mode.get()
        def resolve():
            while not self.source.index_done.wait(.05):
                if self.source.cancelled:raise RuntimeError(tr('İşlem iptal edildi'))
            if self.source.index_error:raise self.source.index_error
            return self.parse(value,mode)
        def resolved(index):
            self._after_exact=on_ready
            self.show(index)
        try:self.submit(resolve,resolved)
        except ValueError as e:self.status.configure(text=str(e))
    def show(self,index):
        if self.busy:
            if getattr(self,'_preview_active',False):self._wanted_frame=index
            return
        self._wanted_frame=index
        self._preview_active=True
        self.submit(lambda:(index,self.source.image(index,True)),self.shown)
    def shown(self,result):
        if hasattr(self,'_next_time'):
            value=self._next_time;del self._next_time;self._after_exact=None;self.show_time(value);return
        self._fast_time=None
        self._preview_active=False
        if self._wanted_frame!=result[0]:
            self.show(self._wanted_frame)
            return  # A stale decode must not overwrite the user's new position.
        self.current,im=result;self.current_image=im
        ratio=min(640/im.width,245/im.height);size=(round(im.width*ratio),round(im.height*ratio))
        self.preview_image=ctk.CTkImage(im,size=size);self.preview.configure(image=self.preview_image,text='')
        self.slider.set(self.current);self.mode_changed(self.seek_mode.get())
        from frame_presentation import frame_label
        self.position.configure(text=frame_label(self.source.timestamps,self.current))
        self.status.configure(text=Message('Hazır — {0}', str(self.folder)))
        callback=getattr(self,'_after_exact',None);self._after_exact=None
        if callback:callback()
    def add(self):
        if not self.source or self.busy or not hasattr(self,'current_image'):return
        if self._fast_time is not None or not self.input_matches_current():
            self.go(self.add);return
        self.add_row(self.current,self.current_image)
    def input_matches_current(self):
        try:return self.parse(self.seek.get())==self.current
        except ValueError:return False
    def add_row(self,index,im):
        row=ctk.CTkFrame(self.list,fg_color=brand.SURFACE,corner_radius=4);row.pack(fill='x',pady=3)
        thumb=ctk.CTkImage(im,size=(72,max(1,round(im.height*72/im.width))))
        label=ctk.CTkLabel(row,text='',image=thumb);label.pack(side='left',padx=4)
        entry=ctk.CTkEntry(row,width=145);entry.insert(0,f'#{index}');entry.pack(side='left',padx=5)
        time=ctk.CTkLabel(row,text=timecode(self.source.timestamps[index]));time.pack(side='left',padx=4)
        data={'frame':row,'index':index,'entry':entry,'label':label,'thumb':thumb,'time':time};self.rows.append(data)
        self.button(row,text='Güncelle',width=75,command=lambda:self.update_row(data)).pack(side='left',padx=4)
        self.button(row,text='Kaldır',width=65,command=lambda:self.remove(data)).pack(side='left',padx=4)
    def remove(self,row):
        if self.busy:return
        self.rows.remove(row);row['frame'].destroy()
    def update_row(self,row):
        if self.busy:return
        try:index=self.parse(row['entry'].get(),mode='Kare')
        except ValueError as e:self.status.configure(text=str(e));return
        def done(im):
            row['index']=index;row['thumb']=ctk.CTkImage(im,size=(72,max(1,round(im.height*72/im.width))))
            row['label'].configure(image=row['thumb']);row['time'].configure(text=timecode(self.source.timestamps[index]));self.status.configure(text='Kare güncellendi.')
        self.submit(lambda:self.source.image(index,True),done)
    def export(self,batch):
        if not self.source or self.busy:return
        if not batch and (self._fast_time is not None or not self.input_matches_current()):
            self.go(lambda:self.export(batch));return
        try:
            indices=[r['index'] for r in self.rows] if batch else [self.current]
            if not indices:raise ValueError('Kare listesi boş.')
            quality=int(self.quality.get());size=tuple(map(int,self.size.get().lower().split('x'))) if self.size.get().strip() else None
            if size and (len(size)!=2 or min(size)<1):raise ValueError('Boyut örneği: 1920x1080')
            if not 1<=quality<=100:raise ValueError('JPEG kalite 1–100 olmalı.')
        except ValueError as e:self.status.configure(text=str(e));return
        fmt=self.format.get()
        def work():
            from desktop_quota import accept_source
            accept_source(self.source.path)
            outputs=[self.source.export(n,self.folder,fmt,quality,size) for n in indices]
            # A shared prepared source can use another window's index-log directory.
            self.logs.mkdir(parents=True,exist_ok=True)
            (self.logs/(uuid.uuid4().hex+'-exports.json')).write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8');return outputs
        self.submit(work,lambda outputs:self.status.configure(text=Message('{0} kare kaydedildi — {1}', len(outputs), self.folder)))
