"""Headless hard-cut render with one optional shared final-audio stage."""
from pathlib import Path
import json,os,re,subprocess,threading,time,uuid
from dataclasses import asdict
from fractions import Fraction
from edit_models import EditSource
from runtime_paths import media_engine
from ffmpeg_compat import file_graph_options, log_encoder_failure
from process_guard import adopt
import media_failure

VIDEO={'H.264':('libx264','h264'),'H.265':('libx265','hevc'),'AV1':('libaom-av1','av1'),'VP9':('libvpx-vp9','vp9'),
       'VP8':('libvpx','vp8'),'ProRes HQ':('prores_ks','prores'),'FFV1':('ffv1','ffv1'),'MJPEG':('mjpeg','mjpeg')}
AUDIO={'AAC':('aac','aac'),'Opus':('libopus','opus'),'FLAC':('flac','flac'),'PCM Float 32-bit':('pcm_f32le','pcm_f32le'),'MP3':('libmp3lame','mp3'),
       'Vorbis':('libvorbis','vorbis'),'PCM 16-bit':('pcm_s16le','pcm_s16le'),'ALAC':('alac','alac'),'AC3':('ac3','ac3')}
LOSSLESS_AUDIO={'FLAC','PCM 16-bit','PCM Float 32-bit','ALAC'}
FIXED_QUALITY_VIDEO={'ProRes HQ','FFV1','MJPEG'}
FAST_4K_WIDTH=3000
# Constant quality when no bitrate is chosen (encoder_arguments).
CRF={'H.264':18,'H.265':22,'AV1':32}
SVT_AV1_PRESET=10

_encoder_cache={}
def _encoders():
    """Encoder names of the FFmpeg in use (read once per FFmpeg path)."""
    path=media_engine('ffmpeg')
    if path not in _encoder_cache:
        p=subprocess.run([path,'-hide_banner','-encoders'],capture_output=True,text=True,creationflags=FLAGS)
        if p.returncode:raise RuntimeError(p.stderr)
        _encoder_cache[path]={line.split()[1] for line in p.stdout.splitlines() if re.match(r'^\s*[VAS][A-Z.]{5}\s+',line)}
    return _encoder_cache[path]

def video_encoder(codec):
    """FFmpeg encoder for an output codec. AV1 uses SVT-AV1 when FFmpeg has it.

    libaom-av1 (cpu-used 6) took 292 s for 10 s of 4K60, which made an AV1
    cut from a 4K AV1 download (codec "Auto") the slowest export; SVT-AV1
    preset 10 took 12.9 s at SSIM 0.9935 (libaom 0.9953), both at 8000k.
    The bundled FFmpeg 9.0.2 has libsvtav1; libaom stays the fallback.
    """
    if codec=='AV1':
        try:
            if 'libsvtav1' in _encoders():return 'libsvtav1'
        except (OSError,RuntimeError):pass
    return VIDEO[codec][0]
CONTAINERS={'MP4':('mp4',('H.264','H.265','AV1'),('AAC','MP3','ALAC','AC3')),
            'MKV':('matroska',('H.264','H.265','AV1','VP9','VP8','FFV1','MJPEG'),('AAC','Opus','FLAC','MP3','Vorbis','PCM 16-bit','PCM Float 32-bit','AC3')),
            'MOV':('mov',('H.264','H.265','ProRes HQ','MJPEG'),('AAC','PCM 16-bit','PCM Float 32-bit','ALAC')),
            'WebM':('webm',('VP9','AV1','VP8'),('Opus','Vorbis'))}
FLAGS=0x08000000 if os.name=='nt' else 0

