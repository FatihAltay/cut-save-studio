"""Session-owned multi-source adapter for the shared exact-frame renderer."""
import json
import logging
import threading
import time
import uuid
from dataclasses import replace
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from fastapi import HTTPException, Request, Query
from fastapi.responses import FileResponse, JSONResponse
from edit_engine import RenderCancelled, capture, probe
from edit_models import EditClip, EditPlan, EditOutput
from runtime_paths import media_engine
from web.media import inspect, exact_source
from web.compression import WebRenderer, budget
from web.editor_layers import LayerSpec

def require_editor_available():
    """Rough editing is retired; retained renderer code is not a product entry point."""
    raise HTTPException(410, "editor_removed")

from web.output_policy import output_limit, validate_output
from web.storage_capacity import capacity_for, processing_budget, ProcessingGuard, StorageBudgetExceeded, editor_quote, preparation_budget, STALL_SECONDS

class Ref(BaseModel):
    model_config = ConfigDict(extra='forbid')
    source_id: str = Field(pattern=r'^[a-f0-9-]{32,36}$')
    upload_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    photo_seconds: float | None = Field(default=None,ge=.1,le=60,allow_inf_nan=False)

class Clip(BaseModel):
    model_config = ConfigDict(extra='forbid')
    source_id: str = Field(pattern=r'^[a-f0-9-]{32,36}$')
    start_frame: int = Field(ge=0, strict=True)
    end_frame: int = Field(gt=0, strict=True)
    text: str = Field(default='',max_length=500)
    @field_validator('text')
    @classmethod
    def literal_text(cls,value):
        if value.count('\n')>3 or any(ord(x)<32 and x!='\n' for x in value):raise ValueError('invalid_caption')
        return value

