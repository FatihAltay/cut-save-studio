"""Validate a multi-format export plan against one inspected source."""
from web.download_lazy import selection
from desktop_media_download import AUDIO

AUDIO_CODECS={'MP3':('libmp3lame',),'WAV':('pcm_s16le','pcm_s24le','pcm_f32le'),'FLAC':('flac',),'AAC':('aac',)}

def source_preference(values, outputs):
    """Prefer compatible source audio when every video target is MP4 or MOV."""
    result=dict(values)
    video={o['format'] for o in outputs if o['format'] not in (*AUDIO,'PNG','GIF','WEBP')}
    if video and video <= {'MP4','MOV'}:
        result['container']='MP4'
    # Every video output wants VP9/VP8: download that stream, never AV1 to convert
    # (10-minute 4K60: about 28 min of AV1 -> VP9 encoding against seconds of download).
    codecs={o.get('video_codec','Auto') for o in outputs if o['format'] not in (*AUDIO,'PNG','GIF','WEBP')}
    if codecs and codecs<={'VP9','VP8'}:
        result['avoid_av1']=True
    return result
def build_plan(metadata,values,groups,outputs,*,premium=False):
    if not outputs or len(outputs)>9:raise ValueError('select_outputs')
    seen=set();plan=[]
    for output in outputs:
        fmt=output['format']
        if fmt in seen:raise ValueError('duplicate_output_format')
        seen.add(fmt)
        if fmt=='PNG':
            if not metadata.get('_thumbnail'):raise ValueError('thumbnail_unavailable')
            if output.get('plain',True):plan.append(dict(name='Thumbnail',kind='thumbnail'))
            if output.get('pixel_art') is not None:
                import pixel_art
                options=output['pixel_art']
                if not isinstance(options,dict) or set(options)-set(pixel_art.OPTION_KEYS):raise ValueError('invalid_pixel_art_options')
                pixel_art.validate(**options)
                plan.append(dict(name='Thumbnail_pixel',kind='thumbnail',pixel_art=options))
            continue
        if fmt in ('GIF','WEBP'):
            for group in groups:
                spec,_=selection(metadata,premium=premium,**{**values,'container':'MP4','video_codec':'Auto','audio_codec':'Auto','time_cuts':group['time_cuts'],'cut_output':'joined'})
                plan.append(dict(name=group['name']+'_'+fmt,kind='animated',format=fmt,vertical=bool(output.get('vertical')),spec=spec.model_dump()))
            continue
        if fmt in AUDIO:
            options=output.get('options',{})
            if set(options)-{'codec','bitrate','sample_rate'}:raise ValueError('invalid_audio_options')
            if options.get('codec',AUDIO[fmt][1]) not in AUDIO_CODECS[fmt]:raise ValueError('invalid_audio_codec')
            if options.get('bitrate') and (fmt not in ('MP3','AAC') or options['bitrate'] not in ('128k','192k','256k','320k')):raise ValueError('invalid_audio_bitrate')
            if options.get('sample_rate') and options['sample_rate'] not in (44100,48000,96000):raise ValueError('invalid_audio_sample_rate')
            if metadata.get('has_audio') is False:raise ValueError('source_has_no_audio')
            for group in groups:
                # Reuse common finite bounds/quality checks before any outputs.
                selection(metadata,premium=premium,**{**values,'time_cuts':group['time_cuts'],'cut_output':'joined'})
                plan.append(dict(name=group['name']+'_'+fmt,kind='audio',format=fmt,group=group,options=options))
        else:
            for group in groups:
                spec,_=selection(metadata,premium=premium,**{**values,'container':fmt,'video_codec':output.get('video_codec','Auto'),'audio_codec':output.get('audio_codec','Auto'),'time_cuts':group['time_cuts'],'cut_output':'joined'})
                plan.append(dict(name=group['name']+'_'+fmt+('_9x16' if output.get('vertical') else ''),kind='video',vertical=bool(output.get('vertical')),spec=spec.model_dump()))
    if len(plan)>161:raise ValueError('too_many_outputs')
    return plan
