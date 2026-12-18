"""Desktop whole-video conversion runs one FFmpeg pass with progress, no frame index.

Before: a 10-minute 4K60 AV1 -> H.264 conversion waited 6-8 min on the exact
frame index before encoding started (hidden-desktop check, 18 Dec 2026).
Usage: python development/test_direct_transcode.py [SOURCE]
(SOURCE defaults to a generated 4 s clip; give a real AV1 file to time it.)
"""
import subprocess, sys, tempfile, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from runtime_paths import media_engine
from desktop_url_download import DesktopRenderer
from edit_engine import EditRenderer, probe
import web.download_finish as f
from web.download_api import DownloadSpec

work = Path(tempfile.mkdtemp(prefix='scs-direct-'))
if len(sys.argv) > 1:
    source = Path(sys.argv[1])
else:
    source = work / 'source.webm'
    subprocess.run([media_engine('ffmpeg'), '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=640x360:rate=30:duration=4',
                    '-f', 'lavfi', '-i', 'sine=duration=4', '-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8',
                    '-c:a', 'libopus', '-shortest', str(source)], check=True, capture_output=True)
calls = {'index': 0}
original = f.exact_source
def counting(*a, **k):
    calls['index'] += 1; return original(*a, **k)
f.exact_source = counting


def run(owner, name):
    folder = work / name; folder.mkdir()
    job = {'folder': folder}; seen = []
    spec = DownloadSpec(inspect_job='0' * 32, container='MP4', video_codec='H.264', audio_codec='AAC')
    import threading
    t = time.perf_counter()
    thread = threading.Thread(target=f.finish, args=(job, owner, source, spec)); thread.start()
    while thread.is_alive():
        if job.get('progress') is not None and (not seen or seen[-1] != job['progress']):
            seen.append(round(job['progress'], 3))
        time.sleep(0.05)
    return job, seen, time.perf_counter() - t


job, seen, seconds = run(DesktopRenderer(), 'desktop')
meta = probe(job['result_path'], DesktopRenderer())
video = next(s for s in meta['streams'] if s['codec_type'] == 'video')
assert job['result']['method'] == 'transcode', job['result']
assert calls['index'] == 0, 'desktop whole-video conversion must not build the frame index'
assert video['codec_name'] == 'h264', video
assert seen and seen[-1] == 1.0 and len(seen) >= 2, seen
print(f'PASS desktop transcode {seconds:.1f} s, progress samples {len(seen)} (first {seen[:3]}), index builds 0')
calls['index'] = 0
job, _, seconds = run(EditRenderer(), 'web')
assert job['result']['method'] == 'encode' and calls['index'] == 1, (job['result']['method'], calls)
print(f'PASS web/hosted path unchanged (exact index + render) {seconds:.1f} s')
