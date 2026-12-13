"""How far the preview jumps with the jump buttons and the arrow keys."""
import json
from pathlib import Path

PRESETS = (0.5, 1, 2, 3, 5, 10, 15, 30, 60)
DEFAULT = 1.0
MINIMUM, MAXIMUM = 0.04, 3600.0


def _file():
    from platform_compat import modern_preference_file
    return Path(modern_preference_file('seek-step.json'))


def parse(value):
    """'5', '2,5', '1.5 sn', '00:30', '1:00' -> seconds; ValueError when invalid."""
    text = str(value).strip().lower().replace(',', '.')
    for suffix in ('saniye', 'sn', 's'):
        if text.endswith(suffix):
            text = text[:-len(suffix)].strip(); break
    if ':' in text:
        parts = text.split(':')
        if len(parts) > 3 or not all(parts):
            raise ValueError('seek_step_invalid')
        seconds = 0.0
        for part in parts:
            seconds = seconds * 60 + float(part)
    else:
        seconds = float(text)
    if not MINIMUM <= seconds <= MAXIMUM or seconds != seconds:
        raise ValueError('seek_step_invalid')
    return round(seconds, 3)


def label(seconds):
    """1.0 -> '1', 2.5 -> '2,5', 90 -> '1:30'."""
    seconds = float(seconds)
    if seconds >= 60 and seconds == int(seconds):
        return f'{int(seconds) // 60}:{int(seconds) % 60:02d}'
    text = f'{seconds:.3f}'.rstrip('0').rstrip('.')
    return text.replace('.', ',')


def get():
    try:
        return parse(json.loads(_file().read_text(encoding='utf-8')).get('seconds', DEFAULT))
    except (OSError, ValueError, TypeError, AttributeError):
        return DEFAULT


def set(seconds):
    value = parse(seconds)
    path = _file(); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'seconds': value}), encoding='utf-8')
    return value
