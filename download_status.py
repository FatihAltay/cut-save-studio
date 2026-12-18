"""Download tab status line: stage, percent and estimated time left.

    AV1 indiriliyor… (%59) · ~12 sn kaldı
    Dönüştürme yapılıyor… (%41) · ~1 dk 5 sn kaldı

The estimate uses the average speed since the stage started (after the first
second and 2 %, so early noise is not shown) and is smoothed between ticks.
"""
import time
from localization import Message, tr

CODEC_LABELS = {'av1': 'AV1', 'vp9': 'VP9', 'h264': 'H.264', 'hevc': 'H.265', 'vp8': 'VP8'}


def codec_label(vcodec):
    from web.download_quality import source_codec
    return CODEC_LABELS.get(source_codec(vcodec)) if vcodec else None


def remaining(seconds):
    seconds = max(1, int(round(seconds)))
    if seconds < 60:
        return Message('~{0} sn kaldı', seconds)
    minutes, rest = divmod(seconds, 60)
    if minutes >= 60:
        hours, minutes = divmod(minutes, 60)
        return Message('~{0} sa {1} dk kaldı', hours, minutes)
    return Message('~{0} dk {1} sn kaldı', minutes, rest) if rest else Message('~{0} dk kaldı', minutes)


class StageClock:
    """Time left in the current stage from its progress (0..1)."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock; self.key = None; self.start = None; self.p0 = 0.0; self.eta = None

    def update(self, stage, progress):
        now = self.clock()
        if stage != self.key or progress is None or (self.start and progress < self.p0):
            self.key = stage; self.start = now; self.p0 = progress or 0.0; self.eta = None
            return None
        elapsed = now - self.start; done = progress - self.p0
        if elapsed < 1.0 or done < 0.02 or progress >= 1:
            return self.eta if progress < 1 else None
        estimate = elapsed / done * (1 - progress)
        self.eta = estimate if self.eta is None else 0.6 * self.eta + 0.4 * estimate
        return self.eta


def line(stage, progress, codec=None, eta=None):
    """Status text for a download or conversion stage, or None for other stages."""
    if stage == 'url-download':
        text = Message('{0} indiriliyor…', codec) if codec else Message('İndiriliyor…')
    elif stage == 'render' and progress is not None:
        text = Message('Dönüştürme yapılıyor…')
    else:
        return None
    parts = [tr(text)]
    if progress is not None:
        import localization
        percent = int(progress * 100)
        parts[0] += f' (%{percent})' if localization.language == 'tr' else f' ({percent}%)'
        if eta is not None:
            parts.append(tr(remaining(eta)))
    return ' · '.join(parts)
