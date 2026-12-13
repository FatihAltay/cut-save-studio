"""Optional GPU video encoding (NVIDIA NVENC, Intel Quick Sync, AMD AMF).

FFmpeg lists GPU encoders even on machines without that GPU, so every encoder
is verified once with a real one-frame encode before it is offered. When the
setting is on, H.264/H.265 renders swap only the encoder and its preset; the
filter graph, timing, bitrate and validation stay exactly the same, so outputs
are checked the same way as CPU renders. Off by default.
"""
import json
import os
import subprocess
import threading
from pathlib import Path

CANDIDATES = {
    'H.264': ('h264_nvenc', 'h264_qsv', 'h264_amf'),
    'H.265': ('hevc_nvenc', 'hevc_qsv', 'hevc_amf'),
}
PRESETS = {'nvenc': ['-preset', 'p5'], 'qsv': ['-preset', 'medium'], 'amf': ['-quality', 'balanced']}
_lock = threading.Lock()
_verified = None


def _settings_file():
    from platform_compat import modern_preference_file
    return Path(modern_preference_file('hardware-encoding.json'))


def enabled():
    if os.environ.get('SCS_HARDWARE_ENCODING') in ('0', '1'):
        return os.environ['SCS_HARDWARE_ENCODING'] == '1'
    try:
        return bool(json.loads(_settings_file().read_text(encoding='utf-8')).get('enabled'))
    except (OSError, ValueError):
        return False


def set_enabled(value):
    path = _settings_file(); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'enabled': bool(value)}), encoding='utf-8')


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


def available(refresh=False):
    """{'H.264': 'h264_nvenc', ...} of encoders that really work on this machine."""
    global _verified
    with _lock:
        if _verified is None or refresh:
            _verified = {}
            for codec, names in CANDIDATES.items():
                for name in names:
                    if _trial(name):
                        _verified[codec] = name
                        break
        return dict(_verified)


def family(encoder):
    return encoder.rsplit('_', 1)[-1]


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
        if previous == '-c:v' and value in ('libx264', 'libx265'):
            out.append(encoder); continue
        if value == '-preset' and i + 1 < len(command) and command[i + 1] == 'fast':
            out += PRESETS[family(encoder)]; skip = 1; continue
        if value in ('-x264-params', '-x265-params'):
            skip = 1; continue
        out.append(value)
    return out
