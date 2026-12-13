"""Turn FFmpeg/FFprobe failures into a category and a short, localized user message.

classify() is the single source of truth for categories (ffmpeg_compat uses it for
server logs). user_message() never shows raw stderr for categories a person can act
on; the full stderr always stays in the referenced log file.
"""
import shutil
from pathlib import Path

# Order matters: the first matching marker decides the category.
_MARKERS = (
    ('unsupported_option', (b'unrecognized option', b'option not found')),
    ('encoder_unavailable', (b'unknown encoder',)),
    ('permission_denied', (b'permission denied', b'access is denied')),
    ('storage_exhausted', (b'no space left', b'there is not enough space on the disk', b'disk full')),
    ('invalid_input', (b'invalid data found when processing input', b'moov atom not found')),
)

# Turkish source strings are catalog keys (see localization.tr / locales/*.json).
MESSAGES = {
    'storage_exhausted': 'Diskte yer kalmadı. Çıktı klasöründe yer açın veya başka bir klasör seçip yeniden deneyin. Günlük: {0}',
    'permission_denied': 'Çıktı klasörüne yazma izni yok veya dosya başka bir programda açık. Başka bir klasör seçin ya da dosyayı kapatıp yeniden deneyin. Günlük: {0}',
    'invalid_input': 'Kaynak dosya bozuk veya eksik görünüyor; okunamadı. Dosyayı yeniden indirip ya da kopyalayıp tekrar deneyin. Günlük: {0}',
    'encoder_unavailable': 'Seçilen codec bu FFmpeg kurulumunda yok. Başka bir codec seçin. Günlük: {0}',
}
LOW_SPACE = 'Çıktı klasöründe yeterli boş alan yok: {0} gerekli, {1} boş. Yer açın veya başka bir klasör seçin.'
HEADROOM = 256 * 1024 ** 2


def classify(stderr):
    data = stderr.encode('utf-8', 'replace') if isinstance(stderr, str) else (stderr or b'')
    data = data.lower()
    for category, markers in _MARKERS:
        if any(marker in data for marker in markers):
            return category
    return 'encode_failed'


def user_message(category, log_path):
    """Return a localization.Message for actionable categories, else None."""
    template = MESSAGES.get(category)
    if template is None:
        return None
    from localization import Message
    return Message(template, str(log_path))


def _size(value):
    return f'{value / 1024 ** 3:.2f} GB' if value >= 1024 ** 3 else f'{value / 1024 ** 2:.0f} MB'


def ensure_space(folder, expected_bytes, headroom=HEADROOM):
    """Raise a localized RuntimeError before starting when the target disk is clearly too full.

    expected_bytes is an upper-bound guess (callers pass the source size); the check is
    deliberately conservative and never blocks when the disk cannot be measured.
    """
    try:
        free = shutil.disk_usage(Path(folder)).free
    except OSError:
        return
    needed = max(0, int(expected_bytes or 0)) + headroom
    if free < needed:
        from localization import Message, tr
        raise RuntimeError(tr(Message(LOW_SPACE, _size(needed), _size(free))))


def remove_partial(path):
    """Best-effort removal of an unfinished output; never raises."""
    try:
        Path(path).unlink(missing_ok=True)
    except OSError:
        pass
