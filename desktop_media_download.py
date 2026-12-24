"""Public audio/artwork jobs through the existing isolated, cookie-free worker."""
import json, tempfile, threading
from pathlib import Path
from desktop_url_download import DesktopRenderer, public_url
from web.download_lazy import action
from edit_engine import capture
from runtime_paths import media_engine

AUDIO={'MP3':('mp3','libmp3lame'),'WAV':('wav','pcm_s16le'),'FLAC':('flac','flac'),'AAC':('m4a','aac')}

def export_audio_groups(source,destination,format,groups,owner,options=None):
    """Accurate audio-only intervals; one output per existing output group."""
    import math
    from edit_engine import probe
    from desktop_url_session import publish
    ext,codec=AUDIO[format]
    options=options or {}
    allowed={'MP3':{'libmp3lame'},'WAV':{'pcm_s16le','pcm_s24le','pcm_f32le'},'FLAC':{'flac'},'AAC':{'aac'}}
    codec=options.get('codec',codec)
    if codec not in allowed[format]:raise ValueError('invalid_audio_codec')
    extra=[]
    if options.get('bitrate'):
        if format not in ('MP3','AAC') or options['bitrate'] not in ('128k','192k','256k','320k'):raise ValueError('invalid_audio_bitrate')
        extra+=['-b:a',options['bitrate']]
    if options.get('sample_rate'):
        if options['sample_rate'] not in (44100,48000,96000):raise ValueError('invalid_audio_sample_rate')
        extra+=['-ar',str(options['sample_rate'])]
    metadata=probe(source,owner)
    if not any(s.get('codec_type')=='audio' for s in metadata['streams']):
        raise ValueError('source_has_no_audio')
    duration=float(metadata['format']['duration'])
    plans=[]
    if not groups or len(groups)>100:raise ValueError('invalid_audio_groups')
    for group in groups:
        cuts=group['time_cuts'] or [{'start_seconds':0,'end_seconds':duration}]
        if len(cuts)>100:raise ValueError('too_many_cuts')
        ranges=[]
        for cut in cuts:
            start,end=float(cut['start_seconds']),float(cut['end_seconds'])
            if not all(map(math.isfinite,(start,end))) or start<0 or end<=start or end>duration+.05:
                raise ValueError('cut_out_of_range')
            ranges.append((start,min(end,duration)))
        plans.append((group.get('name') or 'Audio',ranges))
    results=[]
    with tempfile.TemporaryDirectory(prefix='scs-audio-cuts-') as scratch:
        staged=[]
        for index,(name,ranges) in enumerate(plans):
            target=Path(scratch)/f'audio-{index}.{ext}'
            cmd=[media_engine('ffmpeg'),'-v','error','-nostdin','-n']
            for start,end in ranges:
                cmd+=['-protocol_whitelist','file,pipe','-ss',str(start),'-t',str(end-start),'-i',str(source)]
            filters=[f'[{i}:a:0]asetpts=PTS-STARTPTS[a{i}]' for i in range(len(ranges))]
            filters.append(''.join(f'[a{i}]' for i in range(len(ranges)))+f'concat=n={len(ranges)}:v=0:a=1[out]')
            result=capture(cmd+['-filter_complex',';'.join(filters),'-map','[out]','-vn','-c:a',codec,*extra,str(target)],owner)
            if owner.cancelled.is_set():raise ValueError('cancelled')
            if result.returncode:raise ValueError('audio_export_failed')
            check=probe(target,owner);streams=check['streams']
            expected=sum(end-start for start,end in ranges)
            if any(s.get('codec_type')=='video' for s in streams) or not any(s.get('codec_type')=='audio' for s in streams):
                raise ValueError('audio_stream_validation_failed')
            if abs(float(check['format']['duration'])-expected)>.25:raise ValueError('audio_duration_validation_failed')
            decoded=capture([media_engine('ffmpeg'),'-v','error','-xerror','-nostdin','-protocol_whitelist','file,pipe','-i',str(target),'-f','null','-'],owner)
            if decoded.returncode:raise ValueError('audio_decode_failed')
            staged.append((target,name))
        for target,name in staged:
            results.append(publish(target,destination,name,owner))
    return results

def export_asset(source,destination,kind,format,owner):
    from desktop_url_session import publish
    destination=Path(destination)
    if not destination.is_dir():raise ValueError('output_directory_missing')
    if owner.cancelled.is_set():raise ValueError('cancelled')
    with tempfile.TemporaryDirectory(prefix='scs-asset-export-') as scratch:
        if kind=='audio':
            ext,codec=AUDIO[format];target=Path(scratch)/('Audio.'+ext)
            result=capture([media_engine('ffmpeg'),'-v','error','-nostdin','-n','-protocol_whitelist','file,pipe',
                '-format_whitelist','mov,matroska,webm,mp3,aac,ogg,wav,flac','-i',str(source),'-map','0:a:0','-vn','-c:a',codec,str(target)],owner)
            if result.returncode or owner.cancelled.is_set():raise ValueError('cancelled' if owner.cancelled.is_set() else 'audio_export_failed')
        elif kind=='artwork':
            from PIL import Image
            target=Path(scratch)/'Image.png'
            with Image.open(source) as im:
                if im.width*im.height>40_000_000:raise ValueError('image_pixel_budget')
                im.convert('RGBA').save(target,format='PNG')
        else:raise ValueError('invalid_media_kind')
        return publish(target,destination,target.stem,owner)

class AssetJob:
    def __init__(self,url,kind,format,destination,groups=None):
        if kind not in ('audio','artwork'):raise ValueError('invalid_media_kind')
        self.url=public_url(url);self.kind=kind;self.format=format;self.destination=Path(destination)
        # Copy user selection before the worker starts; later UI changes cannot
        # mutate the range/output plan of a running job.
        self.groups=json.loads(json.dumps(groups)) if groups is not None else None
        self.owner=DesktopRenderer();self.done=threading.Event();self.state='running';self.error='';self.result=None
    def start(self):
        def run():
            try:
                with tempfile.TemporaryDirectory(prefix='scs-public-asset-') as folder:
                    root=Path(folder);job={'folder':root}
                    action(job,self.owner,self.url,self.kind)
                    record=json.loads((root/'download-result.json').read_text(encoding='utf-8'))
                    source=(root/record['file']).resolve()
                    if source.parent!=root.resolve() or not source.is_file():raise ValueError('invalid_download_path')
                    if self.owner.cancelled.is_set():raise ValueError('cancelled')
                    if self.kind=='audio':
                        # HLS audio arrives as MPEG-TS; repair locally before strict export.
                        from web.transport_stream import repair
                        source=repair(source,self.owner,kind='audio')
                    self.result=(export_audio_groups(source,self.destination,self.format,self.groups,self.owner)
                                 if self.kind=='audio' and self.groups is not None
                                 else export_asset(source,self.destination,self.kind,self.format,self.owner))
                self.state='completed'
            except Exception as exc:
                self.error=str(exc);self.state='cancelled' if self.owner.cancelled.is_set() else 'failed'
            finally:self.done.set()
        threading.Thread(target=run,daemon=True).start();return self
    def cancel(self):self.owner.cancel()
