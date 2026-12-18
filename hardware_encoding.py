"""GPU video encoding (NVIDIA NVENC, Intel Quick Sync, AMD AMF), on by default.

FFmpeg lists GPU encoders even on machines without that GPU, so every encoder
is verified once with a real one-frame encode before it is used. When on,
H.264/H.265/AV1 renders swap only the encoder, its preset and its quality option;
the filter graph, timing and validation stay exactly the same, so outputs are
checked the same way as CPU renders.

Default "automatic" (owner's decision, 18 Dec 2026: "programdaki her şey
hızlansın"): a verified GPU encoder is used unless the user turned the setting
off (hardware-encoding.json {"enabled": false}). If a GPU encode fails, the
caller marks the encoder broken for this session (mark_broken) and renders on
the CPU again, so a driver problem costs one retry, not a failed export.

Quality: edit_engine.encoder_arguments gives x264 '-crf 18' / x265 '-crf 22'
when no bitrate is chosen. On the GPU that becomes a constant-quality mode
picked by measurement (20 s of 4K60 and 1080p60 AV1, SSIM against the source):

  H.264  x264 veryfast crf18 (4K) 15.0 s 25.8 MB SSIM .9946
         h264_nvenc p2 cq23     (4K)  5.8 s 65.6 MB SSIM .9963
         x264 fast crf18     (1080p)  7.5 s 10.8 MB SSIM .9948
         h264_nvenc p2 cq23  (1080p)  1.8 s 19.7 MB SSIM .9946
  H.265  x265 fast crf22        (4K) 65.6 s 10.9 MB SSIM .9937
         hevc_nvenc p2 cq27     (4K)  6.8 s 39.5 MB SSIM .9953
  AV1    (10 s of 4K60)  libaom cpu-used 6 8000k 292.5 s 13.3 MB SSIM .9953
         SVT-AV1 preset 10 8000k                12.9 s  8.2 MB SSIM .9935
         av1_nvenc p2 8000k                      4.3 s  7.4 MB SSIM .9920
         av1_nvenc p2 cq30                       4.3 s 12.2 MB SSIM .9938

The GPU file is larger at the same quality; speed was the owner's priority.
Quick Sync (ICQ) and AMF (CQP) values are reasonable equivalents, not measured
here (this PC has no Intel/AMD GPU). An explicit bitrate (-b:v) is kept.

Verifying takes ~0.5 s per encoder (all run in parallel); the result is cached
on disk per FFmpeg build, and warm() verifies in the background at start-up
so the first conversion does not wait.
"""
import json
import os
import subprocess
import threading
from pathlib import Path

CANDIDATES = {
    'H.264': ('h264_nvenc', 'h264_qsv', 'h264_amf'),
    'H.265': ('hevc_nvenc', 'hevc_qsv', 'hevc_amf'),
    'AV1': ('av1_nvenc', 'av1_qsv', 'av1_amf'),
}
# CPU encoders a GPU encoder replaces, and their own options dropped then.
CPU_ENCODERS = ('libx264', 'libx265', 'libsvtav1', 'libaom-av1')
CPU_ONLY_OPTIONS = ('-x264-params', '-x265-params', '-svtav1-params', '-cpu-used', '-row-mt')
PRESETS = {'nvenc': ['-preset', 'p2'], 'qsv': ['-preset', 'veryfast'], 'amf': ['-quality', 'speed']}
# Constant-quality value per output codec (see the module docstring).
QUALITY = {'H.264': 23, 'H.265': 27, 'AV1': 30}
_lock = threading.Lock()
_verified = None
_broken = set()


def _preference(name):
    from platform_compat import modern_preference_file
    return Path(modern_preference_file(name))


def _settings_file():
    return _preference('hardware-encoding.json')


def setting():
    """True / False when the user chose, None for automatic (the default)."""
    if os.environ.get('SCS_HARDWARE_ENCODING') in ('0', '1'):
        return os.environ['SCS_HARDWARE_ENCODING'] == '1'
    try:
        value = json.loads(_settings_file().read_text(encoding='utf-8')).get('enabled')
    except (OSError, ValueError, AttributeError):
        return None
    return value if isinstance(value, bool) else None


def enabled():
    return setting() is not False


def set_enabled(value):
    path = _settings_file(); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'enabled': bool(value)}), encoding='utf-8')


