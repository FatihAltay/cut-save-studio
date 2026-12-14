"""Additional conversion targets for the Modern "Dönüştür" panel.

One declarative table per category. Each entry names the FFmpeg encoders and
muxer it needs, so a target is offered only when the bundled FFmpeg really
supports it (checked once, like the original targets). Commands are plain
FFmpeg invocations that the panel runs, decodes and validates exactly like the
built-in formats.
"""
import os
from functools import lru_cache

VIDEO = 'Video Dönüştür'
EXTRACT = 'Videoyu Sese Dönüştür'
AUDIO = 'Ses Dönüştür'
IMAGE = 'Görsel Formatı Değiştir'

ANIMATED_FPS = 15
ANIMATED_WIDTH = 480
ANIMATED_MAX_SECONDS = 60

# name: (extension, muxer, encoders, video args, audio args)
VIDEO_TARGETS = {
    'MP4 (H.265 / HEVC)': ('mp4', 'mp4', ('libx265', 'aac'),
                           ['-c:v', 'libx265', '-crf', '22', '-preset', 'medium', '-tag:v', 'hvc1', '-pix_fmt', 'yuv420p'],
                           ['-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart']),
    'MP4 (AV1)': ('mp4', 'mp4', ('libsvtav1', 'aac'),
                  ['-c:v', 'libsvtav1', '-crf', '32', '-preset', '8', '-pix_fmt', 'yuv420p'],
                  ['-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart']),
    'WebM (AV1)': ('webm', 'webm', ('libsvtav1', 'libopus'),
                   ['-c:v', 'libsvtav1', '-crf', '34', '-preset', '8', '-pix_fmt', 'yuv420p'],
                   ['-c:a', 'libopus', '-b:a', '160k']),
    'M4V (Apple)': ('m4v', 'mp4', ('libx264', 'aac'),
                    ['-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-pix_fmt', 'yuv420p'],
                    ['-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart']),
    'MPEG-TS (.ts)': ('ts', 'mpegts', ('libx264', 'aac'),
                      ['-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-pix_fmt', 'yuv420p'],
                      ['-c:a', 'aac', '-b:a', '192k']),
    'MPEG-2 (DVD .mpg)': ('mpg', 'mpeg', ('mpeg2video', 'mp2'),
                          ['-c:v', 'mpeg2video', '-q:v', '2', '-pix_fmt', 'yuv420p'],
                          # MP2 cannot encode 8/11 kHz phone audio; DVD audio is 48 kHz anyway.
                          ['-c:a', 'mp2', '-b:a', '224k', '-ar', '48000']),
    'WMV (Windows Media)': ('wmv', 'asf', ('wmv2', 'wmav2'),
                            ['-c:v', 'wmv2', '-q:v', '2'],
                            ['-c:a', 'wmav2', '-b:a', '192k']),
    'FLV (Flash Video)': ('flv', 'flv', ('libx264', 'aac'),
                          ['-c:v', 'libx264', '-crf', '20', '-preset', 'medium', '-pix_fmt', 'yuv420p'],
                          ['-c:a', 'aac', '-b:a', '160k', '-ar', '44100']),
    '3GP (Eski telefon)': ('3gp', '3gp', ('libx264', 'aac'),
                           ['-c:v', 'libx264', '-profile:v', 'baseline', '-level', '3.0', '-crf', '23',
                            '-vf', "scale='min(640,iw)':-2", '-pix_fmt', 'yuv420p'],
                           ['-c:a', 'aac', '-b:a', '96k', '-ac', '2']),
    'OGV (Theora)': ('ogv', 'ogg', ('libtheora', 'libvorbis'),
                     ['-c:v', 'libtheora', '-q:v', '7'],
                     ['-c:a', 'libvorbis', '-q:a', '5']),
    'MKV (FFV1 kayıpsız arşiv)': ('mkv', 'matroska', ('ffv1', 'flac'),
                                  ['-c:v', 'ffv1', '-level', '3', '-g', '1', '-slices', '4', '-slicecrc', '1'],
                                  ['-c:a', 'flac']),
}

