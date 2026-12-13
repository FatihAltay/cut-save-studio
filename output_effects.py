"""Post-render output variants: vertical 9:16 crop and animated GIF/WebP.

Both work on the already exact, validated cut render, so cut boundaries and
audio handling stay identical to the normal output.
"""
import json
import subprocess
from pathlib import Path

from runtime_paths import media_engine

VERTICAL_SIZE = (1080, 1920)
ANIMATED_FPS = 15
ANIMATED_WIDTH = 480
ANIMATED_MAX_SECONDS = 60


def _run(command, owner, log):
    process = owner._start(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    _, err = process.communicate()
    Path(log).write_bytes(err or b'')
    if owner.cancelled.is_set():
        from edit_engine import RenderCancelled
        raise RenderCancelled()
    if process.returncode:
        raise ValueError('output_effect_failed')


def _video_size(path, owner):
    command = [media_engine('ffprobe'), '-v', 'error', '-select_streams', 'v:0', '-show_entries',
               'stream=width,height', '-of', 'json', str(path)]
    process = owner._start(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    out, _ = process.communicate()
    stream = json.loads(out or b'{}').get('streams', [{}])[0]
    return int(stream.get('width') or 0), int(stream.get('height') or 0)


def vertical_filter(width, height, target=VERTICAL_SIZE):
    """Center crop to 9:16, then scale to the target size (never upscale past it)."""
    if width <= 0 or height <= 0:
        raise ValueError('output_effect_no_video')
    if width * 16 >= height * 9:        # wider than 9:16 -> crop the sides
        crop_w, crop_h = (height * 9 // 16) // 2 * 2, height // 2 * 2
    else:                               # taller -> crop top and bottom
        crop_w, crop_h = width // 2 * 2, (width * 16 // 9) // 2 * 2
    out_w, out_h = target
    if crop_h < out_h:
        out_w, out_h = crop_w, crop_h
    return f'crop={crop_w}:{crop_h}:(iw-{crop_w})/2:(ih-{crop_h})/2,scale={out_w}:{out_h}:flags=lanczos,setsar=1'


def vertical(source, folder, owner):
    """9:16 version of a rendered video, same container family."""
    source = Path(source)
    width, height = _video_size(source, owner)
    suffix = source.suffix.lower()
    target = Path(folder) / (source.stem + '_9x16' + suffix)
    codecs = ['-c:v', 'libvpx-vp9', '-b:v', '0', '-crf', '32', '-c:a', 'libopus', '-b:a', '128k'] if suffix == '.webm' else \
             ['-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k']
    command = [media_engine('ffmpeg'), '-v', 'error', '-nostdin', '-n', '-protocol_whitelist', 'file,pipe', '-i', str(source),
               '-map', '0:v:0', '-map', '0:a:0?', '-vf', vertical_filter(width, height), *codecs]
    if suffix in ('.mp4', '.mov'):
        command += ['-movflags', '+faststart']
    _run(command + [str(target)], owner, Path(folder) / 'vertical.stderr.log')
    return target


def animated(source, folder, fmt, owner, vertical_crop=False):
    """Looping GIF (two-pass palette) or animated WebP from a rendered video."""
    source = Path(source)
    if fmt not in ('GIF', 'WEBP'):
        raise ValueError('output_effect_format')
    width, height = _video_size(source, owner)
    base = (vertical_filter(width, height, (ANIMATED_WIDTH, ANIMATED_WIDTH * 16 // 9)) + ',') if vertical_crop else ''
    scale = f'{base}fps={ANIMATED_FPS},scale=\'min({ANIMATED_WIDTH},iw)\':-2:flags=lanczos'
    target = Path(folder) / (source.stem + ('.gif' if fmt == 'GIF' else '.webp'))
    head = [media_engine('ffmpeg'), '-v', 'error', '-nostdin', '-n', '-protocol_whitelist', 'file,pipe',
            '-t', str(ANIMATED_MAX_SECONDS), '-i', str(source)]
    if fmt == 'GIF':
        command = head + ['-filter_complex', f'[0:v]{scale},split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4',
                          '-loop', '0', str(target)]
    else:
        command = head + ['-vf', scale, '-c:v', 'libwebp_anim' if _has_encoder('libwebp_anim', owner) else 'libwebp',
                          '-lossless', '0', '-q:v', '70', '-loop', '0', '-an', str(target)]
    _run(command, owner, Path(folder) / 'animated.stderr.log')
    return target


def _has_encoder(name, owner):
    process = owner._start([media_engine('ffmpeg'), '-hide_banner', '-encoders'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    out, _ = process.communicate()
    return f' {name} ' in out.decode('utf-8', 'replace')
