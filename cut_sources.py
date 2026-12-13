"""Ready-made cut lists: video chapters and SponsorBlock segments.

* Chapters come from the site metadata already read during inspection.
* SponsorBlock (https://sponsor.ajay.app) is a free, community database of
  sponsor/self-promotion segments in YouTube videos. Only the video ID is sent,
  and only when the user presses the button.
"""
import json
import urllib.parse
import urllib.request

SPONSORBLOCK = 'https://sponsor.ajay.app/api/skipSegments'
CATEGORIES = ('sponsor', 'selfpromo', 'interaction', 'intro', 'outro', 'preview', 'music_offtopic', 'filler')
DEFAULT_CATEGORIES = ('sponsor', 'selfpromo', 'interaction')
MIN_SECONDS = 0.1


def chapter_cuts(chapters, duration=None):
    """[(start, end, title)] for each chapter, clipped to the video duration."""
    out = []
    for c in chapters or []:
        start = max(0.0, float(c['start'])); end = float(c['end'])
        if duration:
            end = min(end, float(duration))
        if end - start >= MIN_SECONDS:
            out.append((start, end, str(c.get('title') or '')))
    return out


def merge(segments):
    spans = sorted((float(s), float(e)) for s, e in segments if float(e) > float(s))
    merged = []
    for s, e in spans:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [tuple(x) for x in merged]


def keep_cuts(remove, duration):
    """Cuts that keep everything except the ``remove`` segments."""
    duration = float(duration)
    cuts, position = [], 0.0
    for s, e in merge(remove):
        s = max(0.0, min(duration, s)); e = max(0.0, min(duration, e))
        if s - position >= MIN_SECONDS:
            cuts.append((position, s))
        position = max(position, e)
    if duration - position >= MIN_SECONDS:
        cuts.append((position, duration))
    return cuts


def sponsor_segments(video_id, categories=DEFAULT_CATEGORIES, opener=None):
    """[(start, end, category)] from SponsorBlock; [] when the video has none."""
    if not video_id or not all(c in CATEGORIES for c in categories):
        raise ValueError('sponsorblock_invalid_request')
    query = urllib.parse.urlencode({'videoID': video_id, 'categories': json.dumps(list(categories))})
    request = urllib.request.Request(SPONSORBLOCK + '?' + query, headers={'User-Agent': 'CutSaveStudio'})
    opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler())
    try:
        with opener.open(request, timeout=15) as response:
            data = json.loads(response.read(2_000_000))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return []   # SponsorBlock answers 404 when nothing is submitted for the video
        raise
    out = []
    for item in data if isinstance(data, list) else []:
        segment = item.get('segment') or []
        if len(segment) == 2 and item.get('category') in categories:
            out.append((float(segment[0]), float(segment[1]), item['category']))
    return sorted(out)
