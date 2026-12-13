"""Bounded, local-only audio exports with normalization before each group concat."""
import json,math,zipfile,re
from pathlib import Path
from audio_processing import ses_filtresi_olustur
from edit_engine import capture,RenderCancelled
from runtime_paths import media_engine
from web.output_policy import SMALL_OUTPUT_BYTES,validate_output
from web.download_groups import groups,archive_name

FORMATS={'MP3':('mp3','libmp3lame','mp3'),'WAV':('wav','pcm_s16le','pcm_s16le'),
         'FLAC':('flac','flac','flac'),'AAC':('m4a','aac','aac')}

def local_probe(path,owner):
    p=capture([media_engine('ffprobe'),'-v','error','-protocol_whitelist','file,pipe',
      '-format_whitelist','mov,matroska,webm,mp3,aac,ogg,wav,flac','-show_streams','-show_format','-of','json',str(path)],owner)
    if owner.cancelled.is_set():raise RenderCancelled()
    if p.returncode:raise ValueError('unsupported_audio_source')
    return json.loads(p.stdout)

def finish_audio(job,owner,source,spec,*,_headroom=1.,_attempt=0,_analysis=None):
    folder=job['folder'];meta=local_probe(source,owner)
    streams=[s for s in meta['streams'] if s.get('codec_type')=='audio']
    if len(streams)!=1:raise ValueError('source_has_no_audio')
    duration=float(meta['format'].get('duration',0))
    if not math.isfinite(duration) or not 0<duration<=600:raise ValueError('download_duration_limit')
    cuts=[c.model_dump() for c in spec.time_cuts] or [{'start_seconds':0,'end_seconds':duration}]
    if any(c['end_seconds']>duration+.000001 for c in cuts):raise ValueError('cut_out_of_range')
    if sum(c['end_seconds']-c['start_seconds'] for c in cuts)>600:raise ValueError('cut_duration_limit')
    ext,encoder,codec=FORMATS[spec.audio_format]
    if spec.audio_format=='WAV':encoder=codec=spec.audio_pcm
    limit=min(getattr(owner,'output_limit_bytes',SMALL_OUTPUT_BYTES),SMALL_OUTPUT_BYTES)
    owner.output_limit_bytes=limit
    if hasattr(owner,'workspace_folder'):owner.workspace_folder=folder
    output_groups=groups(spec,len(cuts));items=[];outputs=[]
    from web.download_audio_analysis import analyze,verify_segments
    if _analysis is None:
        job['stage']='audio-analysis';_analysis=[]
        for i,cut in enumerate(cuts):
            config=spec.time_cuts[i].audio if spec.time_cuts else spec.whole_audio
            _analysis.append(analyze(source,cut['start_seconds'],cut['end_seconds']-cut['start_seconds'],config,owner))
    final_analysis=[]
    for index,(name,indices) in enumerate(output_groups):
        if owner.cancelled.is_set():raise RenderCancelled()
        job.update(stage='render',progress=index/len(output_groups))
        output=folder/f'audio-{index+1:02d}-attempt-{_attempt}.{ext}';filters=[];expected=0
        for n,i in enumerate(indices):
            cut=cuts[i];start,end=cut['start_seconds'],cut['end_seconds'];length=end-start;expected+=length
            f=f'[0:a:0]atrim=start={start:.9f}:end={end:.9f},asetpts=PTS-STARTPTS,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=duration={length:.9f}'
            settings=_analysis[i][0].snapshot()
            if settings['norm']:f+=','+ses_filtresi_olustur(settings,codec='AAC' if codec=='aac' else codec,encoding_headroom_db=_headroom)
            filters.append(f+f',aresample={spec.audio_sample_rate},apad,atrim=duration={length:.9f},asetpts=PTS-STARTPTS[a{n}]')
        filters.append(''.join(f'[a{n}]' for n in range(len(indices)))+f'concat=n={len(indices)}:v=0:a=1[out]')
        # ASVS 1.2.5: fixed executable and argv; all graph parameters are typed numbers.
        cmd=[media_engine('ffmpeg'),'-v','error','-nostdin','-n','-filter_complex_threads','1',
             '-protocol_whitelist','file,pipe','-format_whitelist','mov,matroska,webm,mp3,aac,ogg,wav,flac','-i',str(source),
             '-filter_complex',';'.join(filters),'-map','[out]','-vn','-c:a',encoder,'-ar',str(spec.audio_sample_rate),'-ac','2']
        if spec.audio_format in ('MP3','AAC'):cmd+=['-b:a',str(spec.audio_bitrate)+'k']
        result=capture(cmd+[str(output)],owner)
        (folder/f'audio-{index+1:02d}.stderr.log').write_bytes(result.stderr)
        if owner.cancelled.is_set():raise RenderCancelled()
        if result.returncode:raise ValueError('audio_export_failed')
        validate_output(output,limit);checked=local_probe(output,owner)
        audio=[s for s in checked['streams'] if s.get('codec_type')=='audio']
        if len(checked['streams'])!=1 or len(audio)!=1 or audio[0]['codec_name']!=codec or int(audio[0]['sample_rate'])!=spec.audio_sample_rate or int(audio[0]['channels'])!=2:raise ValueError('audio_stream_validation_failed')
        actual=float(checked['format']['duration'])
        if abs(actual-expected)>.25:raise ValueError('audio_duration_validation_failed')
        decoded=capture([media_engine('ffmpeg'),'-v','error','-xerror','-nostdin','-protocol_whitelist','file,pipe','-i',str(output),'-f','null','-'],owner)
        if owner.cancelled.is_set():raise RenderCancelled()
        if decoded.returncode:raise ValueError('audio_decode_failed')
        segments=[(cuts[i]['end_seconds']-cuts[i]['start_seconds'],*_analysis[i]) for i in indices]
        reports,excess=verify_segments(output,segments,owner)
        (folder/f'audio-{index+1:02d}-attempt-{_attempt}.metrics.json').write_text(json.dumps(reports),encoding='utf-8')
        if excess>0:
            if _attempt>=2:raise ValueError('audio_peak_limit_exceeded')
            return finish_audio(job,owner,source,spec,_headroom=min(12.,_headroom+excess+.25),_attempt=_attempt+1,_analysis=_analysis)
        if codec!='pcm_f32le':
            for report in reports:
                if report and any(report['output'].get(k) is not None and report['output'][k]>0 for k in ('peak_dbfs','true_peak_dbtp')):raise ValueError('audio_peak_limit_exceeded')
        final_analysis.append(reports)
        items.append({'name':name,'bytes':output.stat().st_size,'duration':actual,'audio_codec':codec,'container':spec.audio_format,
                      'sample_rate':int(audio[0]['sample_rate']),'cuts':[cuts[i] for i in indices],'decode_exit':0,'media_kind':'audio'})
        outputs.append((output,name))
    if sum(p.stat().st_size for p,_ in outputs)>limit:raise ValueError('output_limit_exceeded')
    output=outputs[0][0]
    if len(outputs)>1:
        output=folder/'audio-cuts.zip'
        if hasattr(owner,'output_paths'):
            with owner.activity_lock:owner.output_paths.add(output)
        with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_STORED) as z:
            for i,(p,name) in enumerate(outputs):
                if owner.cancelled.is_set():raise RenderCancelled()
                z.write(p,archive_name(i,name,p.suffix))
    validate_output(output,limit)
    if owner.cancelled.is_set():raise RenderCancelled()
    if spec.output_groups and len(outputs)==1:job['source_name']=spec.output_groups[0].name
    job['download_operation']='download'
    job['result_path']=output;job['result']={'bytes':output.stat().st_size,'items':items,'archive':len(outputs)>1,'media_kind':'audio','decode_exit':0,'download_exit':0,'audio_analysis':final_analysis}
