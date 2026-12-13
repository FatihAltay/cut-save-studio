"""Subtitle helpers: WebVTT -> SRT, YouTube auto-caption cleanup, cut-aware trimming."""
import re

_TIME = re.compile(r'(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{3})')
_TAG = re.compile(r'<[^>]+>')


def seconds(value):
    m = _TIME.fullmatch(value.strip())
    if not m:
        raise ValueError('subtitle_time')
    h, mi, s, ms = m.groups()
    return int(h or 0) * 3600 + int(mi) * 60 + int(s) + int(ms) / 1000


def stamp(value):
    value = max(0.0, value); ms = int(round(value * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'


def parse(text):
    """Cues [(start, end, text)] from WebVTT or SRT."""
    cues = []
    blocks = re.split(r'\r?\n\r?\n+', text.replace('﻿', ''))
    for block in blocks:
        lines = [l for l in block.splitlines() if l.strip()]
        timing = next((i for i, l in enumerate(lines) if '-->' in l), None)
        if timing is None:
            continue
        left, right = lines[timing].split('-->', 1)
        try:
            start = seconds(left); end = seconds(right.strip().split()[0])
        except (ValueError, IndexError):
            continue
        body = '\n'.join(_TAG.sub('', l).strip() for l in lines[timing + 1:]).strip()
        body = body.replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&nbsp;', ' ')
        if body and end > start:
            cues.append((start, end, body))
    return dedupe(cues)


def dedupe(cues):
    """YouTube auto captions repeat the previous line in every cue (roll-up). Keep new text only."""
    out = []
    previous_lines = []
    for start, end, body in cues:
        lines = body.split('\n')
        fresh = [l for l in lines if l not in previous_lines]
        if not fresh:
            if out and abs(out[-1][1] - start) < 0.05:
                out[-1] = (out[-1][0], end, out[-1][2])
            previous_lines = lines
            continue
        if end - start < 0.02:
            previous_lines = lines
            continue
        out.append((start, end, '\n'.join(fresh)))
        previous_lines = lines
    return out


def to_srt(cues):
    return ''.join(f'{i}\n{stamp(s)} --> {stamp(e)}\n{t}\n\n' for i, (s, e, t) in enumerate(cues, 1))


def for_cuts(cues, cuts):
    """Cues of a joined cut output: only the parts inside the cuts, shifted to the output timeline."""
    out, offset = [], 0.0
    for a, b in cuts:
        for s, e, t in cues:
            if e <= a or s >= b:
                continue
            out.append((max(s, a) - a + offset, min(e, b) - a + offset, t))
        offset += b - a
    return out
