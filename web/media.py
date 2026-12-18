"""Headless exact-frame adapter. Rendering remains in edit_engine."""
import json, math, subprocess, tempfile, time
from pathlib import Path
from edit_engine import capture, RenderCancelled
from edit_models import EditSource
from runtime_paths import media_engine
from web.limits import MAX_PIXELS, INDEX_BYTES, check_size
from media_validation import decode_media as decode_download, plain_geometry

def inspect(path, owner, *, max_pixels=MAX_PIXELS, enforce_upload_size=True):
    cmd = [media_engine('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe',
           '-format_whitelist', 'mov,matroska,webm,avi', '-show_streams', '-show_format', '-of', 'json', str(path)]
    result = capture(cmd, owner)
    if owner.cancelled.is_set(): raise RenderCancelled()
    if result.returncode:
        raise ValueError('Unsupported or invalid video. Use MP4, MOV, MKV, WebM or AVI.')
    data = json.loads(result.stdout)
    videos = [s for s in data['streams'] if s['codec_type'] == 'video']
    audios = [s for s in data['streams'] if s['codec_type'] == 'audio']
    if len(videos) != 1 or len(audios) > 1:
        raise ValueError('This web foundation requires one video and at most one audio stream.')
    v = videos[0]
    if v.get('color_transfer') in ('smpte2084', 'arib-std-b67') or v.get('pix_fmt') not in ('yuv420p','yuvj420p','yuv422p','yuv444p','rgb24','bgr24'):
        raise ValueError('HDR/high bit depth is not supported here; no silent SDR conversion.')
    if not plain_geometry(v):
        raise ValueError('Rotated/anamorphic inputs require desktop review.')
    duration = float(data['format'].get('duration', 0))
    if enforce_upload_size:
        check_size('video', Path(path).stat().st_size)
    if not math.isfinite(duration) or duration <= 0 or not 0 < v['width']*v['height'] <= max_pixels:
        raise ValueError('invalid_duration_or_resolution')
    from source_settings import source_metadata
    return {**source_metadata(path, data), 'sample_rate':(audios[0] if audios else {}).get('sample_rate'),
            'channels':(audios[0] if audios else {}).get('channels'), 'duration': duration, 'width': v['width'], 'height': v['height'],
            'fps': v.get('avg_frame_rate'), 'video_codec': v['codec_name'], 'has_audio': bool(audios),
            'audio_codec':audios[0]['codec_name'] if audios else None,'format_name':data['format']['format_name']}

def _packet_index(path, owner, metadata):
    """(pts, last duration) from the demuxer alone, or None to decode instead.

    Desktop cuts of a downloaded video: decoding every frame only to read its
    timestamp took 6-8 minutes for a 10-minute 4K60 AV1 file. Every video
    packet of these files is one frame, so the sorted presentation times of
    the non-discarded packets are the frame times; reading them needs no
    decoder. Any doubt (missing or repeated times, a length that does not
    match the container) falls back to the decoded index.
    """
    cmd = [media_engine('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe',
           '-format_whitelist', 'mov,matroska,webm,avi', '-select_streams', 'v:0', '-show_packets',
           '-show_entries', 'packet=pts_time,duration_time,flags', '-of', 'json', str(path)]
    with tempfile.NamedTemporaryFile(prefix='.scs-index-', dir=Path(path).parent) as output, tempfile.NamedTemporaryFile(prefix='.scs-index-', dir=Path(path).parent) as errors:
        process = owner._start(cmd, stdout=output, stderr=errors)
        while process.poll() is None:
            if output.tell() > INDEX_BYTES:
                process.terminate(); process.wait(); return None
            time.sleep(.02)
        if owner.cancelled.is_set(): raise RenderCancelled()
        if process.returncode or output.tell() > INDEX_BYTES: return None
        output.seek(0)
        try: packets = json.load(output).get('packets') or []
        except ValueError: return None
    try:
        kept = sorted((float(p['pts_time']), float(p.get('duration_time') or 0)) for p in packets if 'D' not in p.get('flags', ''))
    except (KeyError, ValueError):
        return None
    if len(kept) < 2 or any(b[0] - a[0] <= 1e-9 for a, b in zip(kept, kept[1:])):
        return None
    pts = tuple(t for t, _ in kept)
    final = kept[-1][1] or (pts[-1] - pts[-2])
    duration = float(metadata.get('duration') or 0)
    if final <= 0 or (duration and abs(pts[-1] + final - pts[0] - duration) > 1.0):
        return None
    return pts, final


def exact_source(path, owner, metadata):
    index = _packet_index(path, owner, metadata) if getattr(owner, 'quick_verify', False) else None
    if index:
        pts, final_duration = index
        stat = Path(path).stat()
        model = EditSource('upload', str(path), pts, pts[-1]+final_duration, metadata['width'],
                           metadata['height'], metadata['has_audio'], metadata['video_codec'], metadata['fps'],
                           stat.st_size, stat.st_mtime_ns)
        model.validate()
        return model
    cmd = [media_engine('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe',
           '-format_whitelist', 'mov,matroska,webm,avi', '-select_streams', 'v:0', '-show_frames',
           '-show_entries', 'frame=best_effort_timestamp_time,duration_time,pkt_duration_time', '-of', 'json', str(path)]
    # Bound metadata output on disk while FFprobe runs, rather than collecting
    # an unbounded subprocess PIPE before checking the frame count.
    with tempfile.NamedTemporaryFile(prefix='.scs-index-', dir=Path(path).parent) as output, tempfile.NamedTemporaryFile(prefix='.scs-index-', dir=Path(path).parent) as errors:
        process = owner._start(cmd, stdout=output, stderr=errors)
        while process.poll() is None:
            if output.tell() > INDEX_BYTES:
                process.terminate(); process.wait()
                raise ValueError('exact_index_memory_budget')
            time.sleep(.05)
        if owner.cancelled.is_set(): raise RenderCancelled()
        if process.returncode: raise ValueError('Exact frame indexing failed.')
        if output.tell() > INDEX_BYTES: raise ValueError('exact_index_memory_budget')
        output.seek(0); frames = json.load(output)['frames']
    if not frames: raise ValueError('Exact frame index is empty.')
    pts = tuple(float(f['best_effort_timestamp_time']) for f in frames)
    final_duration = float(frames[-1].get('duration_time') or frames[-1].get('pkt_duration_time') or 0)
    if final_duration <= 0: raise ValueError('Last frame duration cannot be verified.')
    stat = Path(path).stat()
    model = EditSource('upload', str(path), pts, pts[-1]+final_duration, metadata['width'],
                       metadata['height'], metadata['has_audio'], metadata['video_codec'], metadata['fps'],
                       stat.st_size, stat.st_mtime_ns)
    model.validate()
    return model

