"""New-version notice from the project's public GitHub Releases.

Reads only the public "latest release" metadata of RELEASE_REPOSITORY; sends
nothing about the user. The app never installs itself: the notice links to the
release page, where the signed installer can be downloaded.
"""
import json
import re
import urllib.request

from app_version import VERSION, RELEASE_REPOSITORY

TIMEOUT = 10


def parse(version):
    """'0.3.0-beta.2' -> (0, 3, 0, 0, 2); final releases sort after betas."""
    m = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta|rc)\.?(\d+))?', str(version).strip())
    if not m:
        return None
    major, minor, patch, stage, number = m.groups()
    rank = {'alpha': 0, 'beta': 1, 'rc': 2, None: 3}[stage]
    return int(major), int(minor), int(patch), rank, int(number or 0)


def newer(candidate, current=VERSION):
    a, b = parse(candidate), parse(current)
    return bool(a and b and a > b)


def latest(repository=RELEASE_REPOSITORY, include_prereleases=True, opener=None):
    """{'version', 'url', 'name'} of the newest release, or None."""
    if not repository or not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9._-]+', repository):
        return None
    url = f'https://api.github.com/repos/{repository}/releases?per_page=10'
    request = urllib.request.Request(url, headers={'User-Agent': 'CutSaveStudio-UpdateCheck', 'Accept': 'application/vnd.github+json'})
    opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler())
    with opener.open(request, timeout=TIMEOUT) as response:
        releases = json.loads(response.read(2_000_000))
    best = None
    for release in releases if isinstance(releases, list) else []:
        if release.get('draft') or (release.get('prerelease') and not include_prereleases):
            continue
        version = str(release.get('tag_name') or '').lstrip('v')
        if parse(version) and (best is None or parse(version) > parse(best['version'])):
            page = str(release.get('html_url') or '')
            if page.startswith(f'https://github.com/{repository}/releases/'):
                best = {'version': version, 'url': page, 'name': str(release.get('name') or version)[:120]}
    return best


def check():
    """Release info when a newer version exists, else None. Never raises."""
    try:
        release = latest()
    except Exception:
        return None
    return release if release and newer(release['version']) else None
