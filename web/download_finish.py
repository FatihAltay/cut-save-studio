"""Local-only download finishing; precise edits reuse the shared renderer."""
import json,time,zipfile,hashlib
from bisect import bisect_left
from pathlib import Path
from fractions import Fraction
from edit_engine import VIDEO,AUDIO,CONTAINERS,probe,capture,RenderCancelled
from edit_models import EditClip,EditPlan,EditOutput
from runtime_paths import media_engine
from web.media import inspect,exact_source,decode_download
from web.download_quality import resolution,locked,catalog,owner_premium

def archive_cuts(output, outputs, owner, names=None):
    """Distinct cut IDs inside an exclusively created archive; no display counters."""
    with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_STORED) as archive:
        for i,(file,_) in enumerate(outputs):
            if owner.cancelled.is_set():raise RenderCancelled()
            from web.download_groups import archive_name
            archive.write(file,archive_name(i,names[i],file.suffix) if names else f'cut-{i+1:02d}'+file.suffix)

def summary(metadata,path):
    v=next(s for s in metadata['streams'] if s['codec_type']=='video');a=next((s for s in metadata['streams'] if s['codec_type']=='audio'),None)
    return {'bytes':path.stat().st_size,'duration':float(metadata['format']['duration']),'width':v['width'],'height':v['height'],'resolution':resolution(v['width'],v['height']),'fps':float(Fraction(v.get('avg_frame_rate') or '0/1')),'video_codec':v['codec_name'],'audio_codec':a['codec_name'] if a else None,'container':path.suffix[1:].upper(),'frames':int(v.get('nb_read_frames') or 0),'decode_exit':0}

