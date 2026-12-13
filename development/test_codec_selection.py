"""Codec capability mapping and early rejection of unavailable selections.

The former HTTP variant exercised the removed web service. This engine-level
version keeps the checks that the desktop conversion path still relies on.
"""
import sys
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from fastapi import HTTPException
from web.conversion_capabilities import available
from web.convert_api import ConvertSpec, validate_selection

caps = available()
assert caps['audio_codecs']['M4A']['codec'] == 'AAC' and caps['audio_codecs']['WAV']['codec'] == 'PCM 16-bit'
uid = 'a' * 32


def rejected(**values):
    try:
        validate_selection(ConvertSpec(upload_id=uid, **values))
    except HTTPException as exc:
        return exc.detail
    return None


assert rejected(format='WebM', video_codec='H.264', audio_codec='AAC') == 'codec_container_unavailable'
with patch('web.convert_api.available', return_value={**caps, 'audio': []}):
    assert rejected(kind='audio', format='MP3') == 'output_format_unavailable'
assert rejected(format='MP4', audio_codec='AC3', audio_bitrate=48) is not None
assert rejected(format='MP4', video_codec='H.264', audio_codec='AAC') is None
print('PASS capability mapping and early selection rejection')