class Sequence(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    sources: list[Ref] = Field(min_length=1,max_length=40)
    clips: list[Clip] = Field(min_length=1,max_length=200)
    container: Literal['MP4','MKV','MOV','WebM'] = 'MP4'
    video_codec: str = 'H.264'
    audio_codec: str = 'AAC'
    audio_bitrate: Literal[0,48,96,128,192,256,320] = 192
    bitrate_kbps: int = Field(default=4000, ge=100, le=20000, strict=True)
    compression: Literal['none','bitrate','target'] = 'none'
    target_mb: float | None = Field(default=None, gt=0, le=256)
    width: int | None = Field(default=None, ge=2, le=8192, strict=True)
    height: int | None = Field(default=None, ge=2, le=8192, strict=True)
    resize_mode: Literal["fit","pad","crop","stretch"] = "pad"
    layers: LayerSpec | None = None
    processing_budget_bytes: int | None = Field(default=None, gt=0, strict=True)


def install(app, state):
    capacity = capacity_for(state)

    def launch(token, items, action, intent=None, *, processing_budget_bytes=None, copy_bytes=0, output_kind='video'):
        with state.gate:
            if sum(j['session']==token for j in state.jobs.values()) >= 64:
                raise HTTPException(429, 'session_job_limit_wait_for_expiry')
            if any(i['busy'] for i in items): raise HTTPException(409, 'source_busy')
            if sum(j['state'] in ('running','queued') for j in state.jobs.values()) >= 4:
                raise HTTPException(429, 'queue_full')
            jid = uuid.uuid4().hex
            folder = state.ROOT / jid
            reserved = processing_budget(items, processing_budget_bytes, copy_bytes)
            # Photo preparation writes a cache alongside its source. Cover that
            # growth too; originals and pre-existing caches are already on disk.
            capacity.require_room(reserved)
            folder.mkdir()  # Never adopt or clean a pre-existing UUID folder.
            admitted = False
            weekly_handle = None
            weekly = getattr(state, 'weekly_compression', None)
            owner = WebRenderer()
            owner.workspace_folder = folder
            owner.output_limit_bytes = output_limit(output_kind)
            guard = ProcessingGuard(capacity, jid, owner)
            owner.capacity_check = guard.check
            job = dict(id=jid, session=token, folder=folder, state='queued', settled=False, stage='waiting', progress=None,
                       metadata=None, error=None, result=None, updated=time.time(), owner=owner,
                       processing_budget_bytes=reserved, output_limit_bytes=owner.output_limit_bytes)
            from web.download_names import naming_context
            job.update(naming_context(items, intent))
            try:
                capacity.reserve(jid, reserved, [folder, *[i['folder'] for i in items]], 'processing')
                admitted = True
                if weekly: weekly_handle = weekly.reserve(token, jid, items, intent)
                (folder/'.scs-owned').touch()
                if intent: state.queue_journal.record(job,items,*intent)
                for item in items: item['busy'] = True
                state.jobs[jid] = job
                def work():
                    try:
                        if owner.cancelled.is_set(): raise RenderCancelled()
                        guard.start()
                        if owner.cancelled.is_set(): raise RenderCancelled()
                        job.update(state='running', updated=time.time())
                        action(job, owner)
                        # Even a job that finishes between watchdog samples must
                        # pass its budget and free-space check before publication.
                        guard.close()
                        with state.gate:
                            guard.check()
                            for key in ('result_path','preview_path','reference_path'):
                                if job.get(key): validate_output(job[key], owner.output_limit_bytes)
                            if owner.cancelled.is_set(): raise RenderCancelled()
                            if weekly: weekly.settle(weekly_handle, True)
                            job.update(state='completed', progress=1)
                    except (RenderCancelled, StorageBudgetExceeded):
                        job.update(state='failed' if guard.reason else 'cancelled', error=guard.reason)
                    except Exception as exc:
                        job.update(state='failed', error=guard.reason or (str(exc) if isinstance(exc,ValueError) else 'media_operation_failed'))
                        try:
                            (folder/'failure.json').write_text(json.dumps({'type':type(exc).__name__, 'error':str(exc)}),encoding='utf-8')
                        except OSError:
                            logging.getLogger(__name__).warning('Failure diagnostics could not be written')
                    finally:
                        guard.close()
                        with state.gate:
                            for item in items: item.update(busy=False, created=time.time())
                            if job['state'] != 'completed':
                                try:
                                    if weekly: weekly.settle(weekly_handle, False)
                                except Exception:
                                    logging.getLogger(__name__).exception('Compression quota refund failed')
                                # A cancelled/over-budget result is never downloadable,
                                # even if an encoder produced a valid-looking file.
                                job.pop('result_path', None)
                                job.pop('preview_path', None)
                                job.pop('reference_path', None)
                                job['result'] = None
                            job['updated'] = time.time(); job['settled'] = True
                            capacity.release(jid)
                            try:
                                state.queue_journal.finish(job)
                                (folder/'status.json').write_text(json.dumps(state.public(job)),encoding='utf-8')
                            except Exception:
                                # Admission and source locks must not leak on a full
                                # disk or failed journal write. Restart readmits work.
                                logging.getLogger(__name__).exception('Job finalization could not be persisted')
                future = state.executor.submit(work)
                job['future'] = future
                def discarded(future):
                    # Executor shutdown may cancel a queued future before work()
                    # ever starts. That path still releases admission exactly once.
                    if future.cancelled():
                        with state.gate:
                            for item in items: item.update(busy=False, created=time.time())
                            job.update(state='cancelled', settled=True, updated=time.time())
                            capacity.release(jid)
                            try:
                                if weekly: weekly.settle(weekly_handle, False)
                            except Exception:
                                logging.getLogger(__name__).exception('Cancelled compression refund failed')
                            try: state.queue_journal.finish(job)
                            except Exception: logging.getLogger(__name__).exception('Cancelled job journal failed')
                future.add_done_callback(discarded)
            except BaseException:
                try:
                    if weekly: weekly.settle(weekly_handle, False)
                except Exception:
                    logging.getLogger(__name__).exception('Unstarted compression refund failed')
                for item in items: item['busy'] = False
                state.jobs.pop(jid, None)
                if admitted: capacity.release(jid)
                try:
                    if job.get('queue_owner'): state.queue_journal.forget(jid)
                    if folder.exists(): state.clean_owned(folder)
                except OSError:
                    logging.getLogger(__name__).warning('Unstarted job cleanup deferred')
                raise
            return state.public(job)

    state.launch_media_job = launch

    def cancel_media_job(job):
        with state.gate:
            if job['state'] not in ('queued','running') or job.get('settled', True):
                return
            job['owner'].cancel()
            future = job.get('future')
            # True means work() cannot start; its done callback owns release.
            # False means a worker already owns the files, so only its finally
            # block may release the source locks and reservation.
            if future is not None: future.cancel()
    state.cancel_media_job = cancel_media_job

    @app.get('/api/editor/capacity')
    def editor_capacity(request: Request):
        require_editor_available()
        state.session(request)
        from web.limits import FILE_BYTES
        return {**capacity.describe(), 'input_file_bytes': dict(FILE_BYTES),
                'processing_budget_policy': 'explicit_workspace_ceiling',
                'default_processing_base_bytes': 256 * 1024 * 1024,
                'default_source_multiplier': 2, 'output_size_guaranteed': False,
                'job_timeout_seconds': None, 'stall_timeout_seconds': STALL_SECONDS,
                'output_limit_bytes': output_limit(), 'concurrency': 1}

    def index(item, job, owner, photo_seconds=None):
        job['stage'] = 'exact-index'
        if item['kind']=='photo':
            from web.photo_sequence import photo_source
            source,meta=photo_source(item,3 if photo_seconds is None else photo_seconds,owner)
            item['metadata']=meta
            return source
        if item['kind']!='video' or photo_seconds is not None:
            raise ValueError('source_type_mismatch')
        if 'index' not in item:
            meta = inspect(item['path'], owner)
            indexed = exact_source(item['path'], owner, meta)
            item['index'], item['metadata'] = indexed, meta
        return item['index']

    @app.post('/api/editor/prepare/{uid}', status_code=202)
    def prepare(uid: str, request: Request, preview: bool = True,
                photo_seconds: float | None = Query(default=None,ge=.1,le=60,allow_inf_nan=False),
                processing_budget_bytes: int | None = Query(default=None,gt=0)):
        require_editor_available()
        token = state.session(request, True)
        item = state.own(state.uploads, uid, token)
        def action(job, owner):
            source = index(item, job, owner,photo_seconds)
            job['metadata'] = {**item['metadata'], 'duration':source.end_pts-source.pts[0],
                               'frame_count':len(source.pts), 'pts':[p-source.pts[0] for p in source.pts],
                               'end':source.end_pts-source.pts[0], 'sha256':item['sha256']}
            if not preview:
                job['stage']='ready'
                return
            job['stage'] = 'preview-proxy'
            # A bounded preview is disposable; render always uses the original upload.
            proxy = job['folder']/'preview.mp4'
            cmd = [media_engine('ffmpeg'),'-hide_banner','-nostdin','-n','-i',str(source.path),
                   '-map','0:v:0','-map','0:a:0?','-vf','scale=768:432:force_original_aspect_ratio=decrease:force_divisible_by=2',
                   '-c:v','libx264','-preset','ultrafast','-crf','28','-threads','2','-fps_mode','passthrough',
                   '-c:a','aac','-b:a','96k','-movflags','+faststart',str(proxy)]
            result = capture(cmd, owner)
            (job['folder']/'proxy.stderr.log').write_bytes(result.stderr)
            (job['folder']/'proxy-command.json').write_text(json.dumps({'command':cmd,'exit':result.returncode}),encoding='utf-8')
            if owner.cancelled.is_set(): raise RenderCancelled()
            if result.returncode: raise ValueError('preview_proxy_failed')
            data = probe(proxy, owner, count_frames=True)
            v = next(s for s in data['streams'] if s['codec_type']=='video')
            if int(v['nb_read_frames']) != len(source.pts): raise ValueError('preview_frame_mismatch')
            job['preview_path'] = proxy
            job['stage'] = 'ready'
        return launch(token, [item], action, processing_budget_bytes=preparation_budget(
            item, preview=preview, photo_seconds=photo_seconds, requested=processing_budget_bytes))

    @app.get('/api/editor/preview/{jid}')
    def preview(jid: str, request: Request):
        require_editor_available()
        job = state.own(state.jobs, jid, state.session(request))
        if job['state'] != 'completed' or not job.get('preview_path'): raise HTTPException(409,'preview_unavailable')
        try: validate_output(job['preview_path'], min(output_limit(),job.get('output_limit_bytes', output_limit())))
        except ValueError: raise HTTPException(413,'output_limit_exceeded') from None
        return FileResponse(job['preview_path'], media_type='video/mp4')

    @app.post('/api/editor/render', status_code=202)
    def render(spec: Sequence, request: Request, comparison: bool = False, preview: bool = False, admission_only: bool = False):
        require_editor_available()
        state.require_feature(request,"edit_export")
        if comparison:state.require_feature(request,"convert_compress")
        if spec.width is not None:state.require_feature(request,"resize")
        if any(c.text for c in spec.clips):state.require_feature(request,"text_overlay")
        if spec.layers and spec.layers.visual:state.require_feature(request,"visual_layer")
        if spec.layers and spec.layers.music:state.require_feature(request,"music_layer")
        token = state.session(request, True)
        if len({r.source_id for r in spec.sources}) != len(spec.sources): raise HTTPException(422,'duplicate_source')
        if len({r.upload_id for r in spec.sources}) != len(spec.sources): raise HTTPException(422,'duplicate_upload')
        ids = {r.source_id for r in spec.sources}
        if any(c.source_id not in ids or c.start_frame >= c.end_frame for c in spec.clips): raise HTTPException(422,'invalid_clip')
        available = state.capabilities()[spec.container]
        if spec.video_codec not in available['video'] or spec.audio_codec not in available['audio']:
            raise HTTPException(422,'unsupported_codec')
        if spec.compression=='target' and (spec.video_codec!='H.264' or spec.target_mb is None): raise HTTPException(422,'compression_target_codec')
        from edit_engine import LOSSLESS_AUDIO
        if spec.compression=='target' and spec.audio_codec in LOSSLESS_AUDIO:raise HTTPException(422,'compression_target_codec')
        if spec.compression!='target' and spec.target_mb is not None: raise HTTPException(422,'compression_method')
        if spec.compression=='target' and not spec.audio_bitrate:raise HTTPException(422,'target_requires_audio_bitrate')
        if comparison and (spec.container!='MP4' or spec.video_codec!='H.264'):raise HTTPException(422,'comparison_requires_h264_mp4')
        if (spec.width is None)!=(spec.height is None) or any(v is not None and v%2 for v in (spec.width,spec.height)):
            raise HTTPException(422,'invalid_canvas')
        if spec.width is not None and spec.width*spec.height>8_388_608:
            raise HTTPException(422,'invalid_canvas')
        if comparison and spec.layers:raise HTTPException(422,'layers_use_composite_preview')
        items = [state.own(state.uploads, r.upload_id, token) for r in spec.sources]
        owned={}
        if spec.layers:
            for key in ('visual','music'):
                layer=getattr(spec.layers,key)
                if layer:
                    owned[key]=state.own(state.uploads,layer.upload_id,token)
                    if any(x is owned[key] for x in items):raise HTTPException(422,'layers_duplicate_upload')
                    if (key=='music')!=(owned[key]['kind']=='audio'):raise HTTPException(422,'layers_source_type')
                    items.append(owned[key])
        quote = editor_quote(spec, items, preview=preview, comparison=comparison, available=available)
        if admission_only:
            snapshot = capacity.describe()
            accepted = snapshot['admission_available'] and quote['processing_budget_bytes'] <= snapshot['available_processing_bytes']
            return JSONResponse({**snapshot, **quote, 'admission_available': accepted,
                    'reason': None if accepted else snapshot.get('reason') or snapshot.get('limiting_reason'),
                    'reservation_created': False})
        if not preview and quote['output_fit']=='may_exceed':raise HTTPException(413,'web_output_limit')
        def action(job, owner):
            sources = tuple(replace(index(item,job,owner,ref.photo_seconds), id=ref.source_id) for item,ref in zip(items,spec.sources))
            plan = EditPlan(sources,tuple(EditClip(c.source_id,c.start_frame,c.end_frame,c.text) for c in spec.clips),
                            EditOutput(container=spec.container,video_codec=spec.video_codec,audio_codec=spec.audio_codec,
                                       video_bitrate=spec.bitrate_kbps,audio_bitrate=spec.audio_bitrate,width=spec.width,height=spec.height,resize_mode=spec.resize_mode,
                                       include_audio=bool(spec.layers and spec.layers.music) or any(s.has_audio and any(c.source_id==s.id for c in spec.clips) for s in sources)))
            if spec.layers:
                from web.editor_layers import resolve
                plan=replace(plan,layers=resolve(spec.layers,owned,job['folder'],owner,plan.duration()))
                if (plan.output.width or sources[0].width)*(plan.output.height or sources[0].height)>2_073_600:raise ValueError('layers_canvas_limit_1080p')
            if preview:
                w=plan.output.width or sources[0].width;h=plan.output.height or sources[0].height;ratio=min(1,640/max(w,h))
                plan=replace(plan,output=replace(plan.output,container='MP4',video_codec='H.264',audio_codec='AAC',video_bitrate=1200,width=max(2,int(w*ratio)//2*2),height=max(2,int(h*ratio)//2*2)))
            plan.validate()
            calculation = None
            if spec.compression!='none' and not preview:
                calculation = budget(plan.duration(),spec.audio_bitrate if plan.output.include_audio else 0,**({'target_mb':spec.target_mb} if spec.compression=='target' else {'video_kbps':spec.bitrate_kbps}))
                plan = replace(plan,output=replace(plan.output,video_bitrate=calculation['video_kbps']))
                owner.two_pass = spec.compression=='target'
            if comparison:
                from bisect import bisect_right
                first=plan.clips[0];src=plan.source(first.source_id)
                end=min(first.end_frame,bisect_right((*src.pts,src.end_pts),src.boundary(first.start_frame)+5)-1)
                if end<=first.start_frame:raise ValueError('comparison_frame_exceeds_five_seconds')
                plan=replace(plan,clips=(replace(first,end_frame=end),))
                reference=replace(plan,output=replace(plan.output,video_bitrate=20000))
                owner.two_pass=False
                original=owner.render(reference,job['folder'],'reference',lambda p:job.update(progress=p*.45))
                job['reference_path']=state.Path(original['path'])
                owner.two_pass=spec.compression=='target'
            job.update(stage='render',metadata={'duration':plan.duration(),'source_count':len(sources)})
            result = owner.render(plan,job['folder'],'sequence',lambda p:job.update(progress=p,updated=time.time()))
            job['result_path'] = state.Path(result['path'])
            job.update(stage='validated',result={'bytes':result['bytes'],'duration':result['probe']['format']['duration'],
                       'ffmpeg_exit':result['ffmpeg_exit'],'decode_exit':result['decode_exit'],'compression':calculation,
                       'selected_frames':sum(c.end_frame-c.start_frame for c in plan.clips),
                       'resolved_cuts':[c.model_dump(exclude_defaults=True) for c in spec.clips]})
        return launch(token,items,action,None if comparison or preview else ('editor',spec.model_dump()),
                      processing_budget_bytes=quote['processing_budget_bytes'])

    state.render_sequence=render

    @app.get('/api/editor/reference/{jid}')
    def reference(jid: str, request: Request):
        require_editor_available()
        job=state.own(state.jobs,jid,state.session(request))
        if job['state']!='completed' or not job.get('reference_path'):raise HTTPException(409,'comparison_unavailable')
        try: validate_output(job['reference_path'], min(output_limit(),job.get('output_limit_bytes', output_limit())))
        except ValueError: raise HTTPException(413,'output_limit_exceeded') from None
        return FileResponse(job['reference_path'],media_type='video/mp4')

