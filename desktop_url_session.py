"""Owned temporary preparation; shared guarded worker and exact finishing only."""
import hashlib, shutil, tempfile, threading, uuid, re,time
from pathlib import Path
from desktop_url_download import DesktopRenderer, public_url, DesktopJob, desktop_premium
from web.download_lazy import action, selection
from web.download_finish import finish

# Cut preview proxy: the smallest watchable stream, independent of the export
# quality. A one-hour video is a few tens of MB instead of one or more GB.
PREVIEW_SELECTOR=('bv*[height>=140][height<=240][protocol=https]/wv*[height>=140][protocol=https]/'
                  'bv*[height<=360][protocol=m3u8_native]/wv*[protocol=m3u8_native]/w[protocol=https]/w[protocol=http]/w')

def digest(path):
    # Same unchanged file, same process: hashed once (see file_hash_cache).
    from file_hash_cache import sha256
    return sha256(path)

def publish(source,folder,name,owner):
    """Exclusive creation: never overwrite an existing result, even in a race."""
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    name=re.sub(r'[\x00-\x1f<>:"/\\|?*]','_',name).strip(' .')[:100] or 'Output'
    if name.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}:name='_'+name
    import os
    linkable=True
    for n in range(10000):
        target=folder/(name+(f' ({n})' if n else '')+Path(source).suffix)
        if linkable:
            # Same drive: a hard link is the finished file without copying
            # gigabytes; os.link never replaces an existing name either.
            try:
                from file_hash_cache import link
                link(source,target);return target
            except FileExistsError:continue
            except OSError:linkable=False
        try:out=target.open('xb');break
        except FileExistsError:continue
    else:raise ValueError('output_collision')
    try:
        with out,Path(source).open('rb') as src:
            while block:=src.read(1024*1024):
                if owner.cancelled.is_set():raise ValueError('cancelled')
                out.write(block)
    except BaseException:
        target.unlink(missing_ok=True) # exclusively created incomplete file only
        raise
    return target

