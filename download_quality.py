"""Resolution caps: prefer the best available below the user's ceiling."""
import re

RESOLUTIONS = ['Orijinal Tepe Kalite [★ En İyi]', '8K Ultra HD (4320p)',
               '4K Ultra HD (2160p)', '2K Quad HD (1440p)', 'Full HD (1080p)',
               'HD (720p)', 'SD (480p)', '360p', '144p']

def height_cap(label):
    match = re.search(r'(4320|2160|1440|1080|720|480|360|144)p', label)
    return int(match.group(1)) if match else None

def video_selector(label):
    cap = height_cap(label)
    limit = f'[height<={cap}]' if cap else ''
    # No unrestricted /best fallback: missing capped formats should fail clearly.
    return f'bestvideo{limit}+bestaudio/best{limit}'