# Animated image outputs from a video (no audio): name -> (extension, muxer, encoder)
ANIMATED_TARGETS = {
    'GIF (animasyon)': ('gif', 'gif', 'gif'),
    'WebP (animasyon)': ('webp', 'webp', 'libwebp_anim'),
    'APNG (animasyon)': ('apng', 'apng', 'apng'),
}

# name: (extension, muxer, encoder, args)
AUDIO_TARGETS = {
    'WMA (Windows Media Audio)': ('wma', 'asf', 'wmav2', ['-c:a', 'wmav2', '-b:a', '192k']),
    'AC3 (Dolby Digital)': ('ac3', 'ac3', 'ac3', ['-c:a', 'ac3', '-b:a', '448k']),
    'E-AC3 (Dolby Digital Plus)': ('eac3', 'eac3', 'eac3', ['-c:a', 'eac3', '-b:a', '384k']),
    'M4R (iPhone zil sesi)': ('m4r', 'ipod', 'aac', ['-c:a', 'aac', '-b:a', '256k', '-t', '40']),
    'AMR (telefon kaydı)': ('amr', 'amr', 'libopencore_amrnb', ['-c:a', 'libopencore_amrnb', '-ar', '8000', '-ac', '1', '-b:a', '12.2k']),
    'CAF (Apple)': ('caf', 'caf', 'alac', ['-c:a', 'alac']),
    # Explicit block size: the default fails to open on some short MP3 sources.
    'WavPack (WV, kayıpsız)': ('wv', 'wv', 'wavpack', ['-c:a', 'wavpack', '-frame_size', '4096']),
    'TTA (kayıpsız)': ('tta', 'tta', 'tta', ['-c:a', 'tta']),
    'MP2': ('mp2', 'mp2', 'mp2', ['-c:a', 'mp2', '-b:a', '256k']),
    'MKA (Matroska ses, FLAC)': ('mka', 'matroska', 'flac', ['-c:a', 'flac']),
}

# name: (extension, Pillow format or None for FFmpeg, FFmpeg encoder when Pillow cannot write it)
IMAGE_TARGETS = {
    'AVIF': ('avif', 'AVIF', None),
    'JPEG 2000': ('jp2', 'JPEG2000', None),
    'JPEG XL': ('jxl', None, 'libjxl'),
    'GIF (tek kare)': ('gif', 'GIF', None),
    'TGA': ('tga', 'TGA', None),
    'QOI': ('qoi', 'QOI', None),
    'ICNS (macOS simgesi)': ('icns', 'ICNS', None),
    'DDS (oyun dokusu)': ('dds', 'DDS', None),
}


@lru_cache(maxsize=1)
def _ffmpeg_support():
    import re
    import subprocess
    from runtime_paths import media_engine
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    ff = media_engine('ffmpeg')
    enc = subprocess.run([ff, '-hide_banner', '-encoders'], capture_output=True, text=True, timeout=15, creationflags=flags).stdout
    mux = subprocess.run([ff, '-hide_banner', '-muxers'], capture_output=True, text=True, timeout=15, creationflags=flags).stdout
    encoders = {l.split()[1] for l in enc.splitlines() if re.match(r'^\s*[VAS][A-Z.]{5}\s+', l)}
    muxers = {x for l in mux.splitlines() if re.match(r'^\s*E\s+\S+', l) for x in l.split()[1].split(',')}
    return encoders, muxers