def finish(job,owner,path,spec):
    started=time.perf_counter()
    verified_outputs={}
    # One entry per owned worker, never global/account-shared. Hash contents,
    # not just pathname/mtime: uncertain identity always uses the safe path.
    stat=path.stat()
    if getattr(owner,'quick_verify',False):
        # Desktop: the file identity cache re-reads any changed file.
        from file_hash_cache import sha256
        digest=sha256(path)
    else:
        with path.open('rb') as stream:
            digest=hashlib.file_digest(stream,'sha256').hexdigest()
    if owner.cancelled.is_set():raise RenderCancelled()
    after=path.stat()
    if (stat.st_size,stat.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('download_source_changed')
    identity=(str(path.resolve()),digest,stat.st_size,stat.st_mtime_ns,'v:0','best_effort_timestamp_time')
    cached=getattr(owner,'_download_exact_cache',None)
    hit=bool(cached and cached['identity']==identity)
    if not hit:
        cached={'identity':identity,'metadata':inspect(path,owner,max_pixels=7680*4320),'source':None}
        owner._download_exact_cache=cached
    metadata=cached['metadata']
    timings={'source_validation_metadata':time.perf_counter()-started,'metadata_cache_hit':hit}
    r=resolution(metadata['width'],metadata['height'])
    if r is None:raise ValueError('invalid_download_selection')
    premium=owner_premium(owner)
    if locked(r,premium):raise ValueError('download_8k_locked')
    if spec.resolution and r!=spec.resolution:raise ValueError('download_source_changed')
    # yt-dlp can round 30000/1001 to 30. Selection is tied to the verified
    # format ID; preserve actual PTS and report probed FPS, never resample.
    if any(c.end_seconds>metadata['duration']+1e-6 for c in spec.time_cuts):raise ValueError('cut_out_of_range')
    caps=catalog({})['containers'];container=spec.container
    if container=='Auto':container={'.webm':'WebM','.mp4':'MP4','.mov':'MOV','.mkv':'MKV'}.get(path.suffix.lower(),'MKV')
    available=caps[container]
    def codec(requested,kind,actual,mapping):
        return requested if requested!='Auto' else next((n for n in available[kind] if mapping[n][1]==actual),available[kind][0])
    vc=codec(spec.video_codec,'video',metadata['video_codec'],VIDEO);ac=codec(spec.audio_codec,'audio',metadata['audio_codec'],AUDIO)
    # Desktop: an AV1 source (4K) with the codec on Auto becomes a codec this
    # computer can play when it cannot play AV1 (H.264 in MP4/MOV/MKV, VP9 in WebM).
    playable_codec=None
    if spec.video_codec=='Auto' and metadata['video_codec']=='av1' and getattr(owner,'quick_verify',False):
        from web.download_api import av1_playable
        if not av1_playable():
            playable_codec=next((n for n in available['video'] if VIDEO[n][1]!='av1'),None)
            if playable_codec:vc=playable_codec
    compatible=metadata['video_codec'] in [VIDEO[n][1] for n in CONTAINERS[container][1]] and (not metadata['has_audio'] or metadata['audio_codec'] in [AUDIO[n][1] for n in CONTAINERS[container][2]])
    whole_audio=getattr(spec,'whole_audio',None)
    if not playable_codec and not spec.time_cuts and not (whole_audio and whole_audio.enabled) and spec.video_codec==spec.audio_codec=='Auto' and (spec.container=='Auto' or compatible):
        output=path
        if spec.container!='Auto':
            output=job['folder']/('result.'+container.lower())
            cmd=[media_engine('ffmpeg'),'-v','error','-nostdin','-n','-protocol_whitelist','file,pipe','-i',str(path),'-map','0:v:0','-map','0:a:0?','-c','copy','-f',CONTAINERS[container][0],str(output)]
            remux=capture(cmd,owner);(job['folder']/'output-remux.stderr.log').write_bytes(remux.stderr)
            if owner.cancelled.is_set():raise RenderCancelled()
            if remux.returncode:raise ValueError('download_remux_failed')
        method='copy' if output==path else 'remux'
        resolved=[]
        outputs=[(output,[])];expected=None
    elif getattr(owner,'quick_verify',False) and not spec.time_cuts and not (whole_audio and whole_audio.enabled):
        # Desktop whole-video conversion (e.g. 4K AV1 -> H.264): one FFmpeg pass,
        # no frame index (that alone took 6-8 min for 10-minute 4K60).
        from web.direct_transcode import transcode
        job.update(stage='render',progress=0.0);t=time.perf_counter()
        output=transcode(path,job['folder'],container,vc,ac,metadata,owner,lambda p:job.update(progress=p,updated=time.time()))
        timings['render']=time.perf_counter()-t
        method='transcode';resolved=[]
        outputs=[(output,[])];expected=None
    else:
        job.update(stage='exact-index');t=time.perf_counter()
        timings['index_cache_hit']=cached['source'] is not None
        if cached['source'] is None:cached['source']=exact_source(path,owner,metadata)
        source=cached['source'];timings['exact_index']=time.perf_counter()-t
        boundaries=tuple(t-source.pts[0] for t in source.pts)+(source.end_pts-source.pts[0],)
        clips=tuple(EditClip(source.id,bisect_left(boundaries,c.start_seconds),min(len(source.pts),bisect_left(boundaries,c.end_seconds)),audio_settings=c.audio.settings() if getattr(c,'audio',None) else None) for c in spec.time_cuts) if spec.time_cuts else (EditClip(source.id,0,len(source.pts)),)
        if any(c.start_frame>=c.end_frame for c in clips):raise ValueError('cut_has_no_frames')
        from dataclasses import replace
        from web.download_audio_analysis import analyze,verify_segments
        analysis=[];analyzed=[]
        for n,clip in enumerate(clips):
            config=getattr(spec.time_cuts[n],'audio',None) if spec.time_cuts else whole_audio
            if source.has_audio and config and config.enabled:
                job['stage']='audio-analysis'
                settings,report=analyze(path,source.boundary(clip.start_frame),source.boundary(clip.end_frame)-source.boundary(clip.start_frame),config,owner)
                clip=replace(clip,audio_settings=settings)
            else:report=None
            analyzed.append(clip);analysis.append(report)
        clips=tuple(analyzed)
        from web.download_groups import groups as output_groups
        group_specs=output_groups(spec,len(clips))
        groups=[tuple(clips[n] for n in indices) for _,indices in group_specs]
        outputs=[];expected=sum(c.end_frame-c.start_frame for c in clips)
        job['stage']='render'
        t=time.perf_counter()
        for i,group in enumerate(groups):
            plan=EditPlan((source,),tuple(group),EditOutput(container=container,video_codec=vc,audio_codec=ac,include_audio=source.has_audio))
            plan.validate()
            segments=[(source.boundary(clips[n].end_frame)-source.boundary(clips[n].start_frame),clips[n].audio_settings,analysis[n]) for n in group_specs[i][1]]
            headroom=1.;audio_reports=[]
            for attempt in range(3):
                result=owner.render(plan,job['folder'],group_specs[i][0],lambda p:job.update(progress=(i+p)/len(groups),updated=time.time()),**({'_headroom':headroom} if attempt else {}))
                audio_reports,excess=verify_segments(Path(result['path']),segments,owner)
                if excess<=0:break
                if attempt==2:raise ValueError('audio_peak_limit_exceeded')
                headroom=min(12.,headroom+excess+.25)
            job.setdefault('audio_analysis',[]).append(audio_reports)
            if result.get('ffmpeg_exit')!=0 or result.get('decode_exit')!=0 or not isinstance(result.get('probe'),dict):
                raise ValueError('download_decode_failed')
            verified_outputs[Path(result['path'])]=result['probe']
            def cut_summary(c):
                return {'start_seconds':c.start_seconds,'end_seconds':c.end_seconds,**({'audio':c.audio.model_dump()} if getattr(c,'audio',None) else {})}
            outputs.append((Path(result['path']),[cut_summary(spec.time_cuts[n]) for n in group_specs[i][1]] if spec.time_cuts else []))
        timings['render']=time.perf_counter()-t
        resolved=[{'start_frame':c.start_frame,'end_frame':c.end_frame,'start_seconds':boundaries[c.start_frame],'end_seconds':boundaries[c.end_frame]} for c in clips]
        method='encode'
    items=[];t=time.perf_counter()
    for output,cuts in outputs:
        if owner.cancelled.is_set():raise RenderCancelled()
        if hasattr(owner,'output_limit_bytes'):
            from web.output_policy import validate_output
            validate_output(output,owner.output_limit_bytes)
        if output in verified_outputs:
            # The shared renderer already counted frames and fully decoded this
            # newly published output. Reuse only this invocation's verified data.
            meta=verified_outputs[output]
        elif method in ('copy','remux','transcode') and getattr(owner,'quick_verify',False):
            # Desktop stream copy: same packets as the probed source; a container
            # probe is enough (no frame count is expected on this path).
            meta=probe(output,owner)
        else:
            meta=probe(output,owner,count_frames=True)
            decoded=decode_download(output,owner)
            (job['folder']/(output.stem+'-verified.stderr.log')).write_bytes(decoded.stderr)
            if decoded.returncode:raise ValueError('download_decode_failed')
        if owner.cancelled.is_set():raise RenderCancelled()
        item=summary(meta,output);item.update(cuts=cuts,method=method,name=output.name)
        if spec.video_codec!='Auto' and item['video_codec']!=VIDEO[spec.video_codec][1]:raise ValueError('download_codec_mismatch')
        if metadata['has_audio'] and spec.audio_codec!='Auto' and item['audio_codec']!=AUDIO[spec.audio_codec][1]:raise ValueError('download_codec_mismatch')
        items.append(item)
    if expected is not None and sum(i['frames'] for i in items)!=expected:raise ValueError('download_frame_mismatch')
    timings['output_validation']=time.perf_counter()-t
    job['timings']=timings
    output=outputs[0][0]
    if len(outputs)>1:
        if hasattr(owner,'output_limit_bytes') and sum(file.stat().st_size for file,_ in outputs)>owner.output_limit_bytes:
            raise ValueError('output_limit_exceeded')
        output=job['folder']/'cuts.zip'
        if hasattr(owner,'output_paths'):
            with owner.activity_lock:owner.output_paths.add(output)
        archive_cuts(output,outputs,owner,[name for name,_ in group_specs] if getattr(spec,'output_groups',[]) else None)
    if hasattr(owner,'output_limit_bytes'):
        from web.output_policy import validate_output
        validate_output(output,owner.output_limit_bytes)
    if locked(r,owner_premium(owner)):raise ValueError('download_8k_locked')
    if getattr(spec,'output_groups',[]) and len(outputs)==1:
        job['source_name']=spec.output_groups[0].name;job['download_operation']='download'
    job['result_path']=output;job['result']={'bytes':output.stat().st_size,'items':items,'decode_exit':0,'method':method,'archive':len(outputs)>1,'download_exit':0,'resolved_cuts':resolved}
    if job.get('audio_analysis'):job['result']['audio_analysis']=job['audio_analysis']
