"""Probe-derived conversion defaults; no filenames, accounts or credentials stored."""
from edit_engine import VIDEO, AUDIO


def source_metadata(path, data):
    streams=data.get('streams',[])
    video=next((s for s in streams if s.get('codec_type')=='video' and not s.get('disposition',{}).get('attached_pic')), {})
    audio=next((s for s in streams if s.get('codec_type')=='audio'), {})
    fmt=data.get('format',{});names=set(fmt.get('format_name','').split(','));container=None
    if 'mov' in names:
        container='MOV' if str(fmt.get('tags',{}).get('major_brand','')).strip()=='qt' else 'MP4'
    elif 'matroska' in names:
        # The demuxer label groups both formats; inspect the bounded EBML DocType.
        with open(path,'rb') as handle:head=handle.read(4096)
        for name in (b'webm',b'matroska'):
            if b'\x42\x82'+bytes([0x80|len(name)])+name in head:
                container='WebM' if name==b'webm' else 'MKV';break
    elif len(names)==1:
        name=next(iter(names));container={'png_pipe':'PNG','jpeg_pipe':'JPEG','webp_pipe':'WEBP','bmp_pipe':'BMP','tiff_pipe':'TIFF'}.get(name,name.upper())
    def rate(stream):
        try:
            value=int(stream.get('bit_rate',0))
            return value if 0<value<10**10 else None
        except (ValueError,TypeError):return None
    return {'format_name':fmt.get('format_name'), 'container':container,
            'video_codec':video.get('codec_name'), 'audio_codec':audio.get('codec_name'),
            'video_bitrate_bps':rate(video),'audio_bitrate_bps':rate(audio)}


def source_defaults(metadata, caps):
    """Explicit fallback reasons accompany every unavailable source setting."""
    m=metadata or {};warnings=[]
    fmt=m.get('container');available=caps.get('video',caps)
    if fmt not in available:
        fmt='MP4' if 'MP4' in available else next(iter(available), 'MP4')
        warnings.append('source_container_unavailable')
    allowed=available.get(fmt,{'video':[],'audio':[]})
    result={'format':fmt,'resize':None,'compression':'none','audio_bitrate':0}
    for key,registry in (('video',VIDEO),('audio',AUDIO)):
        name=next((n for n,(_,codec) in registry.items() if codec==m.get(key+'_codec')),None)
        if name not in allowed[key]:
            if key=='video' or m.get('has_audio'):warnings.append('source_'+key+'_codec_unavailable')
            name=next(iter(allowed[key]),'')
        result[key+'_codec']=name
    # A reported average is displayed as measured metadata, not invented as an
    # exact encoder target. Only exact supported target values are selected.
    rate=m.get('audio_bitrate_bps')
    if rate and rate/1000 in (48,96,128,192,256,320):result['audio_bitrate']=int(rate/1000)
    if result['audio_codec']=='AC3' and result['audio_bitrate']==48:result['audio_bitrate']=0
    if m.get('has_audio') and not result['audio_bitrate']:warnings.append('audio_bitrate_automatic')
    return result,warnings
