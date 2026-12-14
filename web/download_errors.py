"""Public allowlisted categories; never expose extractor text or URLs."""
CATEGORIES={'channel_or_playlist_required','playlist_selection_required','source_access_blocked','download_duration_limit','output_limit_exceeded','youtube_js_runtime_unavailable','youtube_public_access_blocked','unsupported_url','extractor_failed','no_downloadable_formats','network_timeout','drm_protected'}
CAUSES={'http_401','http_403','http_429','http_500','http_502','http_503','http_504',
        'bot_challenge','authentication_required','video_unavailable','network_timeout',
        'runtime_unavailable','unknown'}

def cause(error):
    """Small allowlist for operator logs; never log raw extractor text."""
    import re
    text=str(error).lower().replace(chr(0x2019),"'")
    if any(x in text for x in ("not a bot",'anti-bot challenge')):return 'bot_challenge'
    if any(x in text for x in ('login required','sign in','private video','age-restricted')):return 'authentication_required'
    for status in re.findall(r'http error (\d{3})\b',text):
        if 'http_'+status in CAUSES:return 'http_'+status
    if 'youtube_js_runtime_unavailable' in text:return 'runtime_unavailable'
    if 'video unavailable' in text or 'video is unavailable' in text:return 'video_unavailable'
    if 'timeout' in text or 'timed out' in text:return 'network_timeout'
    return 'unknown'

def youtube_source(url):
    from urllib.parse import urlsplit
    try:host=(urlsplit(url or '').hostname or '').lower()
    except (TypeError,ValueError):return False
    return host in ('youtu.be','youtube.com') or host.endswith('.youtube.com')

def category(error,source_url=None):
    text=str(error).lower().replace(chr(0x2019),"'")
    if 'channel_or_playlist_required' in text:return 'channel_or_playlist_required'
    if 'playlist_selection_required' in text:return 'playlist_selection_required'
    if any(x in text for x in ('output_limit_exceeded','file_too_large_video','network_response_budget','max-filesize','max_filesize')):return 'output_limit_exceeded'
    if 'download_duration_limit' in text:return 'download_duration_limit'
    if 'youtube_js_runtime_unavailable' in text:return 'youtube_js_runtime_unavailable'
    if 'drm' in text and 'protect' in text:return 'drm_protected'
    if any(x in text for x in ('sign in to confirm',"confirm you're not a bot","confirm you’re not a bot")) or (('youtube' in text or youtube_source(source_url)) and any(x in text for x in ('login required','private video','age-restricted','not available in your country','http error 403','http error 429'))):return 'youtube_public_access_blocked'
    if any(x in text for x in ('http error 403','http error 429','anti-bot challenge','login required')):return 'source_access_blocked'
    if any(x in text for x in ('timed out','timeout','getaddrinfo failed','failed to resolve','name or service not known','connection refused','network is unreachable')):return 'network_timeout'
    if any(x in text for x in ('unsupported url','url_not_public_http','url_private_address','url_port_not_allowed','network_peer_denied')):return 'unsupported_url'
    if any(x in text for x in ('no_downloadable_formats','no video formats','requested format is not available','only images are available')):return 'no_downloadable_formats'
    return 'extractor_failed'
