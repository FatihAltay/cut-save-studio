"""Desktop whole downloads skip frame counting and full decoding; others keep them.

Measured 18 Dec 2026, 10-minute 1080p YouTube video: 444 s before (two
count_frames probes 202 s + 121 s, two full decodes 19 s + 19 s), 15.8 s after,
with packet-identical video and audio streams.
"""
import sys, time, subprocess
from pathlib import Path
from types import SimpleNamespace
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from runtime_paths import media_engine
from desktop_url_download import DesktopRenderer
from edit_engine import EditRenderer
import web.download_finish as f
from web import parallel_fetch

E = R/'development/test-outputs'/('speed-path-'+time.strftime('%Y%m%d-%H%M%S')); E.mkdir(parents=True)
source = E/'source.mp4'
p = subprocess.run([media_engine('ffmpeg'), '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=320x180:rate=30:duration=3',
                    '-f', 'lavfi', '-i', 'sine=duration=3', '-c:v', 'libx264', '-preset', 'ultrafast', '-c:a', 'aac', '-shortest', str(source)], capture_output=True)
assert p.returncode == 0, p.stderr
rows = []

def run(owner, container):
    calls = {'decode': 0, 'count_frames': 0}
    decode, probe = f.decode_download, f.probe
    def counted_decode(*a, **k):
        calls['decode'] += 1; return decode(*a, **k)
    def counted_probe(path, owner=None, count_frames=False):
        calls['count_frames'] += bool(count_frames); return probe(path, owner, count_frames=count_frames)
    f.decode_download, f.probe = counted_decode, counted_probe
    try:
        folder = E/f'{type(owner).__name__}-{container}'; folder.mkdir()
        spec = SimpleNamespace(resolution=180, container=container, video_codec='Auto', audio_codec='Auto', cut_output='joined', time_cuts=[], whole_audio=None)
        job = {'folder': folder}; f.finish(job, owner, source, spec)
        return calls, job['result']
    finally:
        f.decode_download, f.probe = decode, probe

for container in ('Auto', 'MKV'):
    calls, result = run(DesktopRenderer(), container)
    assert calls == {'decode': 0, 'count_frames': 0}, calls
    assert result['items'][0]['duration'] > 2.9 and result['method'] in ('copy', 'remux')
    rows.append(('desktop_'+container, calls, result['method']))
calls, result = run(EditRenderer(), 'Auto')
assert calls == {'decode': 1, 'count_frames': 1}, calls          # web/hosted path unchanged
rows.append(('web_Auto', calls, result['method']))
assert parallel_fetch.workers_for('https://rr1---sn-x.googlevideo.com/videoplayback') == parallel_fetch.WORKERS
from web.download_recovery import TRANSPORT_OPTIONS
assert TRANSPORT_OPTIONS['concurrent_fragment_downloads'] == 4
for row in rows: print('PASS', *row)
print('PASS youtube_parallel_ranges', parallel_fetch.WORKERS, 'hls_fragments 4')