@lru_cache(maxsize=1)
def _theora_works():
    """Some FFmpeg builds ship a libtheora whose output no decoder accepts
    ("error in unpack_block_qpis"); offer OGV only when a tiny encode decodes."""
    import subprocess
    import tempfile
    from runtime_paths import media_engine
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    ff = media_engine('ffmpeg')
    with tempfile.TemporaryDirectory(prefix='scs-theora-') as folder:
        probe = os.path.join(folder, 'probe.ogv')
        try:
            made = subprocess.run([ff, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=128x72:r=10:d=1',
                                   '-c:v', 'libtheora', '-q:v', '7', '-f', 'ogg', probe],
                                  capture_output=True, timeout=20, creationflags=flags)
            if made.returncode:
                return False
            return subprocess.run([ff, '-v', 'error', '-xerror', '-i', probe, '-f', 'null', '-'],
                                  capture_output=True, timeout=20, creationflags=flags).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False


def even_dimensions(cmd, width, height):
    """Most delivery encoders (x264/x265 4:2:0, WMV) reject odd sizes; trim to even by scaling one pixel.

    Returns the command unchanged when the size is already even, the video is copied,
    or the target builds its own filter graph (animated outputs scale to even already)."""
    if not width or not height or (int(width) % 2 == 0 and int(height) % 2 == 0):
        return list(cmd)
    if '-filter_complex' in cmd or any(cmd[i] in ('-c:v', '-vcodec') and cmd[i + 1] == 'copy' for i in range(len(cmd) - 1)):
        return list(cmd)
    even = 'scale=trunc(iw/2)*2:trunc(ih/2)*2'
    result = list(cmd)
    if '-vf' in result:
        i = result.index('-vf') + 1
        result[i] = result[i] + ',' + even
    else:
        result[-1:-1] = ['-vf', even]
    return result


def available(category):
    """Extra target names usable with this FFmpeg/Pillow, in table order."""
    try:
        encoders, muxers = _ffmpeg_support()
    except Exception:
        return []
    if category == VIDEO:
        names = [n for n, (_, mux, enc, _, _) in VIDEO_TARGETS.items() if mux in muxers and all(e in encoders for e in enc)
                 and ('libtheora' not in enc or _theora_works())]
        names += [n for n, (_, mux, enc) in ANIMATED_TARGETS.items() if mux in muxers and enc in encoders]
        return names
    if category in (AUDIO, EXTRACT):
        return [n for n, (_, mux, enc, _) in AUDIO_TARGETS.items() if mux in muxers and enc in encoders]
    if category == IMAGE:
        from PIL import Image
        Image.init()
        return [n for n, (_, pil, enc) in IMAGE_TARGETS.items() if (pil in Image.SAVE) if pil] + \
               [n for n, (_, pil, enc) in IMAGE_TARGETS.items() if not pil and enc in encoders]
    return []


def is_extra(category, name):
    return name in available(category)


def kind(name):
    if name in VIDEO_TARGETS:
        return 'video'
    if name in ANIMATED_TARGETS:
        return 'animated'
    if name in AUDIO_TARGETS:
        return 'audio'
    if name in IMAGE_TARGETS:
        return 'image'
    return None


