"""Shared runtime input/target contract. Extensions describe formats, never validate bytes."""
import re
import subprocess
from functools import lru_cache
from PIL import Image
from runtime_paths import media_engine
from edit_engine import capabilities, FLAGS

AUDIO={'WAV':('wav','pcm_s16le'),'FLAC':('flac','flac'),'MP3':('mp3','libmp3lame'),
       'AIFF':('aiff','pcm_s16be'),'ALAC':('m4a','alac'),'M4A':('m4a','aac'),'AAC':('aac','aac'),'Opus':('opus','libopus'),'OGG':('ogg','libvorbis')}
PHOTO={'PNG':'png','JPEG':'jpg','WEBP':'webp','TIFF':'tiff','BMP':'bmp'}
INPUTS={
 'video':{'mp4':'mov','m4v':'mov','mov':'mov','mkv':'matroska','webm':'webm','avi':'avi'},
 'audio':{'aiff':'aiff','aif':'aiff','wav':'wav','flac':'flac','mp3':'mp3','m4a':'mov','aac':'aac','ogg':'ogg','opus':'ogg'},
 'photo':{'png':'png_pipe','jpg':'jpeg_pipe','jpeg':'jpeg_pipe','webp':'webp_pipe','tiff':'tiff_pipe','tif':'tiff_pipe','bmp':'bmp_pipe','ico':'ico'},
}
DEMUXERS=','.join(dict.fromkeys(v for group in INPUTS.values() for v in group.values()))
AUDIO_DEMUXERS=','.join(dict.fromkeys(v for kind in ('video','audio') for v in INPUTS[kind].values()))

@lru_cache(maxsize=1)
def available():
    p=subprocess.run([media_engine('ffmpeg'),'-hide_banner','-encoders'],capture_output=True,text=True,timeout=15,creationflags=FLAGS)
    if p.returncode:raise RuntimeError('encoder_inspection_failed')
    enc={line.split()[1] for line in p.stdout.splitlines() if re.match(r'^\s*[VAS][A-Z.]{5}\s+',line)}
    mux=subprocess.run([media_engine('ffmpeg'),'-hide_banner','-muxers'],capture_output=True,text=True,timeout=15,creationflags=FLAGS)
    if mux.returncode:raise RuntimeError('muxer_inspection_failed')
    muxers={line.split()[1] for line in mux.stdout.splitlines() if re.match(r'^\s*E\s+\S+',line)}
    from edit_engine import CONTAINERS
    audio={k:v for k,v in AUDIO.items() if v[1] in enc and {'ALAC':'ipod','M4A':'ipod','AAC':'adts','Opus':'opus','OGG':'ogg'}.get(k,v[0]) in muxers}
    Image.init()
    native_video = {
        'MOV (QuickTime)':('mov',('libx264','aac')),
        'MP4 (Evrensel)':('mp4',('libx264','aac')),
        'MKV':('matroska',('libx264',)), 'AVI':('avi',('mpeg4','libmp3lame')),
        'WebM':('webm',('libvpx-vp9','libopus')),
        'Apple ProRes 422 HQ':('mov',('prores_ks','pcm_s16le')),
        'DNxHR (Kurgu Master)':('mov',('dnxhd','pcm_s16le'))}
    native = {'video':[key for key,(mux,codecs) in native_video.items() if mux in muxers and all(c in enc for c in codecs)],
              'audio':list(audio) + (['WAV (32-bit float)'] if 'pcm_f32le' in enc and 'wav' in muxers else []),
              'photo':[('JPG / JPEG' if key=='JPEG' else key) for key in (*PHOTO,'ICO') if key in Image.SAVE]}
    import conversion_formats as extra
    native['video']+=extra.available(extra.VIDEO);native['audio']+=extra.available(extra.AUDIO);native['photo']+=extra.available(extra.IMAGE)
    return {'video':{k:v for k,v in capabilities().items() if v['video'] and v['audio'] and CONTAINERS[k][0] in muxers},
            'audio':list(audio),
            'audio_codecs':{k:{'codec':{'pcm_s16be':'PCM 16-bit','alac':'ALAC','pcm_s16le':'PCM 16-bit','libmp3lame':'MP3','libopus':'Opus','libvorbis':'Vorbis','aac':'AAC','flac':'FLAC'}[v[1]],'encoder':v[1]} for k,v in audio.items()},
            'photo':[k for k in PHOTO if k in Image.SAVE], 'inputs':INPUTS, 'native':native}

def pairs():
    """One route per useful extension pair, chosen from installed target encoders."""
    caps=available()
    canonical={'jpeg':'jpg','tif':'tiff','m4v':'mp4','aif':'aiff'}
    for source_kind,formats in INPUTS.items():
        targets=('video','audio') if source_kind=='video' else (source_kind,)
        for source in formats:
            for kind in targets:
                for target in caps[kind]:
                    slug=PHOTO[target] if kind=='photo' else target.lower()
                    if canonical.get(source,source)==slug:continue
                    preset={'kind':kind,'format':target}
                    if kind=='video':preset.update(video_codec=caps['video'][target]['video'][0],audio_codec=caps['video'][target]['audio'][0])
                    yield {'path':f'/{source}-to-{slug}','source':source,'source_kind':source_kind,'target':slug,'preset':preset}
