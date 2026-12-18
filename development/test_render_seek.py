"""A late cut seeks on input instead of decoding the file from its start.

The same cut is rendered twice from the same index: with the input seek
(edit_engine.seek_positions) and with the old frame-count trim from frame 0.
Both outputs must have the same frame count and identical decoded frames
(framemd5 of every video frame), and the seek must not be slower.
A cut from the start and a source cut twice keep the old command.
Usage: python development/test_render_seek.py [SOURCE START_S LENGTH_S]
(default: a generated 120 s 60 fps clip cut at 100-102 s; give a long 4K60
file, e.g. 480 10, to time a real case.)
"""
import hashlib, os, subprocess, sys, tempfile, time
from dataclasses import replace
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
os.environ['SCS_HARDWARE_ENCODING'] = '0'      # x264: same input -> same frames
from runtime_paths import media_engine
import edit_engine
from edit_engine import EditRenderer, render_command, source_from_index
from edit_models import EditPlan, EditOutput, EditClip
from frame_extract import prepare_source

ff, fp = media_engine('ffmpeg'), media_engine('ffprobe')
E = Path(tempfile.mkdtemp(prefix='scs-seek-'))
if len(sys.argv) > 3:
    source_path, start_s, length_s = Path(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
else:
    source_path, start_s, length_s = E / 'long.mp4', 100.0, 2.0
    made = subprocess.run([ff, '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=320x180:rate=60:duration=120',
                           '-f', 'lavfi', '-i', 'sine=frequency=440:duration=120', '-c:v', 'libx264', '-preset', 'ultrafast',
                           '-g', '120', '-bf', '2', '-c:a', 'aac', '-shortest', str(source_path)], capture_output=True)
    assert made.returncode == 0, made.stderr

t = time.perf_counter()
job = prepare_source(source_path, ff, fp, E / 'index'); assert job['ready'].wait(600) and not job['error'], job['error']
index = job['source']; assert index.index_done.wait(3600) and not index.index_error, index.index_error
source = source_from_index(index, 's')
print(f'index {len(source.pts)} frames {time.perf_counter() - t:.1f} s')
first = next(i for i, p in enumerate(source.pts) if p - source.pts[0] >= start_s)
last = next((i for i, p in enumerate(source.pts) if p - source.pts[0] >= start_s + length_s), len(source.pts))
plan = EditPlan((source,), (EditClip(source.id, first, last),), EditOutput(container='MP4', video_codec='H.264', audio_codec='AAC'))

seek_cmd = render_command(plan, E / 'x.mp4')
assert '-ss' in seek_cmd and 'trim=start=' in seek_cmd[seek_cmd.index('-filter_complex') + 1], seek_cmd
# A cut from the start, and a source cut twice, keep the old command.
early = replace(plan, clips=(EditClip(source.id, 0, 60),))
twice = replace(plan, clips=(EditClip(source.id, first, first + 30), EditClip(source.id, first + 60, first + 90)))
for other in (early, twice):
    command = render_command(other, E / 'y.mp4')
    assert '-ss' not in command and 'trim=start_frame=' in command[command.index('-filter_complex') + 1]
print('PASS seek_only_for_one_late_cut')


def frames(path):
    out = subprocess.run([ff, '-v', 'error', '-i', str(path), '-map', '0:v:0', '-f', 'framemd5', '-'], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return [line.rsplit(',', 1)[-1].strip() for line in out.stdout.splitlines() if line and not line.startswith('#')]


def audio_md5(path):
    out = subprocess.run([ff, '-v', 'error', '-i', str(path), '-map', '0:a:0', '-f', 's16le', '-'], capture_output=True)
    assert out.returncode == 0
    return hashlib.md5(out.stdout).hexdigest(), len(out.stdout)


results = {}
for name, minimum in (('seek', edit_engine.SEEK_MIN), ('from_start', 1e12)):
    edit_engine.SEEK_MIN = minimum
    t = time.perf_counter()
    report = EditRenderer().render(plan, E / name, 'cut')
    results[name] = dict(seconds=time.perf_counter() - t, frames=frames(report['path']), audio=audio_md5(report['path']),
                         ss='-ss' in report['command'])
    print(f"{name}: {results[name]['seconds']:.1f} s, {len(results[name]['frames'])} frames, input seek {results[name]['ss']}")
seek, old = results['seek'], results['from_start']
assert seek['ss'] and not old['ss']
assert len(seek['frames']) == len(old['frames']) == last - first, (len(seek['frames']), len(old['frames']), last - first)
assert seek['frames'] == old['frames'], 'decoded frames differ'
print(f"PASS identical_frames {len(seek['frames'])} (first {seek['frames'][0][:8]}, last {seek['frames'][-1][:8]})")
same_audio = seek['audio'] == old['audio']
print(f"audio samples {seek['audio'][1]} vs {old['audio'][1]}, identical {same_audio}")
assert seek['audio'][1] == old['audio'][1]
print(f"PASS seek_faster {old['seconds']:.1f} s -> {seek['seconds']:.1f} s")
print('RENDER_SEEK_PASS')
