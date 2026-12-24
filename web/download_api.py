"""Local URL jobs reusing installed yt-dlp and shared worker ownership/lifetime."""
import json, subprocess, sys, time, os, signal
from pathlib import Path
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from typing import Literal
from web.download_quality import catalog,choose,candidates,request_premium,owner_premium
from edit_engine import RenderCancelled, capture, probe
from runtime_paths import media_engine

class URLSpec(BaseModel):
    model_config=ConfigDict(extra='forbid')
    url:str=Field(min_length=8,max_length=4096)
class CollectionSpec(URLSpec):
    page:int=Field(default=1,ge=1,le=50,strict=True)
    tab:Literal['original','videos','shorts','streams','podcasts','playlists']='original'

class OutputGroup(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=1,max_length=80)
    cut_indices:list[StrictInt]=Field(min_length=1,max_length=20)
    @model_validator(mode='after')
    def valid(self):
        if not self.name.strip() or any(ord(c)<32 for c in self.name):raise ValueError('invalid_group_name')
        if any(type(i) is not int or i<0 for i in self.cut_indices):raise ValueError('invalid_cut_group')
        return self
class CutAudio(BaseModel):
    # ASVS 2.2.1/2.2.2: finite, bounded values at the trusted API boundary.
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    enabled:bool=False
    mode:Literal['gain','lufs','peak']='lufs'
    gain_db:float=Field(default=0,ge=-30,le=12)
    lufs:float=Field(default=-14,ge=-70,le=-5)
    true_peak:float=Field(default=-1.5,ge=-9,le=0)
    limiter:bool=True
    ceiling_db:float=Field(default=-1,ge=-30,le=0)

    def settings(self):
        from audio_processing import AudioSettings
        return AudioSettings(self.enabled,'LUFS' if self.mode=='lufs' else 'Gain dB',
                             str(self.gain_db),str(self.lufs),str(self.true_peak),self.enabled and (self.limiter or self.mode=='peak'),self.ceiling_db)