class WorkspaceSession:
    def __init__(self,url,cache_root=None):
        self.url=public_url(url)
        self.temp=tempfile.TemporaryDirectory(prefix='scs-url-',dir=cache_root)
        self.root=Path(self.temp.name).resolve();self.metadata=None;self.cached=None;self.closed=False
        self.owner=None;self.done=threading.Event();self.done.set();self.state='idle';self.error=None;self.result=None
        self.progress={};self.thread=None
        self.timings=[]
    def folder(self):
        p=self.root/uuid.uuid4().hex;p.mkdir();return p
    def start(self,kind,values=None,groups=None,destination=None):
        if not self.done.is_set() or self.closed:raise ValueError('session_busy')
        self.owner=DesktopRenderer();self.done=threading.Event();self.state='running';self.error=None;self.result=None
        self.resource_error=None
        self.progress={'stage':kind,'progress':None}
        def run():
            try:
                started=time.perf_counter()
                if hasattr(self,'preview_done'):self.preview_done.wait()
                if kind=='inspect':
                    # Keep the already-tested Generic duration preparation.
                    j=DesktopJob(self.root,self.url);j.owner=self.owner;self.progress=j.job;j.run()
                    self.timings.extend(j.timings)
                    self.timings.append({'stage':'metadata_including_generic_preparation','seconds':time.perf_counter()-started})
                    if j.job['state']!='completed':raise ValueError(j.error or 'cancelled')
                    self.metadata=j.job['metadata']
                    # Audio-only or Premium-only sources have no usable video resolution;
                    # the panel offers audio export or the lock message instead.
                    r=next((r for r in self.metadata['quality']['resolutions'] if not r['locked']),None)
                    cached=self.metadata.get('_prepared')
                    if cached and r:
                        initial={'resolution':r['value'],'container':'Auto'}
                        self.cached=((self.key(initial),initial['container']),Path(cached[0]),cached[1])
                    # Metadata only. Generic extractors may already need a bounded
                    # local file to determine duration; keep it for later reuse.
                    self.result=self.cached[1] if self.cached else None
                elif kind=='prepare':self.result=self.prepare(values)
                elif kind=='preview':self.result=self.prepare_preview()
                elif kind in ('export','recover'):
                    from native_download_queue import DownloadQueue
                    queue=DownloadQueue()
                    if kind=='export':
                        source_values={k:v for k,v in values.items() if k!='outputs'}
                        if 'outputs' in values:
                            from download_output_plan import build_plan,source_preference
                            source_values=source_preference(source_values,values['outputs'])
                            specs=build_plan(self.metadata,source_values,groups,values['outputs'],premium=desktop_premium())
                        else:specs=[{'name':g['name'],'spec':selection(self.metadata,premium=desktop_premium(),**{**source_values,'time_cuts':g['time_cuts'],'cut_output':'joined'})[0].model_dump()} for g in groups]
                        thumbnail=self.metadata.get('_thumbnail') if any(s.get('kind')=='thumbnail' for s in specs) else None
                        if thumbnail and not Path(thumbnail).resolve().is_relative_to(self.root):raise ValueError('invalid_thumbnail_path')
                        if all(s.get('kind')=='thumbnail' for s in specs):path=Path(thumbnail)
                        else:
                            sections=self.sections(source_values,specs)
                            if sections:path,specs=sections
                            else:path=self.prepare(source_values)
                        jid=queue.add(path,specs,destination,thumbnail=thumbnail)
                    else:jid=values['queue_id']
                    self.result=queue.run(jid,self.owner,lambda job:setattr(self,'progress',job))
                self.state='completed'
            except Exception as exc:
                self.error=self.resource_error or str(exc);self.state='cancelled' if self.owner.cancelled.is_set() and not self.resource_error else 'failed'
            finally:self.done.set()
        done=self.done
        def budget():
            while not done.wait(1):
                try:
                    total=sum(p.stat().st_size for p in self.root.rglob('*') if p.is_file())
                    scratch=self.progress.get('folder')
                    if scratch and not Path(scratch).resolve().is_relative_to(self.root):total+=sum(p.stat().st_size for p in Path(scratch).rglob('*') if p.is_file())
                    # Free desktop edition: no size cap, only keep the disk from filling up.
                    if shutil.disk_usage(self.root).free<512*1024**2:
                        self.resource_error='insufficient_disk_space';self.cancel();return
                except OSError:pass
        self.thread=threading.Thread(target=run,daemon=True);self.thread.start()
        threading.Thread(target=budget,daemon=True).start();return self
    def key(self,values):
        _,ids=selection(self.metadata,premium=desktop_premium(),**values)
        return tuple(ids)
    def prepare(self,values):
        started=time.perf_counter()
        key=self.key(values)
        cache_key=(key,values.get('container','Auto'))
        if self.cached and self.cached[0]==cache_key:
            if digest(self.cached[1])!=self.cached[2]:raise ValueError('download_source_changed')
            self.timings.append({'stage':'source_hash_reuse','seconds':time.perf_counter()-started})
            return self.cached[1]
        # UI releases the player before replacing this sole prepared source.
        if self.cached:
            self.remove_owned(self.cached[1].parent);self.cached=None
        if shutil.disk_usage(self.root).free<2*1024**3:raise ValueError('insufficient_disk_space')
        info=Path(self.metadata.get('_extractor_info',''))
        reuse=info.is_file() and info.resolve().is_relative_to(self.root)
        from web.download_errors import youtube_source
        from download_status import codec_label
        # "AV1 indiriliyor…": the codec of the format yt-dlp is asked for first.
        first=next((f for f in self.metadata.get('formats') or [] if str(f.get('id'))==str(key[0])),None) if key else None
        codec=codec_label(first.get('vcodec')) if first else None
        attempts=[0]
        def make_job():
            attempts[0]+=1
            self.progress={'folder':self.folder(),'stage':'url-download','progress':None,'codec':codec}
            # A YouTube retry follows a refused media URL: give the new worker
            # no saved inspection, so it asks YouTube for fresh URLs.
            if reuse and (attempts[0]==1 or not youtube_source(self.url)):shutil.copyfile(info,self.progress['folder']/'source-info.json')
            return self.progress
        self._action_retry(make_job,'download','/'.join(key),preferred_container=values.get('container','Auto'),reuse_info=reuse)
        if str(self.progress.get('metadata',{}).get('selected_format_id')) not in key:raise ValueError('download_source_changed')
        path=Path(self.progress['result_path']);self.cached=(cache_key,path,digest(path))
        self.timings.append({'stage':'download','seconds':time.perf_counter()-started})
        return path
    def _action_retry(self,make_job,*args,**kwargs):
        """Worker action with retries for YouTube's temporary 403 (see transient_retry)."""
        from transient_retry import action_with_retry
        def on_retry(attempt,delay):
            self.progress=dict(self.progress,stage='url-retry',retry=attempt,progress=None)
            self.timings.append({'stage':'retry_after_403','attempt':attempt,'delay':delay})
        return action_with_retry(make_job,self.owner,self.url,*args,on_retry=on_retry,**kwargs)
    def resolve(self,values):
        """Direct media URLs for the chosen quality (short-lived; used at once)."""
        key=self.key(values)
        job=self._action_retry(lambda:{'folder':self.folder(),'stage':'url-resolve','progress':None},
                               'resolve','/'.join(key),preferred_container=values.get('container','Auto'))
        streams=job['metadata'].get('streams') or []
        if not streams or str(job['metadata'].get('selected_format_id')) not in key:raise ValueError('download_source_changed')
        return streams
    def sections(self,values,specs):
        """Fetch only the cut windows; None means use the full download."""
        from section_download import download_sections
        from edit_engine import RenderCancelled
        if self.cached and self.cached[0]==(self.key(values),values.get('container','Auto')):return None  # already have it
        self.progress={'folder':self.folder(),'stage':'url-sections','progress':None}
        started=time.perf_counter()
        try:
            def retried(attempt,delay):
                self.progress.update(stage='url-retry',retry=attempt)
                self.timings.append({'stage':'section_retry_after_403','attempt':attempt,'delay':delay})
            result=download_sections(lambda:self.resolve(values),specs,self.metadata.get('duration'),self.progress['folder'],self.owner,
                                     lambda p:self.progress.update(progress=p,stage='url-sections'),retried=retried)
        except RenderCancelled:raise
        except Exception as exc:
            if self.owner.cancelled.is_set():raise
            self.timings.append({'stage':'sections_fallback','error':str(exc)[:120]})
            return None
        if result:self.timings.append({'stage':'sections','seconds':time.perf_counter()-started})
        return result
    def prepare_preview(self):
        """Low-resolution proxy for the cut preview, cached for this source."""
        cached=getattr(self,'preview_cached',None)
        if cached and Path(cached).is_file():return Path(cached)
        if shutil.disk_usage(self.root).free<1024**3:raise ValueError('insufficient_disk_space')
        started=time.perf_counter()
        def make_job():
            self.progress={'folder':self.folder(),'stage':'url-preview','progress':None}
            return self.progress
        self._action_retry(make_job,'download',PREVIEW_SELECTOR,preview=True)
        self.preview_cached=Path(self.progress['result_path'])
        self.timings.append({'stage':'preview_proxy','seconds':time.perf_counter()-started,'bytes':self.preview_cached.stat().st_size})
        return self.preview_cached
    def remove_owned(self,path):
        path=Path(path).resolve()
        if path==self.root or not path.is_relative_to(self.root):raise ValueError('unsafe_cleanup')
        shutil.rmtree(path)
    def cancel(self):
        if self.owner:self.owner.cancel()
    def close(self):
        self.closed=True;self.cancel()
        def cleanup():
            self.done.wait()
            if hasattr(self,'preview_done'):self.preview_done.wait()
            try:self.temp.cleanup()
            except OSError:pass # locked file remains private temp; never force delete
        threading.Thread(target=cleanup,daemon=True).start()
