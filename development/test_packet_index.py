"""Desktop cut index from demuxed packets equals the decoded frame index.

Before: a cut of a 10-minute 4K60 AV1 download first decoded every frame only
to read its time: 937 s. The packet index reads the same 38074 times in 1.1 s
(18 Dec 2026, scratchpad compare). Hosted jobs still decode.
Usage: python development/test_packet_index.py [EXTRA_SOURCE ...]
"""
import subprocess, sys, tempfile, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from runtime_paths import media_engine
from desktop_url_download import DesktopRenderer
from edit_engine import EditRenderer
import web.media as m

work = Path(tempfile.mkdtemp(prefix='scs-packet-index-'))
ff = media_engine('ffmpeg')
def make(name, *args):
    path = work / name
    subprocess.run([ff, '-v', 'error', *args, str(path)], check=True, capture_output=True)
    return path
sources = [
    make('bframes.mp4', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=30000/1001:d=6', '-f', 'lavfi', '-i', 'sine=d=6',
         '-c:v', 'libx264', '-bf', '3', '-c:a', 'aac', '-shortest'),
    make('vp9.webm', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25:d=6', '-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8'),
]
sources.append(make('bframes.mkv', '-i', str(sources[0]), '-c', 'copy'))
sources += [Path(p) for p in sys.argv[1:]]

for source in sources:
    desktop = DesktopRenderer()
    metadata = m.inspect(source, desktop, max_pixels=7680*4320, enforce_upload_size=False)
    t = time.perf_counter(); fast = m.exact_source(source, desktop, metadata); fast_s = time.perf_counter() - t
    t = time.perf_counter(); full = m.exact_source(source, EditRenderer(), metadata); full_s = time.perf_counter() - t
    assert len(fast.pts) == len(full.pts), (source.name, len(fast.pts), len(full.pts))
    assert all(abs(a - b) < 1e-6 for a, b in zip(fast.pts, full.pts)), source.name
    assert abs(fast.end_pts - full.end_pts) < 1e-3, (source.name, fast.end_pts, full.end_pts)
    print(f'{source.name}: {len(fast.pts)} frames, packets {fast_s:.2f} s, decoded {full_s:.2f} s')

# Any doubt falls back to the decoded index (here: metadata length disagrees).
desktop = DesktopRenderer()
metadata = m.inspect(sources[0], desktop, max_pixels=7680*4320, enforce_upload_size=False)
assert m._packet_index(sources[0], desktop, {**metadata, 'duration': metadata['duration'] + 5}) is None
assert len(m.exact_source(sources[0], desktop, {**metadata, 'duration': metadata['duration'] + 5}).pts) == 179
print('PASS packet index')