def render_threads(inputs=1):
    """(decoder threads per input, encoder threads, filter threads) for one render.

    Renders were pinned to two threads, a limit kept from the hosted service:
    on a 28-thread desktop a 1080p60 H.264 export ran about six times slower
    than the same FFmpeg left alone. 0 lets FFmpeg use every core. Decoders
    are capped because each one holds a frame per thread in memory and a
    timeline may open many sources. SCS_RENDER_THREADS=<n> restores a fixed
    limit (2 is the old behaviour).
    """
    fixed=os.environ.get('SCS_RENDER_THREADS','').strip()
    if fixed.isdigit() and int(fixed)>0:return int(fixed),int(fixed),1
    cores=os.cpu_count() or 2
    return max(2,min(8,cores//max(1,inputs))),0,0

def audio_bitrates(codec):
    return (0,96,128,192,256,320) if codec=='AC3' else (0,48,96,128,192,256,320)

def video_format(codec):
    return 'yuv422p10le' if codec=='ProRes HQ' else 'yuvj420p' if codec=='MJPEG' else 'yuv420p'

def quality_arguments(codec):
    if codec=='ProRes HQ':return ['-profile:v','3']
    if codec=='FFV1':return ['-level','3','-coder','1','-context','1','-slicecrc','1']
    if codec=='MJPEG':return ['-q:v','3']
    return []

def encoder_arguments(video_codec,bitrate_k=None,width=0):
    """Rate, quality and speed options for one video encoder.

    Shared by edit_engine.render_command and web.direct_transcode so an
    edited export and a converted download get the same kind of file. Not
    included: -c:v, -pix_fmt, threads and the x264/x265 fps hints, which
    depend on the render. width is the output width.

    H.264 at 4K (width >= 3000) uses x264 'veryfast' instead of 'fast'
    (owner's decision, 18 Dec 2026): a 4K60 AV1 download converted to
    H.264 encodes ~1.8x faster (20 s of 4K60: 15.2 s -> 8.6 s) for a small
    quality cost (SSIM 0.9962 -> 0.9946 at crf 18). Other codecs and
    smaller frames keep 'fast'.

    Rate: bitrate_k (kbit/s) when the caller has one; the editor's export
    always does (its own field, default 8000) and keeps it, as does the
    web editor. bitrate_k=None means "no bitrate chosen" (a downloaded
    video converted whole, web.direct_transcode): H.264 gets x264 -crf 18
    and H.265 x265 -crf 22 instead of a fixed 8000k (owner's decision,
    18 Dec 2026). A fixed 8 Mbit/s starved 4K60 (SSIM 0.9938) and wasted
    bits on 1080p; crf 18 measured SSIM 0.9962 at 4K. Other codecs get no
    rate option then (their encoder default). hardware_encoding.apply turns
    -crf into the GPU encoder's constant-quality mode.
    """
    args=[]
    if video_codec not in FIXED_QUALITY_VIDEO and bitrate_k is not None:args+=['-b:v',f'{bitrate_k}k']
    elif bitrate_k is None and video_codec in CRF and (video_codec!='AV1' or video_encoder('AV1')=='libsvtav1'):
        args+=['-crf',str(CRF[video_codec])]
    args+=quality_arguments(video_codec)
    if video_codec in ('H.264','H.265'):
        args+=['-preset','veryfast' if video_codec=='H.264' and (width or 0)>=FAST_4K_WIDTH else 'fast']
    if video_codec=='AV1':
        args+=['-preset',str(SVT_AV1_PRESET)] if video_encoder('AV1')=='libsvtav1' else ['-cpu-used','6','-row-mt','1']
    # VP9 at 4K: cpu-used 8 (10 s of 4K60: 13.9 s -> 9.6 s, SSIM 0.9930 -> 0.9919).
    if video_codec in ('VP9','VP8'):args+=['-deadline','realtime','-cpu-used','8' if video_codec=='VP9' and (width or 0)>=FAST_4K_WIDTH else '5']
    # libvpx-vp9 encodes a frame on one core unless row multithreading is on.
    if video_codec=='VP9':args+=['-row-mt','1']
    return args

def adopt_started(process):
    adopt(process);return process

def capture(command,owner=None):
    p=owner._start(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE) if hasattr(owner,'_start') else adopt_started(subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=FLAGS))
    if hasattr(owner,'register'):owner.register(p)
    try:
        stdout,stderr=p.communicate()
        return subprocess.CompletedProcess(command,p.returncode,stdout,stderr)
    finally:
        if hasattr(owner,'unregister'):owner.unregister(p)

def probe(path,owner=None,count_frames=False):
    if count_frames and callable(getattr(owner, 'probe_with_progress', None)):
        return owner.probe_with_progress(path)
    # A counted probe decodes every frame; ffprobe does that on one thread unless told otherwise.
    p=capture([media_engine('ffprobe'),'-v','error',*(['-threads',str(render_threads()[0]),'-count_frames'] if count_frames else []),'-show_streams','-show_format','-of','json',str(path)],owner)
    if hasattr(owner,'_start') and owner.cancelled.is_set():raise RenderCancelled()
    if p.returncode:raise RuntimeError(p.stderr.decode(errors='replace'))
    return json.loads(p.stdout)

def capabilities():
    encoders=_encoders()
    return {name:{'video':[v for v in videos if video_encoder(v) in encoders],
                  'audio':[a for a in audios if AUDIO[a][0] in encoders]}
            for name,(_,videos,audios) in CONTAINERS.items()}

def source_from_index(index,source_id):
    """Combine existing exact index with actual final-frame duration and audio metadata."""
    if not index.index_done.is_set() or index.index_error:raise ValueError('Exact index is not complete')
    metadata=probe(index.path,index)
    base=[media_engine('ffprobe'),'-v','error','-select_streams','v:0',
          '-show_frames','-show_entries','frame=best_effort_timestamp_time,duration_time,pkt_duration_time','-of','json',str(index.path)]
    attempts=[];last={};duration=0
    # Some Matroska cue tables make an explicit seek to zero return no frames.
    # Tail seeking is an optimization only, never evidence of exact end identity.
    commands=[base]
    if index.timestamps[-1]>10:commands.insert(0,base[:-1]+['-read_intervals',f'{index.timestamps[-1]-10}%',base[-1]])
    for cmd in commands:
        p=capture(cmd,index)
        frames=json.loads(p.stdout).get('frames',[]) if p.returncode==0 else []
        last=frames[-1] if frames else {};duration=float(last.get('duration_time') or last.get('pkt_duration_time') or 0)
        attempts.append({'command':cmd,'exit':p.returncode,'stderr':p.stderr.decode(errors='replace'),'probe_last':last})
        if duration>0 and abs(float(last.get('best_effort_timestamp_time',-1))-index.timestamps[-1])<=.00001:break
    index.logs.mkdir(parents=True,exist_ok=True)
    (index.logs/(uuid.uuid4().hex+'-edit-boundary.json')).write_text(json.dumps({'attempts':attempts,'index_last':index.timestamps[-1]},ensure_ascii=False,indent=2),encoding='utf-8')
    if duration<=0 or abs(float(last.get('best_effort_timestamp_time',-1))-index.timestamps[-1])>.00001:
        raise ValueError('Final frame duration could not be verified')
    stat=index.path.stat();stream=index.stream
    from media_validation import plain_geometry
    if not plain_geometry(stream):
        raise ValueError('Edit currently requires square pixels and no rotation metadata')
    return EditSource(source_id,str(index.path),tuple(index.timestamps),index.timestamps[-1]+duration,
                      stream['width'],stream['height'],any(s.get('codec_type')=='audio' for s in metadata['streams']),
                      stream.get('codec_name',''),stream.get('avg_frame_rate',''),stat.st_size,stat.st_mtime_ns)

SEEK_MARGIN=2.0     # seconds decoded before a cut that starts with an input seek
SEEK_MIN=5.0        # cuts starting earlier than this decode from the start, as before

def seek_positions(plan,used):
    """{source id: -ss seconds} for sources whose one cut starts late in the file.

    trim=start_frame decodes a source from its first frame: a cut at 9:00 of
    a 10-minute 4K60 file decoded nine minutes first. A source used by
    exactly one clip instead gets an input -ss (FFmpeg jumps to the keyframe
    before it), SEEK_MARGIN seconds before the cut, and time_trim() selects
    the same frames by their indexed timestamps. -copyts keeps the original
    timestamps, so the audio atrim is unchanged. Sources cut several times
    keep the old path (one input per source, frame-count trim).
    """
    found={}
    for source in used:
        clips=[c for c in plan.clips if c.source_id==source.id]
        if len(clips)!=1 or not source.pts:continue
        offset=source.pts[clips[0].start_frame]-source.pts[0]
        if offset>=SEEK_MIN:found[source.id]=offset-SEEK_MARGIN
    return found

def time_trim(source,clip):
    """Time-based trim selecting frames start_frame..end_frame-1 of the index.

    Each edge sits half a frame interval before the boundary frame's
    timestamp, so the same frames are kept as with trim=start_frame/end_frame.
    """
    pts=source.pts
    def edge(index):
        if index>=len(pts):return source.end_pts+1.0
        before=pts[index-1] if index else pts[index]-(pts[1]-pts[0] if len(pts)>1 else .04)
        return (before+pts[index])/2
    return f'trim=start={edge(clip.start_frame):.6f}:end={edge(clip.end_frame):.6f}'

def render_command(plan,destination,*,encoding_headroom_db=1.0,layer_duration_limit=None):
    plan.validate(layer_duration_limit=layer_duration_limit);out=plan.output
    _,videos,audios=CONTAINERS[out.container]
    if out.video_codec not in videos or out.audio_codec not in audios:raise ValueError('Unsupported container/codec combination')
    available=capabilities()[out.container]
    if out.video_codec not in available['video'] or out.audio_codec not in available['audio']:raise ValueError('Requested encoder is not installed')
    if out.audio_codec not in LOSSLESS_AUDIO and out.audio_bitrate not in audio_bitrates(out.audio_codec):raise ValueError('Unsupported codec bitrate')
    first=plan.sources[0]
    width=out.width or first.width+(first.width%2);height=out.height or first.height+(first.height%2)
    used=[s for s in plan.sources if any(c.source_id==s.id for c in plan.clips)]
    nominal_rate=max((Fraction(s.fps_label) for s in used if s.fps_label and s.fps_label!='0/0'),default=Fraction(30))
    from edit_cadence import rate,expected_frames
    project_rate=rate(out.frame_rate)
    if project_rate:nominal_rate=project_rate
    decode_threads,encode_threads,filter_threads=render_threads(len(used)+(sum(1 for _,item in plan.layers.items() if item) if plan.layers else 0))
    command=[media_engine('ffmpeg'),'-hide_banner','-nostdin','-n','-copyts','-filter_complex_threads',str(filter_threads)]
    seek=seek_positions(plan,used)
    for source in used:
        command+=['-threads',str(decode_threads),'-noautorotate']
        if source.id in seek:command+=['-ss',f'{seek[source.id]:.6f}']
        command+=['-i',source.path]
    captions={};caption_inputs={}
    for i,clip in enumerate(plan.clips):
        if clip.text:
            if clip.text in caption_inputs:
                captions[i]=caption_inputs[clip.text];continue
            from clip_text import caption_image
            asset=Path(destination).with_name(Path(destination).name+f'.caption-{i}.png')
            caption_image(clip.text,width,height,asset)
            captions[i]=len(used)+len(caption_inputs)
            caption_inputs[clip.text]=captions[i]
            command+=['-i',str(asset)]
    layer_indices={}
    if plan.layers:
        from edit_layers import inputs
        layer_indices=inputs(plan.layers,command,len(used)+len(caption_inputs),threads=decode_threads)
    from media_resize import video_resize_filter
    geometry=video_resize_filter(width,height,out.resize_mode)
    filters=[];ends=[]
    for i,clip in enumerate(plan.clips):
        source=plan.source(clip.source_id);n=used.index(source)
        start=source.boundary(clip.start_frame);end=source.boundary(clip.end_frame);duration=end-start
        cut=time_trim(source,clip) if source.id in seek else f'trim=start_frame={clip.start_frame}:end_frame={clip.end_frame}'
        filters.append(f'[{n}:v:0]{cut},setpts=PTS-STARTPTS,{geometry},format={video_format(out.video_codec)}[v{i}]')
        if i in captions:
            filters[-1]=filters[-1].replace(f'[v{i}]',f'[base{i}]')
            filters.append(f'[base{i}][{captions[i]}:v:0]overlay=eof_action=repeat:shortest=0:format=auto,format={video_format(out.video_codec)}[v{i}]')
        if not out.include_audio:
            ends.append(f'[v{i}]')
            continue
        if source.has_audio and not clip.audio_muted:
            filters.append(f'[{n}:a:0]atrim=start={start:.9f}:end={end:.9f},asetpts=PTS-{start:.9f}/TB,aresample=48000:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=duration={duration:.9f}[a{i}]')
        else:filters.append(f'anullsrc=r=48000:cl=stereo,atrim=duration={duration:.9f}[a{i}]')
        if clip.audio_settings is not None and clip.audio_settings.snapshot()['norm']:
            from audio_processing import ses_filtresi_olustur
            # Normalize each trimmed segment before concat, never the whole sequence.
            filters[-1]=filters[-1].removesuffix(f'[a{i}]')+','+ses_filtresi_olustur(
                clip.audio_settings.snapshot(),codec=out.audio_codec,encoding_headroom_db=encoding_headroom_db
            )+f',aresample=48000,apad,atrim=duration={duration:.9f},asetpts=PTS-STARTPTS[a{i}]'
        ends.append(f'[v{i}][a{i}]')
    from audio_processing import ses_filtresi_olustur
    audio_settings=out.audio_settings.snapshot()
    audio_output='aconcat' if audio_settings['norm'] else 'aout'
    video_output='vbase' if plan.layers else 'vout'
    concat_audio='abase' if plan.layers else audio_output
    filters.append(''.join(ends)+(f'concat=n={len(plan.clips)}:v=1:a=1[{video_output}][{concat_audio}]' if out.include_audio else f'concat=n={len(plan.clips)}:v=1:a=0[{video_output}]'))
    if plan.layers:
        from edit_layers import filters as layer_filters
        filters+=layer_filters(plan.layers,layer_indices,width,height,plan.duration(),out.include_audio,video_format(out.video_codec))
        if out.include_audio:filters.append(f'[alayer]anull[{audio_output}]')
    if audio_settings['norm'] and out.include_audio:
        filters.append('[aconcat]'+ses_filtresi_olustur(audio_settings,codec=out.audio_codec,encoding_headroom_db=encoding_headroom_db)+'[aout]')
    if project_rate:
        filters=[f.replace('[vout]','[cadence_input]') for f in filters]
        filters.append(f'[cadence_input]fps=fps={project_rate.numerator}/{project_rate.denominator}:start_time=0:round=near,tpad=stop_mode=clone:stop_duration=1,trim=end_frame={expected_frames(plan)},setpts=N/({project_rate.numerator}/{project_rate.denominator}*TB)[vout]')
    command+=['-filter_complex',';'.join(filters),'-map','[vout]',*(['-map','[aout]'] if out.include_audio else ['-an']),
              '-c:v',video_encoder(out.video_codec),'-threads',str(encode_threads),
              '-enc_time_base:v','filter','-fps_mode','passthrough','-pix_fmt',video_format(out.video_codec)]
    command+=encoder_arguments(out.video_codec,out.video_bitrate,width)
    if out.video_codec=='H.264':command+=['-x264-params',f'fps={nominal_rate.numerator}/{nominal_rate.denominator}:force-cfr=0']
    if out.video_codec=='H.265':command+=['-x265-params',f'fps={nominal_rate.numerator}/{nominal_rate.denominator}']
    command+=['-c:a',AUDIO[out.audio_codec][0]]
    if audio_settings['norm']:command+=['-ar','48000']
    if out.audio_codec not in LOSSLESS_AUDIO and out.audio_bitrate:command+=['-b:a',str(out.audio_bitrate)+'k']
    if out.container in ('MP4','MOV'):command+=['-movflags','+faststart']
    command+=['-progress','pipe:1','-nostats','-f',CONTAINERS[out.container][0],str(destination)]
    try:
        import hardware_encoding
        return hardware_encoding.apply(command,out.video_codec)
    except Exception:
        return command

class RenderCancelled(Exception):pass

class EditRenderer:
    # Neither native nor web rendering imposes an arbitrary duration ceiling.
    # Their disk/output/resource checks remain separate from timeline validity.
    layer_duration_limit=None
    local_capacity_checks=True
    def __init__(self):
        self.cancelled=threading.Event();self.lock=threading.Lock();self.process=None
    def cancel(self):
        self.cancelled.set()
        with self.lock:
            if self.process and self.process.poll() is None:
                try:self.process.terminate()
                except OSError:pass
    def _start(self,command,**kwargs):
        with self.lock:
            if self.cancelled.is_set():raise RenderCancelled()
            self.process=subprocess.Popen(command,creationflags=FLAGS,**kwargs);adopt(self.process)
            return self.process
    def render(self,plan,folder,name='edit',progress=lambda value:None,*,_headroom=1.0,_protection_attempt=0):
        folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
        token=uuid.uuid4().hex;logs=folder/'edit-logs';logs.mkdir(exist_ok=True)
        partial=folder/('.'+token+'.partial');graph_file=folder/('.'+token+'.filters');reserved=None
        report={'plan':asdict(plan),'status':'RUNNING','started':time.time()}
        for clip in report['plan']['clips']:
            if clip.get('text'):clip['text']='[caption omitted]'
        try:
            command=render_command(plan,partial,encoding_headroom_db=_headroom,layer_duration_limit=self.layer_duration_limit)
            if self.local_capacity_checks:
                from native_render_capacity import check_output_capacity
                check_output_capacity(plan,folder,estimate=True)
            # Avoid Windows' command-line size limit for long multi-clip plans.
            graph_pos=command.index('-filter_complex');report['filter_graph']=command[graph_pos+1]
            graph_file.write_text(report['filter_graph'],encoding='utf-8')
            graph_option,time_base=file_graph_options(command[0])
            command[graph_pos:graph_pos+2]=[graph_option,str(graph_file)]
            command[command.index('-enc_time_base:v')+1]=time_base
            report['ffmpeg_compat']={'graph_option':graph_option,'encoder_time_base':time_base}
            report['command']=command
            with (logs/(token+'.stderr.log')).open('wb') as stderr:
                process=self._start(command,stdout=subprocess.PIPE,stderr=stderr)
                for raw in process.stdout:
                    if self.local_capacity_checks:check_output_capacity(plan,folder)
                    key,_,value=raw.decode(errors='replace').strip().partition('=')
                    if key=='frame':
                        try:progress(min(.97,max(0,int(value)/sum(c.end_frame-c.start_frame for c in plan.clips))))
                        except ValueError:pass
                code=process.wait();process.stdout.close();report['ffmpeg_exit']=code
            if self.cancelled.is_set():raise RenderCancelled()
            if code:
                import hardware_encoding
                gpu=hardware_encoding.encoder_in(command)
                if gpu:
                    # GPU encoder failed (driver, memory, unsupported size):
                    # once more on the CPU; the encoder stays off this session.
                    hardware_encoding.mark_broken(gpu)
                    if partial.exists():partial.unlink()
                    report.update(status='RETRY',gpu_encoder_failed=gpu)
                    retried=self.render(plan,folder,name,progress,_headroom=_headroom,_protection_attempt=_protection_attempt)
                    retried['gpu_fallback']=gpu
                    return retried
                report['failure_category']=log_encoder_failure(logs/(token+'.stderr.log'),code)
                friendly=media_failure.user_message(report['failure_category'],logs/(token+'.stderr.log'))
                if friendly:
                    from localization import tr
                    raise RuntimeError(tr(friendly))
                raise RuntimeError(f'Encoder failed ({code}); see {logs/(token+".stderr.log")}')
            # One full decode both validates the output and counts its frames.
            # (It used to be decoded twice: ffprobe -count_frames, then FFmpeg.)
            # An owner with its own counted pass (probe_with_progress) keeps it.
            own_count=callable(getattr(self,'probe_with_progress',None))
            metadata=probe(partial,self,count_frames=own_count);report['probe']=metadata
            names=metadata['format']['format_name'].split(',')
            if not any(n in names for n in {'MP4':('mp4','mov'),'MOV':('mov',),'MKV':('matroska',),'WebM':('webm',)}[plan.output.container]):raise RuntimeError('Output container does not match the edit plan')
            streams=metadata['streams'];v=next(s for s in streams if s['codec_type']=='video');a=next((s for s in streams if s['codec_type']=='audio'),None)
            from edit_cadence import rate,expected_frames
            from media_validation import decode_media
            decoded=decode_media(partial,self,log_prefix=logs/token,count_frames=not own_count)
            (logs/(token+'.decode.stderr.log')).write_bytes(decoded.stderr)
            code=decoded.returncode;report['decode_exit']=code
            if self.cancelled.is_set():raise RenderCancelled()
            if code:raise RuntimeError('Output full decode failed')
            if not own_count:v['nb_read_frames']=str(decoded.frames)
            if rate(plan.output.frame_rate) and abs(float(Fraction(v['avg_frame_rate']))-float(rate(plan.output.frame_rate)))>.001:raise RuntimeError('Output FPS does not match the edit plan')
            if int(v.get('nb_read_frames',0))!=expected_frames(plan):raise RuntimeError('Output decoded frame count does not match the edit plan')
            if abs(float(metadata['format']['duration'])-plan.duration())>max(.15,1/float(rate(plan.output.frame_rate)) if rate(plan.output.frame_rate) else .15):raise RuntimeError('Output duration does not match the edit plan')
            if v['codec_name']!=VIDEO[plan.output.video_codec][1] or (plan.output.include_audio and (a is None or a['codec_name']!=AUDIO[plan.output.audio_codec][1])) or (not plan.output.include_audio and a is not None):raise RuntimeError('Output codecs do not match the edit plan')
            clip_audio=[c.audio_settings for c in plan.clips]
            protected=plan.output.audio_settings.limiter or bool(clip_audio and all(s and s.enabled and s.limiter for s in clip_audio))
            protected_ceiling=(plan.output.audio_settings.peak_ceiling if plan.output.audio_settings.peak_ceiling is not None else -1.) if plan.output.audio_settings.limiter else max((s.peak_ceiling if s.peak_ceiling is not None else -1. for s in clip_audio if s and s.enabled and s.limiter),default=-1.)
            if (plan.output.audio_settings.enabled or any(s and s.enabled for s in clip_audio)) and plan.output.include_audio:
                measurement_command=[media_engine('ffmpeg'),'-hide_banner','-nostdin','-i',str(partial),'-vn',
                                     '-af','astats=metadata=0:reset=0,ebur128=peak=true','-c:a','pcm_f32le','-f','null','-']
                measured=capture(measurement_command,self)
                (logs/(token+'.audio.stderr.log')).write_bytes(measured.stderr)
                if self.cancelled.is_set():raise RenderCancelled()
                report['audio_measurement_exit']=measured.returncode
                if measured.returncode:raise RuntimeError('Final audio measurement failed')
                text=measured.stderr.decode(errors='replace');overall=text.rsplit('Overall',1)[-1]
                def metric(pattern,source):
                    found=re.findall(pattern,source);return float(found[-1]) if found else None
                report['audio_metrics']={'rms_dbfs':metric(r'RMS level dB:\s*([-+0-9.inf]+)',overall),
                    'peak_dbfs':metric(r'Peak level dB:\s*([-+0-9.inf]+)',overall),
                    'true_peak_dbtp':metric(r'Peak:\s*([-+0-9.inf]+) dBFS',text),
                    'lufs':metric(r'I:\s*([-+0-9.inf]+) LUFS',text)}
                peaks=[report['audio_metrics'][k] for k in ('peak_dbfs','true_peak_dbtp') if report['audio_metrics'][k] is not None]
                report['warnings']=[]
                if protected and plan.output.audio_codec=='AAC':
                    report['limiter_encoding_headroom_db']=_headroom
                    report['limiter_final_sample_peak_ceiling_dbfs']=protected_ceiling
                    report['protection_attempt']=_protection_attempt
                    # A fixed ceiling cannot guarantee AAC decoded peaks. Retry
                    # at most twice from the ORIGINAL plan, never decoded AAC.
                    if peaks and max(peaks)>protected_ceiling and _protection_attempt<2:
                        rejected=logs/(token+'.rejected.mov')
                        os.replace(partial,rejected)
                        report.update(status='RETRY',rejected_output=str(rejected))
                        next_headroom=min(12.,_headroom+max(peaks)-protected_ceiling+.25)
                        corrected=self.render(plan,folder,name,progress,_headroom=next_headroom,
                                              _protection_attempt=_protection_attempt+1)
                        corrected.setdefault('protection_attempts',[]).insert(0,{
                            'headroom_db':_headroom,'metrics':report['audio_metrics'],
                            'rejected_output':str(rejected)})
                        return corrected
                from audio_protection import require_ceiling
                # Failed protection must not publish after the bounded retries.
                if protected:
                    require_ceiling(report['audio_metrics'], protected_ceiling)
                elif plan.output.audio_codec != 'PCM Float 32-bit':
                    require_ceiling(report['audio_metrics'])
                if peaks and max(peaks)>0:
                    report['warnings'].append('Ses 0 dBFS sınırını aşıyor; oynatma veya kodlama sırasında clipping oluşabilir. Seçilen gain azaltılmadı.')
                elif plan.output.audio_settings.limiter and peaks and max(peaks)>-.95:
                    report['warnings'].append('Limiter koruma hedefine ulaşılamadı; kodlama sonrası peak sınırı aşıyor. Ölçümler iş günlüğünde.')
                elif plan.output.audio_settings.mode=='Gain dB' and float(plan.output.audio_settings.gain)>0 and not plan.output.audio_settings.limiter:
                    report['warnings'].append('Pozitif gain korumasız uygulandı. Çıktı peak ölçümü tek başına kodlama öncesi clipping olmadığını kanıtlamaz.')
            safe=re.sub(r'[\x00-\x1f\\/*?:"<>|,]','',name).strip().rstrip('.')[:80] or 'edit'
            if re.fullmatch(r'(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])',safe.split('.')[0]):safe='_'+safe
            from output_naming import output_name
            safe=output_name(safe,width=v['width'],height=v['height'],duration=plan.duration(),
                             codec=plan.output.video_codec,audio=plan.output.audio_settings.snapshot() if plan.output.include_audio else None)
            suffix={'MP4':'mp4','MKV':'mkv','MOV':'mov','WebM':'webm'}[plan.output.container]
            count=0
            while True:
                target=folder/(safe+(f'_{count}' if count else '')+'.'+suffix)
                try:
                    with target.open('xb'):pass
                    reserved=target;reserved_identity=(target.stat().st_dev,target.stat().st_ino);break
                except FileExistsError:count+=1
            try:
                from media_publication import publish_reserved
                publish_reserved(partial,target,self.cancelled,report)
            except PermissionError:
                from file_diagnostics import locking_processes
                try: report['publication_locks']=locking_processes([partial,target])
                except Exception as diagnostic_error: report['publication_locks']={'error':repr(diagnostic_error)}
                report['publication_paths']={'partial':str(partial),'target':str(target)}
                raise
            reserved=None
            report.update(status='WARNING' if report.get('warnings') else 'PASS',path=str(target),bytes=target.stat().st_size)
            progress(1);return report
        except RenderCancelled:
            report['status']='CANCELLED';raise
        except Exception as exc:
            report.update(status='FAIL',error=str(exc));raise
        finally:
            with self.lock:
                if self.process and self.process.poll() is None:self.process.kill();self.process.wait()
                if self.process and self.process.stdout and not self.process.stdout.closed:self.process.stdout.close()
            if partial.exists():partial.unlink()
            if graph_file.exists():graph_file.unlink()
            for caption in folder.glob(partial.name+'.caption-*.png'):caption.unlink(missing_ok=True)
            if reserved and reserved.exists():
                current=reserved.stat()
                if current.st_size==0 and (current.st_dev,current.st_ino)==reserved_identity:reserved.unlink()
            report['seconds']=time.time()-report['started']
            (logs/(token+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')

