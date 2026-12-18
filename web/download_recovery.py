"""Bounded recovery for public YouTube transport failures, never access denial."""
import re
import time
from pathlib import Path
from web.download_errors import category

# HLS fragments in parallel. Mux test stream (502 MB), 18 Dec 2026: 4 -> 19.5-21.1 s,
# 8 -> 16.2-17.2 s; 1 was 46.6 s before beta.8.
TRANSPORT_OPTIONS = {'socket_timeout': 15, 'retries': 1, 'fragment_retries': 1,
                     'concurrent_fragment_downloads': 8, 'skip_unavailable_fragments': False}


def transient(error, url):
    # Denial wins even when a wrapped error also mentions a timeout.
    if category(error, url) in ('youtube_public_access_blocked', 'source_access_blocked',
                                'unsupported_url', 'output_limit_exceeded'):
        return False
    text = str(error).lower()
    statuses = re.findall(r'http error (\d{3})\b', text)
    if any(status not in ('500', '502', '503', '504') for status in statuses):
        return False
    if any(marker in text for marker in ('private video', 'video unavailable', 'video is unavailable',
                                         'age-restricted', 'login required', 'not available in your country',
                                         'requested format is not available', 'youtube_js_runtime_unavailable')):
        return False
    return bool(re.search(r'http error (500|502|503|504)\b', text) or any(
        marker in text for marker in ('timed out', 'timeout', 'connection reset',
                                      'connection aborted', 'remote end closed connection')))


def extract_download(ydl, url, folder, *, sleep=time.sleep):
    """Retry once, then try the next already approved format if one exists.

    Each attempt resolves metadata afresh and has distinct files, so partial
    bytes from a different encoding or extraction cannot contaminate recovery.
    The parent still checks selected_format_id against the requested candidates.
    """
    selector = ydl.params.get('format')
    candidates = selector.split('/') if isinstance(selector, str) else []
    simple = bool(candidates) and all(re.fullmatch(r'[A-Za-z0-9_.-]{1,100}', x) for x in candidates)
    selectors = [selector, selector]
    if simple and len(candidates) > 1:
        selectors.append('/'.join(candidates[1:]))
    original_template = ydl.params['outtmpl']
    template = original_template['default'] if isinstance(original_template, dict) else original_template
    for index, selected in enumerate(selectors):
        if index:
            sleep(index)
            ydl.params['format'] = selected
            ydl.format_selector = ydl.build_format_selector(selected) if selected else None
            # Keep other template keys; prepare_filename must see the winner.
            templates = dict(original_template) if isinstance(original_template, dict) else {}
            templates['default'] = str(Path(template).with_name(f'recovery-{index}-' + Path(template).name))
            ydl.params['outtmpl'] = templates
        try:
            return ydl.extract_info(url, download=True)
        except Exception as error:
            if index == len(selectors) - 1 or not transient(error, url):
                raise
            # Fixed messages only: no signed media URL or extractor stderr.
            ydl.report_warning('Temporary download failure; retrying with fresh source data.'
                               if index == 0 else 'Temporary download failure; trying the next selected format.')
