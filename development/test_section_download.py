"""Window-only cut export: windows, frame-exact remapping and identical rendered frames.

Synthetic local media stands in for a remote stream (FFmpeg reads it the same
way it reads a direct HTTP URL). The real network path is exercised separately
by development/live_free_edition.py.
"""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
import section_download as sd
from runtime_paths import media_engine
from desktop_url_download import DesktopRenderer
from web.download_api import DownloadSpec
from web.download_finish import finish

ff = media_engine('ffmpeg')
tmp = Path(tempfile.mkdtemp(prefix='scs-sections-'))
source = tmp / 'source.mp4'
# 90 s, 25 fps, keyframe every 2 s, every frame different (testsrc2 + moving tone).
subprocess.run([ff, '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25:d=90', '-f', 'lavfi',
                '-i', 'sine=f=440:r=48000:d=90', '-c:v', 'libx264', '-g', '50', '-pix_fmt', 'yuv420p',
                '-c:a', 'aac', '-shortest', str(source)], check=True)

# --- window planning
w = sd.windows_for([(10.0, 12.0), (20.0, 21.0), (70.0, 71.5)], 90.0)
assert w == [(9.0, 22.0), (69.0, 72.5)], w
assert sd.worthwhile(w, 90.0) and not sd.worthwhile([(0.0, 80.0)], 90.0)

cuts = [{'start_seconds': 10.0, 'end_seconds': 12.0}, {'start_seconds': 20.04, 'end_seconds': 21.0},
        {'start_seconds': 70.0, 'end_seconds': 71.48}]
spec = DownloadSpec(inspect_job='0' * 32, container='MP4', time_cuts=cuts, cut_output='joined').model_dump()
specs = [{'name': 'g_MP4', 'kind': 'video', 'spec': spec}]
owner = DesktopRenderer()
with patch('web.network_guard.validate_url', lambda url: None):
    result = sd.download_sections(lambda: [{'url': str(source), 'kind': 'av', 'protocol': 'file'}],
                                  specs, 90.0, tmp / 'sections', owner)
assert result, 'sections expected'
partial, remapped = result
assert partial.stat().st_size < source.stat().st_size * 0.5, (partial.stat().st_size, source.stat().st_size)


def frames_md5(path):
    out = subprocess.run([ff, '-v', 'error', '-i', str(path), '-map', '0:v:0', '-f', 'framemd5', '-'],
                         capture_output=True, check=True).stdout.decode()
    return [line.rsplit(',', 1)[-1].strip() for line in out.splitlines() if line and not line.startswith('#')]


def render(src, item):
    job = {'folder': Path(tempfile.mkdtemp(dir=tmp)), 'stage': 'render', 'progress': None}
    finish(job, DesktopRenderer(), src, DownloadSpec.model_validate(item['spec']))
    return job['result_path'], job['result']


full_path, full_result = render(source, specs[0])
part_path, part_result = render(partial, remapped[0])
a, b = frames_md5(full_path), frames_md5(part_path)
assert len(a) == len(b) == 50 + 24 + 37, (len(a), len(b))
assert a == b, 'section render must contain exactly the same frames as the full-source render'
print(json.dumps({'windows': w, 'partial_bytes': partial.stat().st_size, 'source_bytes': source.stat().st_size,
                  'frames': len(a), 'remapped': [c for c in remapped[0]['spec']['time_cuts']][:1]}, default=str))

# --- temporary 403 on one window: refetched with fresh URLs, other windows kept
real_fetch = sd.fetch_window; calls = {'resolve': 0, 'fetch': []}; refused = {'done': False}
def flaky_fetch(streams, start, end, target, owner):
    calls['fetch'].append((round(start, 1), streams[0]['url'].endswith('#2')))
    if start > 60 and not refused['done']:
        refused['done'] = True
        Path(str(target) + '.stderr.log').write_text('[https @ 0] HTTP error 403 Forbidden\nServer returned 403 Forbidden (access denied)', encoding='utf-8')
        Path(target).write_bytes(b'partial')
        raise ValueError('section_fetch_failed')
    return real_fetch(streams, start, end, target, owner)
def resolve_fresh():
    calls['resolve'] += 1
    return [{'url': str(source) + ('#2' if calls['resolve'] > 1 else ''), 'kind': 'av', 'protocol': 'file'}]
retries = []
with patch('web.network_guard.validate_url', lambda url: None), patch.object(sd, 'fetch_window', flaky_fetch), \
        patch.object(sd, '_input', lambda stream, s, e: ['-protocol_whitelist', sd.PROTOCOLS, '-ss', f'{s:.3f}', '-to', f'{e:.3f}', '-i', stream['url'].split('#')[0]]):
    again = sd.download_sections(resolve_fresh, specs, 90.0, tmp / 'retry', owner, retried=lambda n, d: retries.append((n, d)), sleep=lambda x: None)
assert again and calls['resolve'] == 2 and retries == [(1, 2.0)], (calls, retries)
assert sorted(calls['fetch']) == [(9.0, False), (69.0, False), (69.0, True)], calls['fetch']   # only the refused window again
c, d = frames_md5(render(again[0], again[1][0])[0]), a
assert c == d, 'retried section render differs'

# --- a non-403 failure is not retried
def broken_fetch(streams, start, end, target, owner):
    Path(str(target) + '.stderr.log').write_text('Invalid data found when processing input', encoding='utf-8'); raise ValueError('section_fetch_failed')
with patch.object(sd, 'fetch_window', broken_fetch):
    try:
        sd.download_sections(resolve_fresh, specs, 90.0, tmp / 'broken', owner, sleep=lambda x: None); raise AssertionError('should fail')
    except ValueError:
        pass
shutil.rmtree(tmp, ignore_errors=True)
print('PASS window planning, frame-exact remap, identical rendered frames, 403 window retry')
