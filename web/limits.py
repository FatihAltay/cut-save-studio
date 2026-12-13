"""One decimal, per-file quota contract; processing budgets are separate."""
FILE_BYTES = {'video': 2_000_000_000, 'photo': 100_000_000, 'audio': 100_000_000}
MAX_PIXELS = 8_388_608
INDEX_BYTES = 64 * 1024 * 1024


def check_size(kind, size):
    if kind not in FILE_BYTES or type(size) is not int or size < 1:
        raise ValueError('invalid_media_size')
    if size > FILE_BYTES[kind]:
        raise ValueError('file_too_large_' + kind)


def contract():
    return {'file_bytes': dict(FILE_BYTES), 'video_duration_seconds': None,
            'max_pixels': MAX_PIXELS, 'concurrency': 1, 'temporary_ttl_seconds': 3600}

def media_kind(path, metadata=False):
    """Probe real streams with network/playlist demuxers excluded, not suffixes."""
    import json, subprocess
    from runtime_paths import media_engine
    from edit_engine import FLAGS
    from web.conversion_capabilities import DEMUXERS
    formats=DEMUXERS
    p=subprocess.run([media_engine('ffprobe'),'-v','error','-protocol_whitelist','file,pipe',
                      '-format_whitelist',formats,'-show_streams','-show_format','-of','json',str(path)],
                     capture_output=True,timeout=15,creationflags=FLAGS)
    if p.returncode:raise ValueError('unsupported_media')
    data=json.loads(p.stdout);names=set(data['format']['format_name'].split(','))
    video=next((s for s in data['streams'] if s['codec_type']=='video' and not s.get('disposition',{}).get('attached_pic')),None)
    audio=next((s for s in data['streams'] if s['codec_type']=='audio'),None)
    kind='photo' if names & {'jpeg_pipe','png_pipe','webp_pipe','bmp_pipe','tiff_pipe','ico'} else 'video' if video else 'audio' if audio else None
    if not kind:raise ValueError('unsupported_media')
    if not metadata:return kind
    if kind=='photo':
        from PIL import Image
        with Image.open(path) as image:
            width,height=image.size
            if image.getexif().get(274) in (5,6,7,8):width,height=height,width
            video=dict(video or {},width=width,height=height)
    from source_settings import source_metadata
    from conversion_matrix import allowed_targets
    from conversion_capabilities import available
    caps = available()
    targets = allowed_targets(has_video=kind=='video', has_audio=bool(audio), is_image=kind=='photo',
                              runtime_targets={k:list(caps[k]) for k in ('video','audio','photo')})
    return {'allowed_targets':targets, **source_metadata(path,data),'kind':kind,'duration':data['format'].get('duration'),'width':(video or {}).get('width'),'height':(video or {}).get('height'),'fps':(video or {}).get('avg_frame_rate'),'has_audio':bool(audio),'sample_rate':(audio or {}).get('sample_rate'),'channels':(audio or {}).get('channels')}