def command(category, name, source, folder, stem, ffmpeg, *, compress=False, target_kbps=None):
    """(output_path, ffmpeg command) for an extra video/animated/audio target."""
    if not is_extra(category, name):
        raise ValueError('Desteklenmeyen kategori/format birleşimi.')
    head = [ffmpeg, '-y', '-i', source]
    if name in VIDEO_TARGETS and category == VIDEO:
        ext, mux, _, video, audio = VIDEO_TARGETS[name]
        video = list(video)
        if compress and target_kbps and str(target_kbps).isdigit() and '-crf' in video:
            # Target bitrate replaces the quality factor, like the built-in formats.
            i = video.index('-crf'); del video[i:i + 2]
            kbps = int(target_kbps); video += ['-b:v', f'{kbps}k', '-maxrate', f'{int(kbps * 1.2)}k', '-bufsize', f'{kbps * 2}k']
        elif compress and '-crf' in video:
            i = video.index('-crf'); video[i + 1] = str(int(video[i + 1]) + 6)
        out = os.path.join(folder, f'{stem}_converted.{ext}')
        return out, head + ['-map', '0:v:0', '-map', '0:a:0?'] + video + audio + ['-f', mux, out]
    if name in ANIMATED_TARGETS and category == VIDEO:
        ext, mux, enc = ANIMATED_TARGETS[name]
        out = os.path.join(folder, f'{stem}_converted.{ext}')
        scale = f"fps={ANIMATED_FPS},scale='min({ANIMATED_WIDTH},iw)':-2:flags=lanczos"
        base = [ffmpeg, '-y', '-t', str(ANIMATED_MAX_SECONDS), '-i', source, '-an']
        if name.startswith('GIF'):
            return out, base + ['-filter_complex', f'[0:v]{scale},split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4',
                                '-loop', '0', '-f', mux, out]
        if name.startswith('WebP'):
            return out, base + ['-vf', scale, '-c:v', enc, '-lossless', '0', '-q:v', '70', '-loop', '0', '-f', mux, out]
        return out, base + ['-vf', scale, '-c:v', enc, '-plays', '0', '-f', mux, out]
    if name in AUDIO_TARGETS and category in (AUDIO, EXTRACT):
        ext, mux, _, args = AUDIO_TARGETS[name]
        out = os.path.join(folder, f'{stem}_converted.{ext}')
        return out, head + ['-map', '0:a:0', '-vn'] + args + ['-f', mux, out]
    raise ValueError('Desteklenmeyen kategori/format birleşimi.')


def image_extension(name):
    return '.' + IMAGE_TARGETS[name][0]


def convert_image(source, dest, name, ffmpeg=None, quality=90):
    """Write an extra image format. Pillow where it can, FFmpeg (JPEG XL) otherwise."""
    from PIL import Image, ImageOps
    ext, pil, enc = IMAGE_TARGETS[name]
    warnings = []
    if pil is None:
        import subprocess
        from runtime_paths import media_engine
        ff = ffmpeg or media_engine('ffmpeg')
        distance = max(0.0, min(15.0, (100 - int(quality)) / 10))
        result = subprocess.run([ff, '-v', 'error', '-nostdin', '-n', '-i', str(source), '-frames:v', '1', '-c:v', enc,
                                 '-distance', f'{distance:.1f}', str(dest)], capture_output=True,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if result.returncode:
            raise RuntimeError('JPEG XL yazılamadı: ' + result.stderr.decode(errors='replace')[-300:])
        return warnings
    with Image.open(source) as original:
        im = ImageOps.exif_transpose(original)
        if pil == 'GIF':
            im = im.convert('RGBA') if ('A' in im.getbands() or 'transparency' in im.info) else im.convert('RGB').quantize(256)
            warnings.append('GIF en fazla 256 renk saklar; fotoğraflarda renk kaybı olabilir.')
        elif pil in ('QOI', 'TGA', 'DDS', 'ICNS', 'AVIF', 'JPEG2000'):
            im = im.convert('RGBA' if ('A' in im.getbands() or 'transparency' in im.info) else 'RGB')
        kwargs = {}
        if pil == 'AVIF':
            kwargs['quality'] = int(quality)
        if pil == 'JPEG2000':
            kwargs.update(quality_mode='rates', quality_layers=[max(1, (100 - int(quality)) // 4 + 1)], irreversible=int(quality) < 100)
        if pil == 'ICNS':
            side = min(1024, max(im.size)); im = ImageOps.pad(im.convert('RGBA'), (side, side), color=(0, 0, 0, 0))
            warnings.append('ICNS kare bir simgedir; görsel kareye tamamlandı.')
        if pil == 'DDS' and (im.width % 4 or im.height % 4):
            im = im.resize((max(4, im.width // 4 * 4), max(4, im.height // 4 * 4)), Image.Resampling.LANCZOS)
            warnings.append('DDS boyutu 4\'ün katına yuvarlandı.')
        with open(dest, 'xb') as output:
            im.save(output, format=pil, **kwargs)
    with Image.open(dest) as check:
        check.load()
    return warnings
