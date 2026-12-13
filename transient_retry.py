"""Retry YouTube's occasional, temporary HTTP 403 on media data.

YouTube sometimes answers a media request with 403 and accepts the very same
request moments later (observed repeatedly while testing). Real denials -
sign-in, bot check, private, age or country restrictions - are never retried.
Each attempt runs the audited worker again in a fresh folder, so the media
URLs are extracted anew. Nothing about the network path changes: no proxy,
no other IP, no impersonation.
"""
import time
from pathlib import Path

DELAYS = (2.0, 5.0)          # seconds before the 2nd and 3rd attempt
DENIAL_MARKERS = ('sign in to confirm', "confirm you're not a bot", 'confirm you’re not a bot', 'login required',
                  'private video', 'age-restricted', 'age restricted', 'not available in your country',
                  'video unavailable', 'members-only', 'join this channel', 'premium')


def retryable(folder, url, error):
    """True only for a temporary 403 from YouTube media hosts."""
    from web.download_errors import youtube_source
    if str(error) != 'youtube_public_access_blocked' or not youtube_source(url):
        return False
    try:
        text = (Path(folder) / 'download.stderr.log').read_text(encoding='utf-8', errors='replace').lower()
    except OSError:
        return False
    if any(marker in text for marker in DENIAL_MARKERS):
        return False
    return 'http error 403' in text


def action_with_retry(make_job, owner, url, *args, delays=DELAYS, on_retry=None, sleep=time.sleep, **kwargs):
    """Run web.download_api.action; return the job dict of the successful attempt.

    ``make_job()`` must return a fresh job dict (own empty folder) per attempt.
    """
    from web.download_api import action
    attempts = len(delays) + 1
    for attempt in range(attempts):
        job = make_job()
        try:
            action(job, owner, url, *args, **kwargs)
            if attempt:
                job.setdefault('retries', attempt)
            return job
        except ValueError as exc:
            if owner.cancelled.is_set() or attempt == attempts - 1 or not retryable(job['folder'], url, exc):
                raise
            if on_retry:
                on_retry(attempt + 1, delays[attempt])
            waited = 0.0
            while waited < delays[attempt]:
                if owner.cancelled.is_set():
                    raise
                sleep(0.2); waited += 0.2