class TimeCut(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    start_seconds:float=Field(ge=0)
    end_seconds:float=Field(gt=0)
    audio:CutAudio=Field(default_factory=CutAudio)
    @model_validator(mode='after')
    def valid(self):
        if self.end_seconds<=self.start_seconds:raise ValueError('invalid_time')
        return self
class DownloadSpec(BaseModel):
    model_config=ConfigDict(extra='forbid')
    inspect_job:str=Field(pattern=r'^[a-f0-9]{32}$')
    format_id:str|None=Field(default=None,min_length=1,max_length=120)
    resolution:int|None=Field(default=None,ge=0,le=4320)
    fps:float|None=Field(default=None,gt=0,allow_inf_nan=False)
    container:Literal['Auto','MP4','MKV','MOV','WebM']='Auto'
    video_codec:str='Auto'
    audio_codec:str='Auto'
    time_cuts:list[TimeCut]=Field(default_factory=list,max_length=20)
    cut_output:Literal['separate','joined']='separate'
    output_groups:list[OutputGroup]=Field(default_factory=list,max_length=20)
    media_kind:Literal['video','audio']='video'
    audio_format:Literal['MP3','WAV','FLAC','AAC']='MP3'
    audio_bitrate:Literal[128,192,256,320]=192
    audio_sample_rate:Literal[44100,48000,96000]=48000
    audio_pcm:Literal['pcm_s16le','pcm_s24le','pcm_f32le']='pcm_s16le'
    whole_audio:CutAudio=Field(default_factory=CutAudio)
    @model_validator(mode='after')
    def groups_valid(self):
        if self.output_groups:
            indices=[i for g in self.output_groups for i in g.cut_indices]
            if not self.time_cuts or sorted(indices)!=list(range(len(self.time_cuts))):raise ValueError('invalid_cut_group')
        if self.audio_format=='MP3' and self.media_kind=='audio' and self.audio_sample_rate==96000:raise ValueError('invalid_audio_sample_rate')
        return self

def av1_playable():
    """This computer can play AV1 (av1_transcode measures and caches it); unknown counts as yes."""
    try:
        from av1_transcode import device_can_play_av1
        return bool(device_can_play_av1())
    except Exception:
        return True

def prefer_av1(spec):
    """4K and above download the AV1 stream (half the size of VP9).

    A chosen video codec other than AV1 is converted after the download. With
    the codec left on Auto on a computer that cannot play AV1, VP9 is taken
    directly instead: downloading it is faster than converting a 4K AV1 file.
    """
    from web.download_quality import AV1_FROM
    if not spec.resolution or spec.resolution<AV1_FROM:return False
    return spec.video_codec!='Auto' or av1_playable()

def selection(metadata,*,premium=False,**values):
    avoid_av1=bool(values.pop('avoid_av1',False))  # set by download_output_plan.source_preference
    spec=DownloadSpec(inspect_job='0'*32,**values)
    if spec.media_kind=='audio':
        if metadata.get('has_audio') is False:raise ValueError('source_has_no_audio')
        if spec.time_cuts and (not metadata.get('duration') or any(c.end_seconds>metadata['duration'] for c in spec.time_cuts)):raise ValueError('cut_out_of_range')
        return spec,[]
    fs=candidates(metadata,spec.resolution,spec.fps,spec.format_id,spec.container,premium=premium,prefer_av1=not avoid_av1 and prefer_av1(spec))
    caps=catalog(metadata)['containers']
    if spec.container=='Auto':
        if spec.video_codec!=spec.audio_codec or spec.video_codec!='Auto':raise ValueError('select_container_for_codec')
    else:
        if spec.container not in caps:raise ValueError('invalid_download_codec')
        for kind,v in [('video',spec.video_codec),('audio',spec.audio_codec)]:
            if v!='Auto' and v not in caps[spec.container][kind]:raise ValueError('invalid_download_codec')
    if spec.time_cuts and (not metadata.get('duration') or any(c.end_seconds>metadata['duration'] for c in spec.time_cuts)):raise ValueError('cut_out_of_range')
    return spec,[f['id'] for f in fs]

def action(job,owner,url,operation,format_id=None,**extra):
    premium=extra.pop('premium',None)
    if premium is not None:owner.download_premium=premium if callable(premium) else premium is True
    selection=extra.pop('selection',None)
    allowed_ids=extra.pop('allowed_ids',[])
    preview=bool(extra.get('preview'))
    folder=job['folder'];spec=folder/'url-request.json'
    spec.write_text(json.dumps({'url':url,'operation':operation,'format':format_id,'hosted':hasattr(owner,'output_limit_bytes'),**extra}),encoding='utf-8')
    job['stage']='url-inspect' if operation=='inspect' else 'url-download'
    command=([sys.executable,'--scs-url-worker',str(spec)] if getattr(sys,'frozen',False) else [sys.executable,'-I',str(Path(__file__).with_name('url_worker.py')),str(spec)])
    with (folder/'download.stderr.log').open('wb') as err:
        process=None
        if getattr(owner,'spare_workers',False):
            # Desktop: a worker that already loaded yt-dlp takes this job (~2 s sooner).
            from web import spare_worker
            process=owner.adopt_worker(spare_worker.take(spec))
            owner.warm_worker()
        if process is None:
            process=owner._start(command,stdout=subprocess.DEVNULL,stderr=err,start_new_session=os.name!='nt')
        deadline=time.monotonic()+(120 if operation in ('inspect','channel') else 600)
        while process.poll() is None:
            if hasattr(owner,'output_limit_bytes') and time.monotonic()>deadline:
                owner.cancel()
                raise ValueError('network_timeout')
            try:
                p=json.loads((folder/'download-progress.json').read_text(encoding='utf-8'))
                job.update(progress=min(.95,p['downloaded']/p['total']) if p.get('total') else None,updated=time.time())
            except (OSError,ValueError):pass
            time.sleep(.1)
        code=process.returncode
        if os.name!='nt':
            # The worker owns a separate session; never signal unrelated jobs.
            try:os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:pass
    (folder/'download-exit.json').write_text(json.dumps({'exit':code}),encoding='utf-8')
    if owner.cancelled.is_set():raise RenderCancelled()
    if code:
        from web.download_errors import CATEGORIES,CAUSES,youtube_source
        import logging
        try:failure=json.loads((folder/'download-error.json').read_text(encoding='utf-8'))
        except (OSError,ValueError):failure={}
        if not isinstance(failure,dict):failure={}
        reason=failure.get('category');detail=failure.get('cause')
        reason=reason if isinstance(reason,str) and reason in CATEGORIES else 'extractor_failed'
        detail=detail if isinstance(detail,str) and detail in CAUSES else 'unknown'
        logging.getLogger(__name__).warning('download worker failed category=%s cause=%s youtube=%s exit=%d',reason,detail,youtube_source(url),code)
        raise ValueError(reason)
    data=json.loads((folder/'download-result.json').read_text(encoding='utf-8'))
    job['metadata']={k:v for k,v in data.items() if k not in ('file','audio_file')}
    job['source_url']=url
    if operation=='audio' and selection is not None:
        output=folder/data['file']
        if output.resolve().parent!=folder.resolve():raise ValueError('invalid_download_path')
        from web.download_audio import finish_audio
        finish_audio(job,owner,output,selection)
        job['stage']='validated';return
    if operation=='inspect':job['metadata']['quality']=catalog(job['metadata'],owner_premium(owner))
    if operation=='download':
        output=folder/data['file']
        if output.resolve().parent!=folder.resolve():raise ValueError('invalid_download_path')
        # HLS-only sources (Dailymotion, Kick, ...) arrive as MPEG-TS; repair locally first.
        from web.transport_stream import repair as repair_transport
        output=repair_transport(output,owner)
        from web.media import inspect as inspect_local
        local=inspect_local(output,owner,max_pixels=7680*4320)  # Reject network demuxers before general probe.
        from web.download_quality import resolution,locked
        if hasattr(owner,'output_limit_bytes') and not 0<float(local.get('duration') or 0)<=600:raise ValueError('download_duration_limit')
        actual=resolution(local['width'],local['height'])
        if actual is None:raise ValueError('invalid_download_selection')
        premium=owner_premium(owner)
        if locked(actual,premium):raise ValueError('download_8k_locked')
        if data.get('audio_file'):
            audio=folder/data['audio_file']
            if audio.resolve().parent!=folder.resolve():raise ValueError('invalid_download_path')
            audio=repair_transport(audio,owner,kind='audio')
            merged=folder/'merged.mkv'
            command=[media_engine('ffmpeg'),'-v','error','-nostdin','-n','-protocol_whitelist','file,pipe',
                     '-format_whitelist','mov,matroska,webm,avi','-i',str(output),'-protocol_whitelist','file,pipe',
                     '-format_whitelist','mov,matroska,webm,mp3,aac,ogg','-i',str(audio),'-map','0:v:0','-map','1:a:0','-c','copy',str(merged)]
            remux=capture(command,owner)
            (folder/'remux.stderr.log').write_bytes(remux.stderr)
            (folder/'remux-exit.json').write_text(json.dumps({'exit':remux.returncode}),encoding='utf-8')
            if remux.returncode:raise ValueError('download_remux_failed')
            output=merged
        if selection is not None:
            if str(data.get('selected_format_id')) not in allowed_ids:raise ValueError('download_source_changed')
            from web.download_finish import finish
            finish(job,owner,output,selection)
            job['stage']='validated';return
        if preview:
            # Preview proxy only: the frame index decodes it anyway, and exports
            # never use it, so skip the separate full-decode verification.
            job['result_path']=output
            job['result']={'bytes':output.stat().st_size,'preview':True,'download_exit':code}
            job['stage']='validated';return
        if getattr(owner,'quick_verify',False):
            # Desktop: the stream-copied file already passed inspect_local and,
            # for split sources, a full FFmpeg remux; skip frame counting/decoding.
            metadata=probe(output,owner);decode_exit=None
            if not float(metadata['format'].get('duration') or 0)>0:raise ValueError('download_decode_failed')
        else:
            metadata=probe(output,owner,count_frames=True)
            from web.media import decode_download
            checked=decode_download(output,owner)
            (folder/'download-decode.stderr.log').write_bytes(checked.stderr)
            if checked.returncode:raise ValueError('download_decode_failed')
            decode_exit=checked.returncode
        if locked(actual,owner_premium(owner)):raise ValueError('download_8k_locked')
        job['result_path']=output
        job['result']={'bytes':output.stat().st_size,'duration':metadata['format'].get('duration'),'decode_exit':decode_exit,'download_exit':code}
    if operation=='image':
        output=folder/data['file']
        if output.resolve().parent!=folder.resolve() or not output.is_file():raise ValueError('invalid_image_path')
        job['result_path']=output;job['result']={**data,'download_exit':code,'decode_exit':0}
    job['stage']='ready' if operation in ('inspect','channel') else 'validated'

def install(app,state,*,full_video_only=False,allow_cuts=False):
    from fastapi import HTTPException, Request  # web server only; the desktop app never needs it
    from collections import deque
    attempts=deque(maxlen=60)
    def admit(token):
        if not full_video_only:return
        now=time.monotonic()
        recent=state.sessions[token].setdefault('url_attempts',[])
        recent[:]=[t for t in recent if now-t<600]
        while attempts and now-attempts[0]>=600:attempts.popleft()
        if len(recent)>=12 or len(attempts)>=60:raise HTTPException(429,'download_rate_limit')
        if any(j['session']==token and j['state'] in ('running','queued') for j in state.jobs.values()):raise HTTPException(409,'source_busy')
        recent.append(now);attempts.append(now)
    def web_action(job,owner,url,operation,*args,**kwargs):
        if not full_video_only:return action(job,owner,url,operation,*args,**kwargs)
        import threading
        timer=threading.Timer(120 if operation in ('inspect','channel') else 600,owner.cancel)
        timer.daemon=True;timer.start()
        try:return action(job,owner,url,operation,*args,**kwargs)
        finally:timer.cancel()
    state.download_action=action
    @app.post('/api/download/collection',status_code=202)
    def collection(spec:CollectionSpec,request:Request):
        token=state.session(request,True)
        from web.network_guard import validate_url
        from web.channel_media import tab_url
        try:validate_url(tab_url(spec.url,spec.tab))
        except (ValueError,OSError):raise HTTPException(422,'unsupported_url') from None
        with state.gate:
            admit(token)
            return state.launch_media_job(token,[],lambda j,o:web_action(j,o,spec.url,'channel',page=spec.page,tab=spec.tab),processing_budget_bytes=32_000_000)
    @app.post('/api/download/inspect',status_code=202)
    def inspect(spec:URLSpec,request:Request):
        token=state.session(request,True)
        from web.network_guard import validate_url
        try:validate_url(spec.url)
        except (ValueError,OSError):raise HTTPException(422,'unsupported_url') from None
        with state.gate:
            admit(token)
            return state.launch_media_job(token,[],lambda job,owner:web_action(job,owner,spec.url,'inspect',premium=lambda:request_premium(state,token)),processing_budget_bytes=32_000_000)
    @app.post('/api/download/start',status_code=202)
    def start(spec:DownloadSpec,request:Request,admission_only:bool=False):
        token=state.session(request,True);previous=state.own(state.jobs,spec.inspect_job,token)
        if previous['state']!='completed' or not previous.get('source_url'):raise HTTPException(409,'url_inspect_required')
        if full_video_only and spec.time_cuts and not allow_cuts:raise HTTPException(422,'full_video_only')
        # ASVS 2.3.2: repeats/overlaps count toward hosted processing duration too.
        if full_video_only and sum(c.end_seconds-c.start_seconds for c in spec.time_cuts)>600:
            raise HTTPException(422,'cut_duration_limit')
        if full_video_only and previous['metadata'].get('duration') is not None and not 0<float(previous['metadata']['duration'])<=600:raise HTTPException(422,'download_duration_limit')
        if spec.media_kind=='audio' and 'formats' not in previous['metadata']:raise HTTPException(409,'url_inspect_required')
        try:
            spec,ids=selection(previous['metadata'],premium=request_premium(state,token),**spec.model_dump(exclude={'inspect_job'}))
        except ValueError as exc:raise HTTPException(422,str(exc))
        from web.download_output import download_quote
        quote=download_quote(previous['metadata'],spec,premium=request_premium(state,token))
        if admission_only:return quote
        if quote['output_fit']=='may_exceed':raise HTTPException(413,'web_output_limit')
        with state.gate:
            admit(token)
            return state.launch_media_job(token,[],lambda job,owner:web_action(job,owner,previous['source_url'],'audio' if spec.media_kind=='audio' else 'download','/'.join(ids) or None,selection=spec,allowed_ids=ids,preferred_container=spec.container,premium=lambda:request_premium(state,token)),processing_budget_bytes=3_000_000_000)
