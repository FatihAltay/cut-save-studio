"""Instant title and cover for a pasted link, before the full resolution ends.

YouTube and Vimeo answer a public oEmbed request with the title and a cover
image URL in a fraction of a second; the full yt-dlp resolution takes seconds.
Only the link the user pasted is sent, to the site it belongs to; no cookies.
Anything unexpected (other sites, errors, large or odd answers) gives None and
the page simply waits for the full result.
"""
import json
import threading
import urllib.parse
import urllib.request

TIMEOUT = 4
MAX_JSON = 64 * 1024
MAX_IMAGE = 2 * 1024 * 1024
PROVIDERS = (
    (('youtube.com', 'youtu.be'), 'https://www.youtube.com/oembed?format=json&url=', ('ytimg.com',)),
    (('vimeo.com',), 'https://vimeo.com/api/oembed.json?url=', ('vimeocdn.com',)),
)
USER_AGENT = 'CutSaveStudio-LinkPreview'


def _host_in(host, domains):
    host = (host or '').lower()
    return any(host == d or host.endswith('.' + d) for d in domains)


def _get(url, limit):
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler())
    with opener.open(request, timeout=TIMEOUT) as response:
        if response.status != 200:
            raise ValueError('preview_status')
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError('preview_too_large')
    return data


def lookup(link):
    """{'title': str, 'image': bytes or None} for a YouTube/Vimeo link, else None."""
    try:
        parts = urllib.parse.urlsplit(link.strip())
        if parts.scheme not in ('http', 'https'):
            return None
        provider = next((p for p in PROVIDERS if _host_in(parts.hostname, p[0])), None)
        if provider is None:
            return None
        answer = json.loads(_get(provider[1] + urllib.parse.quote(link.strip(), safe=''), MAX_JSON))
        title = str(answer.get('title') or '').strip()[:300]
        if not title:
            return None
        image = None
        cover = str(answer.get('thumbnail_url') or '')
        cover_parts = urllib.parse.urlsplit(cover)
        if cover_parts.scheme == 'https' and _host_in(cover_parts.hostname, provider[2]):
            try:
                image = _get(cover, MAX_IMAGE)
            except Exception:
                image = None
        return {'title': title, 'image': image}
    except Exception:
        return None


class Lookup:
    """lookup() on a daemon thread; .done and .result for the UI's poll loop."""

    def __init__(self, link):
        self.link = link; self.result = None; self.done = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            self.result = lookup(self.link)
        finally:
            self.done.set()
