"""Conservative audio target budgeting, shared with the browser; no size promise."""
import json
import math
from pathlib import Path

POLICY = json.loads((Path(__file__).resolve().parents[1] / 'assets/shared/audio_target_policy.json').read_text(encoding='utf-8'))

def audio_target_budget(format, duration, target_mb, channels=2):
    if format not in POLICY['formats']:
        raise ValueError('audio_target_codec')
    if channels not in (1, 2):
        raise ValueError('audio_target_channels')
    try:
        duration = float(duration)
    except (ValueError, TypeError):
        raise ValueError('audio_target_duration') from None
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError('audio_target_duration')
    try:
        target_mb = float(target_mb)
    except (ValueError, TypeError):
        raise ValueError('audio_target_budget') from None
    if not math.isfinite(target_mb) or not 0 < target_mb * 1e6 <= POLICY['max_target_bytes']:
        raise ValueError('audio_target_budget')
    maximum = (target_mb * 1e6 - POLICY['header_bytes']) * 8 / duration / 1000 / (1 + POLICY['overhead_fraction'])
    codec_maximum = POLICY['max_kbps_by_channels'][format][str(channels)]
    rate = next((rate for rate in reversed(POLICY['bitrates']) if rate <= min(maximum, codec_maximum)), None)
    if rate is None:
        raise ValueError('audio_target_budget')
    return dict(audio_kbps=rate, duration=duration, target_mb=target_mb,
                estimated_mb=(duration * rate * 125 * (1 + POLICY['overhead_fraction']) + POLICY['header_bytes']) / 1e6,
                overhead_fraction=POLICY['overhead_fraction'], header_bytes=POLICY['header_bytes'],
                sample_rate=POLICY['sample_rate'])