def quality_options(encoder, codec):
    """Constant-quality options replacing x264/x265 '-crf N' for one GPU encoder."""
    q = str(QUALITY.get(codec, 23))
    kind = family(encoder)
    if kind == 'nvenc':
        return ['-rc', 'vbr', '-cq', q, '-b:v', '0', '-spatial-aq', '1']
    if kind == 'qsv':
        return ['-global_quality', q]
    return ['-rc', 'cqp', '-qp_i', q, '-qp_p', str(int(q) + 2)]


def _trial(encoder):
    from runtime_paths import media_engine
    from platform_compat import hidden_startupinfo
    command = [media_engine('ffmpeg'), '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', 'color=black:s=256x144:r=30:d=0.1',
               '-frames:v', '1', '-c:v', encoder, '-pix_fmt', 'yuv420p', '-f', 'null', '-']
    try:
        return subprocess.run(command, capture_output=True, timeout=20, startupinfo=hidden_startupinfo(),
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _build_key():
    """Identifies the FFmpeg build the cached result belongs to."""
    try:
        from runtime_paths import media_engine
        path = Path(media_engine('ffmpeg'))
        stat = path.stat()
        # The candidate list is part of the key: a new encoder (AV1) is verified.
        names = ','.join(n for group in CANDIDATES.values() for n in group)
        return f'{path.resolve()}|{stat.st_size}|{int(stat.st_mtime)}|{names}'
    except (OSError, ValueError, TypeError):
        return None


def _cache_file():
    return _preference('hardware-encoders.json')


def _read_cache(key):
    if not key:
        return None
    try:
        data = json.loads(_cache_file().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    found = data.get('encoders') if isinstance(data, dict) and data.get('ffmpeg') == key else None
    if not isinstance(found, dict):
        return None
    return {codec: name for codec, name in found.items() if name in CANDIDATES.get(codec, ())}


def _write_cache(key, found):
    if not key:
        return
    try:
        path = _cache_file(); path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({'ffmpeg': key, 'encoders': found}), encoding='utf-8')
    except OSError:
        pass


def _verify_all():
    names = [name for group in CANDIDATES.values() for name in group]
    results = {}
    threads = [threading.Thread(target=lambda n=name: results.__setitem__(n, _trial(n)), daemon=True) for name in names]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(25)
    return {codec: next((n for n in group if results.get(n)), None) for codec, group in CANDIDATES.items()}


def available(refresh=False):
    """{'H.264': 'h264_nvenc', ...} of encoders that really work on this machine."""
    global _verified
    with _lock:
        if _verified is None or refresh:
            key = _build_key()
            cached = None if refresh else _read_cache(key)
            if cached is None:
                cached = {codec: name for codec, name in _verify_all().items() if name}
                _write_cache(key, cached)
            _verified = cached
        return {codec: name for codec, name in _verified.items() if name not in _broken}


def warm():
    """Verify (or load the cached result) in the background; safe to call often."""
    if _verified is None and enabled():
        threading.Thread(target=available, name='hardware-encoding-warm', daemon=True).start()


def family(encoder):
    return encoder.rsplit('_', 1)[-1]


def encoder_in(command):
    """The GPU encoder a render command uses, or None."""
    names = {name for group in CANDIDATES.values() for name in group}
    return next((value for i, value in enumerate(command) if i and command[i - 1] == '-c:v' and value in names), None)


def mark_broken(encoder):
    """A GPU encode failed: use the CPU for this encoder until the app restarts,
    and forget the cached verification so the next start tests it again."""
    _broken.add(encoder)
    try:
        _cache_file().unlink(missing_ok=True)
    except OSError:
        pass


def apply(command, codec):
    """Return the render command with a verified GPU encoder, or unchanged."""
    if codec not in CANDIDATES or not enabled():
        return command
    encoder = available().get(codec)
    if not encoder:
        return command
    out, skip = [], 0
    for i, value in enumerate(command):
        if skip:
            skip -= 1; continue
        previous = command[i - 1] if i else None
        if previous == '-c:v' and value in CPU_ENCODERS:
            out.append(encoder); continue
        # x264/x265 'fast'/'veryfast', SVT-AV1 '10' (edit_engine.encoder_arguments).
        if value == '-preset' and i + 1 < len(command):
            out += PRESETS[family(encoder)]; skip = 1; continue
        if value == '-crf' and i + 1 < len(command):
            out += quality_options(encoder, codec); skip = 1; continue
        if value in CPU_ONLY_OPTIONS:
            skip = 1; continue
        out.append(value)
    return out
