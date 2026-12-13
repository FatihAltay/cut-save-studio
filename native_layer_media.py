"""Native-only timed layer preparation with no fixed duration/upload quota.

Geometry, decoded image budget, safe demuxers, media integrity and cancellation
remain enforced. Video boundary scanning retains two timestamps, not every frame.
"""
from dataclasses import replace
from pathlib import Path
import json
import math
import subprocess
import tempfile

from pydantic import Field
from edit_layers import Layers, VisualLayer, MusicLayer
from web.editor_layers import LayerSpec, Visual, Music


class NativeVisual(Visual):
    start: float = Field(default=0, ge=0, strict=True)
    duration: float = Field(ge=.04, strict=True)
    source_start: float = Field(default=0, ge=0, strict=True)


class NativeMusic(Music):
    start: float = Field(default=0, ge=0, strict=True)
    duration: float = Field(ge=.04, strict=True)
    source_start: float = Field(default=0, ge=0, strict=True)
    fade_in: float = Field(default=.25, ge=0, strict=True)
    fade_out: float = Field(default=.25, ge=0, strict=True)


class NativeLayerSpec(LayerSpec):
    visual: NativeVisual | None = None
    music: NativeMusic | None = None


def video_boundaries(path, owner, folder):
    """Verify exact first/end PTS at constant memory; never estimate from FPS."""
    from edit_engine import RenderCancelled
    from runtime_paths import media_engine
    command = [media_engine('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe',
               '-format_whitelist', 'mov,matroska,webm,avi', '-select_streams', 'v:0',
               '-show_frames', '-show_entries',
               'frame=best_effort_timestamp_time,duration_time,pkt_duration_time',
               '-of', 'compact=p=0:nk=0', str(path)]
    first = last = None
    final_duration = 0
    with tempfile.TemporaryFile(dir=folder) as errors:
        process = owner._start(command, stdout=subprocess.PIPE, stderr=errors)
        try:
            while True:
                line = process.stdout.readline(8193)
                if not line:
                    break
                if owner.cancelled.is_set():
                    raise RenderCancelled()
                if len(line) > 8192 or errors.tell() > 4 * 1024**2:
                    raise ValueError('layers_video_probe_invalid')
                fields = dict(part.split('=', 1) for part in line.decode().strip().split('|') if '=' in part)
                if 'best_effort_timestamp_time' not in fields:
                    continue
                value = float(fields['best_effort_timestamp_time'])
                if not math.isfinite(value) or (last is not None and value <= last):
                    raise ValueError('layers_video_timestamps_invalid')
                if first is None:
                    first = value
                last = value
                final_duration = float(fields.get('duration_time') or fields.get('pkt_duration_time') or 0)
            code = process.wait()
            if owner.cancelled.is_set():
                raise RenderCancelled()
            if code or first is None or not math.isfinite(final_duration) or final_duration <= 0:
                raise ValueError('layers_video_boundary_invalid')
            end = last + final_duration
            if not math.isfinite(end) or end <= last:
                raise ValueError('layers_video_boundary_invalid')
            return first, end
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            process.stdout.close()


def prepare(config, duration, owner, folder, *, metadata=None):
    from PIL import Image, ImageOps
    from edit_engine import capture, RenderCancelled
    from runtime_paths import media_engine
    from web.limits import media_kind, MAX_PIXELS
    from web.media import inspect
    from web.conversion_capabilities import AUDIO_DEMUXERS

    tracks=config.get('audio_tracks',[])
    if not isinstance(tracks,list) or len(tracks)>32:raise ValueError('audio_track_limit_32')
    prepared_tracks=[]
    for i,track in enumerate(tracks):
        if not isinstance(track.get('id'),str) or not track['id']:raise ValueError('audio_track_identity_invalid')
        meta={}
        result=prepare({'music':{k:v for k,v in track.items() if k not in ('id','lane_id','link_id')}},duration,owner,Path(folder)/('audio-'+str(i)),metadata=meta)
        prepared_tracks.append(replace(result.music,id=track['id'],lane_id=track.get('lane_id',track['id']),link_id=track.get('link_id','')))
        if metadata is not None:metadata.setdefault('audio_durations',{})[track['id']]=meta['music_duration']
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError('layers_timing_invalid')
    # IDs only satisfy the shared, strict geometry schema. They never leave the
    # native adapter or resolve to a server-owned upload.
    raw = {'source_gain_db': config.get('source_gain_db', 0)}
    for key in ('visual', 'music'):
        if config.get(key):
            raw[key] = {**{k: v for k, v in config[key].items() if k != 'path'}, 'upload_id': '0' * 32}
    spec = NativeLayerSpec.model_validate(raw)
    folder = Path(folder)
    if folder.parent.exists() and sum(1 for _ in folder.parent.iterdir()) >= 64:
        raise ValueError('Katman önbelleği 64 hazırlık sınırına ulaştı. Eski kuyrukları kontrol edin.')
    folder.mkdir(parents=True, exist_ok=True)
    visual = music = None
    for key, model in (('visual', spec.visual), ('music', spec.music)):
        if model is None:
            continue
        if owner.cancelled.is_set():
            raise RenderCancelled()
        if model.start + model.duration > duration + .001:
            raise ValueError('layers_timing_invalid')
        path = Path(config[key]['path']).resolve(strict=True)
        if not path.is_file():
            raise ValueError('layers_source_missing')
        before = path.stat()
        kind = media_kind(path)
        if (key=='music' and kind not in ('audio','video')) or (key=='visual' and kind=='audio'):
            raise ValueError('layers_source_type')
        values = model.model_dump(exclude={'upload_id'})
        if kind == 'photo':
            if model.source_start:
                raise ValueError('layers_photo_source_start')
            with Image.open(path) as image:
                if image.width * image.height > MAX_PIXELS or getattr(image, 'n_frames', 1) != 1:
                    raise ValueError('layers_image_budget')
                prepared = folder / 'visual-layer.png'
                ImageOps.exif_transpose(image).convert('RGBA').save(prepared)
            visual = VisualLayer(str(prepared), **values, photo=True)
        elif kind == 'video' and key=='visual':
            inspect(path, owner, enforce_upload_size=False)
            first, end = video_boundaries(path, owner, folder)
            if model.source_start + model.duration > end - first + .001:
                raise ValueError('layers_source_too_short')
            values['source_start'] += first
            visual = VisualLayer(str(path), **values)
        else:
            result = capture([media_engine('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe',
                              '-format_whitelist', AUDIO_DEMUXERS+',mov,matroska,webm,avi', '-show_streams', '-show_format',
                              '-of', 'json', str(path)], owner)
            if owner.cancelled.is_set():
                raise RenderCancelled()
            if result.returncode:
                raise ValueError('layers_audio_invalid')
            data = json.loads(result.stdout)
            streams = [s for s in data['streams'] if s['codec_type'] == 'audio']
            audio_duration = float(data['format'].get('duration', 0))
            if (len(streams) != 1 or not math.isfinite(audio_duration) or audio_duration <= 0
                    or model.source_start + model.duration > audio_duration + .001):
                raise ValueError('layers_audio_duration')
            music = MusicLayer(str(path), **values)
            if metadata is not None:
                metadata['music_duration'] = audio_duration
        after = path.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError('layers_source_changed')

    def stamp(item):
        if item is None:
            return None
        stat = Path(item.path).stat()
        return replace(item, size=stat.st_size, mtime_ns=stat.st_mtime_ns)

    if not visual and not music and not prepared_tracks and not spec.source_gain_db:
        return None
    layers = Layers(stamp(visual), stamp(music), spec.source_gain_db,tuple(prepared_tracks))
    layers.validate(duration, duration_limit=None)
    if owner.cancelled.is_set():
        raise RenderCancelled()
    return layers
