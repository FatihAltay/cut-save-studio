"""Bounded still-image segments for the existing exact-frame sequence engine."""
import math
from PIL import Image, ImageOps
from edit_engine import capture, RenderCancelled
from runtime_paths import media_engine
from web.limits import MAX_PIXELS
from web.media import inspect, exact_source

FPS = 30


def photo_source(item, seconds, owner):
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not math.isfinite(seconds) or not .1 <= seconds <= 60:
        raise ValueError('photo_duration_invalid')
    frames = round(seconds * FPS)
    cache = item.setdefault('photo_indexes', {})
    if frames in cache:
        return cache[frames]
    if len(cache) >= 8:
        raise ValueError('photo_variation_limit_reupload')
    image_path = item['folder']/'sequence-photo.png'
    if not image_path.exists():
        with Image.open(item['path']) as opened:
            if min(opened.size)<2 or opened.width*opened.height > MAX_PIXELS or getattr(opened,'n_frames',1) != 1:
                raise ValueError('photo_dimensions_or_animation_unsupported')
            opened.load()
            photo = ImageOps.exif_transpose(opened).convert('RGBA')
            background = Image.new('RGBA', photo.size, (0,0,0,255))
            background.alpha_composite(photo)
            background.convert('RGB').save(image_path,format='PNG')
    output = item['folder']/f'sequence-photo-{frames}.mkv'
    command = [media_engine('ffmpeg'),'-hide_banner','-nostdin','-n',
               '-protocol_whitelist','file,pipe','-loop','1','-framerate',str(FPS),'-i',str(image_path),
               '-vf','scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1',
               '-frames:v',str(frames),'-an','-c:v','ffv1','-pix_fmt','yuv420p','-threads','2',str(output)]
    result = capture(command, owner)
    if owner.cancelled.is_set():
        output.unlink(missing_ok=True)
        raise RenderCancelled()
    if result.returncode:
        output.unlink(missing_ok=True)
        raise ValueError('photo_segment_failed')
    meta = inspect(output,owner,enforce_upload_size=False)  # Derived proxy uses its workspace budget.
    source = exact_source(output,owner,meta)
    if len(source.pts) != frames:
        raise ValueError('photo_frame_mismatch')
    meta = {**meta,'photo_seconds':frames/FPS}
    cache[frames] = source,meta
    return source,meta

