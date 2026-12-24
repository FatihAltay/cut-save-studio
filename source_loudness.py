from platform_compat import CREATE_NO_WINDOW
from process_guard import adopt
"""Read-only integrated source loudness with cancellable, latest-request delivery."""
import json,math,queue,subprocess,threading,time,uuid
from datetime import datetime
from pathlib import Path

class AnalysisCancelled(Exception):pass

def analyze_source(source, ffmpeg, log_dir, cancel=None, options=None):
    cancel=cancel or threading.Event()
    report={'source':str(source),'timestamp':datetime.now().astimezone().isoformat(),'status':'FAIL'}
    logs=Path(log_dir);logs.mkdir(parents=True,exist_ok=True)
    log=logs/(datetime.now().strftime('%Y%m%d-%H%M%S-')+uuid.uuid4().hex[:8]+'.json')
    start=time.monotonic();process=None
    try:
        if cancel.is_set():raise AnalysisCancelled()
        target=str(source);headers={}
        if target.startswith(('https://','http://')):
            opts=dict(options or {},quiet=True,no_warnings=True,socket_timeout=15,format='bestaudio/best',noplaylist=True)
            opts.pop('cookiesfrombrowser',None)
            import yt_dlp  # only for links, in the analysis thread
            with yt_dlp.YoutubeDL(opts) as ydl:info=ydl.extract_info(target,download=False)
            if info.get('entries'):raise ValueError('Select one source, not a playlist')
            target=info['url'];headers=info.get('http_headers') or {}
        if cancel.is_set():raise AnalysisCancelled()
        cmd=[ffmpeg,'-hide_banner','-nostdin']
        if target.startswith(('https://','http://')):
            cmd+=['-rw_timeout','15000000']
            if headers:cmd+=['-headers',''.join(f'{k}: {v}\r\n' for k,v in headers.items() if '\n' not in str(v) and '\r' not in str(v))]
        cmd+=['-i',target,'-map','0:a:0','-vn','-af','loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json','-f','null','-']
        report['command']=cmd
        process=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=CREATE_NO_WINDOW);adopt(process)
        while True:
            if cancel.is_set() and process.poll() is None:process.terminate()
            try:_,stderr=process.communicate(timeout=.2);break
            except subprocess.TimeoutExpired:continue
        text=stderr.decode('utf-8',errors='replace');report.update(exit=process.returncode,stderr=text)
        if cancel.is_set():raise AnalysisCancelled()
        if process.returncode:raise RuntimeError(f'FFmpeg {process.returncode}: {text[-900:]}')
        raw=json.loads(text[text.rfind('{'):text.rfind('}')+1])
        result={'integrated_lufs':float(raw['input_i']),'true_peak_dbtp':float(raw['input_tp']),
                'lra_lu':float(raw['input_lra']),'threshold_lufs':float(raw['input_thresh'])}
        if not all(math.isfinite(v) for v in result.values()):raise ValueError('Source has no finite loudness measurement')
        report.update(status='PASS',measurement=result)
        return result
    except AnalysisCancelled:
        report['status']='CANCELLED';raise
    except Exception as exc:
        report['error']=str(exc);raise
    finally:
        report['seconds']=time.monotonic()-start
        log.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')

class SourceAnalysis:
    """No Tk calls from worker threads. UI polls results on its own event loop."""
    def __init__(self,ffmpeg,log_dir,analyzer=analyze_source):
        self.ffmpeg=ffmpeg;self.log_dir=log_dir;self.analyzer=analyzer
        self.generation=0;self.cancel_event=threading.Event();self.results=queue.SimpleQueue();self.cache={}
    def cancel(self):
        self.generation+=1;self.cancel_event.set()
    def request(self,source,options=None):
        self.cancel();token=self.generation;self.cancel_event=threading.Event();event=self.cancel_event
        p=Path(source)
        key=(str(source),p.stat().st_mtime_ns,p.stat().st_size) if p.is_file() else (str(source),)
        self.key=key
        if key in self.cache:
            self.results.put((token,str(source),self.cache[key],None));return token
        def work():
            try:
                value=self.analyzer(str(source),self.ffmpeg,self.log_dir,event,options)
                self.results.put((token,str(source),value,None))
            except AnalysisCancelled:pass
            except Exception as exc:self.results.put((token,str(source),None,str(exc)))
        threading.Thread(target=work,daemon=True).start()
        self.key=key
        return token
    def poll(self):
        current=None
        while not self.results.empty():
            token,source,value,error=self.results.get()
            if token==self.generation:
                if value:
                    if len(self.cache)>=8:self.cache.pop(next(iter(self.cache)))
                    self.cache[getattr(self,'key',(source,))]=value
                current=(source,value,error)
        return current
