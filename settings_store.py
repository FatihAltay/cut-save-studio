from localization import LANGUAGES
"""Backward-compatible, atomic application preferences (no system settings)."""
import json
import os
from pathlib import Path
import tempfile
import threading
import uuid

_lock = threading.RLock()
DEFAULTS = {'language': 'tr', 'cookie_enabled': True, 'image_quality': 95,
            'image_metadata': True, 'image_lossless': True}
FORMAT_CHOICES = {
    'download_video': ['MOV', 'MP4', 'MKV (Kayıpsız Remux)', 'WebM', 'MOV (Float PCM)'],
    'download_audio': ['MP3 (320k)', 'WAV (Kayıpsız)', 'FLAC (Master)', 'AAC'],
    'convert_video': ['MOV (QuickTime)', 'MP4 (Evrensel)', 'MKV', 'AVI', 'WebM', 'Apple ProRes 422 HQ', 'DNxHR (Kurgu Master)'],
    'convert_audio': ['MP3', 'WAV', 'WAV (32-bit float)', 'FLAC', 'AAC', 'OGG', 'Opus', 'M4A', 'AIFF', 'ALAC'],
    'convert_image': ['PNG', 'JPG / JPEG', 'WEBP', 'BMP', 'TIFF', 'ICO']}
try:  # extra targets (only the names; availability is checked when converting)
    import conversion_formats as _extra
    FORMAT_CHOICES['convert_video'] += list(_extra.VIDEO_TARGETS) + list(_extra.ANIMATED_TARGETS)
    FORMAT_CHOICES['convert_audio'] += list(_extra.AUDIO_TARGETS)
    FORMAT_CHOICES['convert_image'] += list(_extra.IMAGE_TARGETS)
except ImportError:
    pass


def read_settings(path):
    try:
        value = json.loads(Path(path).read_text(encoding='utf-8-sig'))
        if not isinstance(value, dict):
            return {}
        if value.get('language', 'tr') not in tuple(LANGUAGES): value['language'] = 'tr'
        for key in ('indir_klasor', 'conv_klasor', 'cookie_dosyasi'):
            if key in value and not isinstance(value[key], str): value.pop(key)
        for key in ('cookie_enabled', 'image_metadata', 'image_lossless'):
            if key in value and not isinstance(value[key], bool): value[key] = DEFAULTS[key]
        quality = value.get('image_quality', 95)
        if type(quality) is not int or not 1 <= quality <= 100: value['image_quality'] = 95
        for key in ('jpeg_quality', 'webp_quality'):
            if key in value and (type(value[key]) is not int or not 1 <= value[key] <= 100):
                value[key] = value.get('image_quality', 95)
        for key, choices in FORMAT_CHOICES.items():
            if key in value and value[key] not in choices: value.pop(key)
        return value
    except (OSError, ValueError):
        return {}


def save_settings(path, changes):
    """Merge unknown legacy keys; preserve malformed input before replacing it."""
    path = Path(path)
    with _lock:
        current = read_settings(path)
        if path.exists():
            raw = path.read_bytes()
            try:
                parsed = json.loads(raw.decode('utf-8-sig'))
                valid = isinstance(parsed, dict)
            except (ValueError, UnicodeError):
                valid = False
            if not valid:
                backup = path.with_name(path.name + '.invalid-' + uuid.uuid4().hex + '.bak')
                with backup.open('xb') as stream:
                    stream.write(raw)
        current.update(changes)
        for key, choices in FORMAT_CHOICES.items():
            if key in current and current[key] not in choices:
                raise ValueError('Desteklenmeyen varsayılan format.')
        if current.get('language', 'tr') not in tuple(LANGUAGES):
            raise ValueError('Dil seçimi geçersiz.')
        quality = current.get('image_quality', 95)
        if isinstance(quality, bool) or not isinstance(quality, int) or not 1 <= quality <= 100:
            raise ValueError('JPEG/WebP kalite değeri 1–100 arasında olmalı.')
        for key in ('jpeg_quality', 'webp_quality'):
            if key in current and (type(current[key]) is not int or not 1 <= current[key] <= 100):
                raise ValueError('JPEG/WebP kalite değeri 1–100 arasında olmalı.')
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                json.dump(current, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return current
