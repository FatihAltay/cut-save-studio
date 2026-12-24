"""Independent desktop jobs, using the same guarded URL and exact edit pipeline."""
import threading, uuid, re,time
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from web.download_lazy import action, selection
from web.download_quality import catalog
from edit_engine import EditRenderer, RenderCancelled

def desktop_premium():
    from desktop_quota import has_desktop_pro
    return has_desktop_pro()

class DesktopRenderer(EditRenderer):
    # Stream-copied downloads are checked with a container probe, not a full
    # decode: the full pass took ~6 of 7.5 minutes for a 10-minute 1080p video.
    # Re-encoded outputs are still decoded by the renderer itself.
    quick_verify=True
    @property
    def download_premium(self):return desktop_premium()

    # SCS_SPARE_WORKER=0 turns the waiting worker off (diagnostics, comparisons).
    spare_workers=__import__('os').environ.get('SCS_SPARE_WORKER')!='0'
    @staticmethod
    def worker_env():
        import os
        from web.js_runtime import runtime_path
        from runtime_paths import resource_root
        env=os.environ.copy()
        paths=[resource_root()/'bin'/'deno.exe',resource_root()/'bin'/'deno',
               Path(__file__).parent/'development/tools/deno-2.9.6/deno.exe']
        path=runtime_path() or next((str(p.resolve()) for p in paths if p.is_file()),None)
        if path:env['SCS_DENO_PATH']=path
        return env

    def _start(self,command,**kwargs):
        if 'env' not in kwargs:kwargs['env']=self.worker_env()
        return super()._start(command,**kwargs)

    def adopt_worker(self,process):
        """Own a spare URL worker (web.spare_worker) as this job's process: cancel stops it."""
        if process is None:return None
        with self.lock:
            if self.cancelled.is_set():
                process.kill();raise RenderCancelled()
            self.process=process
        return process

    @classmethod
    def warm_worker(cls):
        """Keep one URL worker waiting with yt-dlp loaded, in the background."""
        from web import spare_worker
        threading.Thread(target=lambda:spare_worker.warm(cls.worker_env()),daemon=True,name='spare-url-worker').start()

def public_url(value):
    if not isinstance(value,str) or len(value)>4096 or any(ord(c)<32 or c in '\\"' for c in value):
        raise ValueError('unsupported_url')
    u=urlsplit(value)
    if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or u.port not in (None,80,443):
        raise ValueError('unsupported_url')
    # DNS + actual peer validation is repeated inside the isolated shared worker.
    from web.network_guard import public_ip
    import ipaddress
    try:ipaddress.ip_address(u.hostname)
    except ValueError:
        if '.' not in u.hostname or u.hostname.lower().endswith(('.localhost','.local')):raise ValueError('unsupported_url')
    else:
        if not public_ip(u.hostname):raise ValueError('unsupported_url')
    return value

def deep_link(uri):
    if len(uri)>8192 or any(ord(c)<32 for c in uri) or re.search(r'%(?![a-fA-F0-9]{2})',uri):raise ValueError('unsupported_url')
    u=urlsplit(uri)
    if u.scheme!='cutsavestudio' or u.netloc!='download' or u.path not in ('','/') or u.fragment:raise ValueError('unsupported_url')
    q=parse_qs(u.query,strict_parsing=True,errors='strict')
    if set(q)!={'url'} or len(q['url'])!=1:raise ValueError('unsupported_url')
    return public_url(q['url'][0])


class DesktopJob:
    def __init__(self,folder,url,previous=None,values=None):
        self.owner=DesktopRenderer();self.error=None;self.done=threading.Event()
        self.timings=[]
        self.job={'folder':Path(folder)/('url-'+uuid.uuid4().hex),'state':'running','progress':None}
        self.job['folder'].mkdir(parents=True,exist_ok=False)
        self.url=public_url(url);self.previous=previous;self.values=values
    def run(self):
        try:
            if self.previous is None:
                started=time.perf_counter()
                action(self.job,self.owner,self.url,'inspect')
                self.timings.append({'stage':'metadata','seconds':time.perf_counter()-started})
                metadata=self.job['metadata']
                info=self.job['folder']/'source-info.json'
                if info.is_file():metadata['_extractor_info']=str(info)
                thumb=metadata.pop('thumbnail_file',None)
                if thumb:
                    thumb=(self.job['folder']/thumb).resolve()
                    if thumb.parent!=self.job['folder'].resolve() or not thumb.is_file():raise ValueError('invalid_thumbnail_path')
                    metadata['_thumbnail']=str(thumb)
                # Direct media URLs often have no extractor duration/dimensions.
                # Prepare one guarded, bounded local copy for probing and later edits.
                if not metadata.get('duration') and metadata.get('extractor')=='Generic':
                    self.job['stage']='source-preparation'
                    prepared={'folder':self.job['folder']/'prepared'};prepared['folder'].mkdir()
                    started=time.perf_counter()
                    if info.is_file():
                        import shutil
                        shutil.copyfile(info,prepared['folder']/'source-info.json')
                    action(prepared,self.owner,self.url,'download',reuse_info=info.is_file())
                    self.timings.append({'stage':'generic_download','seconds':time.perf_counter()-started})
                    from web.media import inspect
                    from edit_engine import probe
                    from fractions import Fraction
                    import hashlib
                    path=prepared['result_path'];local=inspect(path,self.owner,max_pixels=7680*4320)
                    v=next(s for s in probe(path,self.owner)['streams'] if s['codec_type']=='video')
                    fps=float(Fraction(v.get('avg_frame_rate') or '0/1'))
                    metadata.update(duration=local['duration'],has_audio=local['has_audio'])
                    for f in metadata['formats']:
                        f.update(width=local['width'],height=local['height'],fps=fps,vcodec=local['video_codec'],acodec=local['audio_codec'],bytes=path.stat().st_size)
                    metadata['quality']=catalog(metadata,desktop_premium())
                    with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
                    metadata['_prepared']=(str(path),digest)
            else:
                spec,ids=selection(self.previous,premium=desktop_premium(),**self.values)
                cached=self.previous.get('_prepared')
                if cached:
                    import hashlib
                    from web.download_finish import finish
                    path=Path(cached[0])
                    with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
                    if digest!=cached[1]:raise ValueError('download_source_changed')
                    finish(self.job,self.owner,path,spec)
                else:action(self.job,self.owner,self.url,'download','/'.join(ids),selection=spec,allowed_ids=ids,preferred_container=spec.container)
            self.job['state']='completed'
        except Exception as exc:
            self.error=str(exc);self.job['state']='cancelled' if self.owner.cancelled.is_set() else 'failed'
        finally:self.done.set()
    def start(self):
        threading.Thread(target=self.run,daemon=True).start();return self
    def cancel(self):self.owner.cancel()
