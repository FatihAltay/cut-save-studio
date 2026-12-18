"""Supported sites shown in the Modern "Siteler" tab.

POPULAR is the hand-ordered list (most used first) of sites with a working
yt-dlp extractor. Each entry: (display name, Simple Icons slug or None,
yt-dlp extractor name prefix). A None slug is drawn as an initials tile.

The generated catalog (assets/shared/sites/sites.json, made by
development/make_site_catalog.py) adds brand colours and every other site
yt-dlp supports, without adult sites.
"""
import json
from pathlib import Path

POPULAR = (
    ('YouTube', 'youtube', 'youtube'), ('TikTok', 'tiktok', 'tiktok'), ('Instagram', 'instagram', 'instagram'),
    ('Facebook', 'facebook', 'facebook'), ('X (Twitter)', 'x', 'twitter'), ('Reddit', 'reddit', 'reddit'),
    ('Twitch', 'twitch', 'twitch'), ('Pinterest', 'pinterest', 'pinterest'), ('Vimeo', 'vimeo', 'vimeo'),
    ('SoundCloud', 'soundcloud', 'soundcloud'), ('Dailymotion', 'dailymotion', 'dailymotion'),
    ('Bilibili', 'bilibili', 'bilibili'), ('VK', 'vk', 'vk'), ('LinkedIn', None, 'linkedin'),
    ('Snapchat', 'snapchat', 'snapchat'), ('Bluesky', 'bluesky', 'bluesky'), ('Tumblr', 'tumblr', 'tumblr'),
    ('Kick', 'kick', 'kick'), ('Rumble', 'rumble', 'rumble'), ('Imgur', 'imgur', 'imgur'), ('9GAG', '9gag', '9gag'),
    ('Bandcamp', 'bandcamp', 'bandcamp'), ('Mixcloud', 'mixcloud', 'mixcloud'),
    ('Odnoklassniki', 'odnoklassniki', 'odnoklassniki'), ('niconico', 'niconico', 'niconico'), ('TED', 'ted', 'ted'),
    ('Weibo', None, 'weibo'), ('Douyin', None, 'douyin'), ('Xiaohongshu', 'xiaohongshu', 'xiaohongshu'),
    ('Youku', None, 'youku'), ('iQIYI', None, 'iqiyi'), ('Streamable', None, 'streamable'), ('BBC', None, 'bbc'),
    ('CNN', 'cnn', 'cnn'), ('NBC', 'nbc', 'nbc'), ('CBS', 'cbs', 'cbs'), ('ZDF', 'zdf', 'zdf'), ('ARD', None, 'ard'),
    ('Arte', None, 'arte'), ('Rutube', None, 'rutube'), ('Telegram', 'telegram', 'telegram'),
    ('Internet Archive', 'internetarchive', 'archive.org'), ('Odysee', 'odysee', 'lbry'),
    ('PeerTube', 'peertube', 'peertube'), ('Patreon', 'patreon', 'patreon'), ('Substack', 'substack', 'substack'),
    ('Floatplane', 'floatplane', 'floatplane'), ('Loom', 'loom', 'loom'), ('Kakao', 'kakao', 'kakao'),
    ('Steam', 'steam', 'steam'), ('Dropbox', 'dropbox', 'dropbox'), ('Google Drive', 'googledrive', 'googledrive'),
    ('Coub', None, 'coub'), ('BitChute', None, 'bitchute'), ('TRT', None, 'trt'), ('puhutv', None, 'puhutv'),
)

FOLDER = 'assets/shared/sites'


def catalog():
    """{'popular': [{name, slug, hex}], 'others': [name, ...]} from the generated file."""
    from runtime_paths import asset
    return json.loads(asset(FOLDER + '/sites.json').read_text(encoding='utf-8'))


def logo_path(slug):
    from runtime_paths import asset
    return asset(f'{FOLDER}/{slug}.png')


def initials(name):
    """Letters for sites without a logo: 'BBC' -> 'BBC', 'Internet Archive' -> 'IA', 'puhutv' -> 'PU'."""
    if len(name) <= 3:
        return name.upper()
    words = [w for w in name.replace('(', ' ').split() if w[:1].isalnum()]
    if len(words) >= 2:
        return (words[0][0] + words[1][0]).upper()
    return name[:2].upper()
