"""Filesystem-safe, descriptive output names; publication still reserves atomically."""
from datetime import datetime
import math
import re
import uuid


def output_name(label, *, width=None, height=None, duration=None, codec='', audio=None):
    def safe(value):
        return re.sub(r'[^\w.+-]+','-',str(value),flags=re.UNICODE).strip('.-')[:50]
    parts=[safe(label) or 'output']
    if width and height:parts.append(f'{int(width)}x{int(height)}')
    if duration is not None and math.isfinite(float(duration)):
        parts.append(f'{float(duration):.3f}s')
    if audio and audio.get('normalization_enabled'):
        if audio['audio_mode']=='lufs':
            parts.extend((f"{float(audio['lufs']):g}LUFS",f"{float(audio['db']):g}dBTP"))
        else:parts.append(f"{float(audio['gain_db']):g}dB")
    parts.extend((safe(codec) or 'media',datetime.now().strftime('%Y%m%d-%H%M%S'),uuid.uuid4().hex[:8]))
    # Prefix also avoids Windows reserved device names, regardless of the label.
    return 'CSS_'+'_'.join(parts)
