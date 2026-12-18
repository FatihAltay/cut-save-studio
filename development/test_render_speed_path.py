"""Renders use the whole machine and decode their output once, not twice.

Measured 18 Dec 2026 on a 20-core/28-thread desktop, 63 s of 1080p60:
  H.264 export 70.0 s -> 19.6 s (encode 58.7 -> 16.6, validation 11.1 -> 2.9)
  VP9   export 79.8 s -> 34.1 s
  frame index (ffprobe -show_frames) 6.6 s -> 1.6 s, identical timestamps
The old limits ('-threads 2', '-filter_complex_threads 1') came from the hosted
service; SCS_RENDER_THREADS=2 restores them.
"""
import json, os, subprocess, sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
E = R/'development/test-outputs'/('render-speed-'+time.strftime('%Y%m%d-%H%M%S')); E.mkdir(parents=True)
os.environ.update(SCS_DATA_DIR=str(E/'data'), SCS_DEV_STATE_DIR=str(E/'state'), LOCALAPPDATA=str(E/'local'), APPDATA=str(E/'roaming'))
os.environ.pop('SCS_RENDER_THREADS', None)
from runtime_paths import media_engine
import edit_engine
from edit_engine import EditRenderer, render_command, render_threads, source_from_index, probe
from edit_models import EditPlan, EditOutput, EditClip
from frame_extract import prepare_source
from media_validation import decode_media
import codec_options

ff, fp = media_engine('ffmpeg'), media_engine('ffprobe')
source_path = E/'source.mkv'
made = subprocess.run([ff, '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=320x180:rate=30:duration=3',
                       '-f', 'lavfi', '-i', 'sine=duration=3', '-c:v', 'libx264', '-preset', 'ultrafast',
                       '-c:a', 'aac', '-shortest', str(source_path)], capture_output=True)
assert made.returncode == 0, made.stderr

# 1 -- thread policy
decode, encode, graph = render_threads()
assert encode == 0 and graph == 0 and 2 <= decode <= 8, (decode, encode, graph)
assert render_threads(100)[0] == 2                                  # many sources: small decoders
os.environ['SCS_RENDER_THREADS'] = '2'
assert render_threads() == (2, 2, 1)                                # the old fixed limit, on request
os.environ.pop('SCS_RENDER_THREADS')
print('PASS thread_policy', render_threads())

# 2 -- the frame index decodes on several threads and is unchanged
job = prepare_source(source_path, ff, fp, E/'index'); assert job['ready'].wait(60) and not job['error'], job['error']
index = job['source']; assert index.index_done.wait(60) and not index.index_error, index.index_error
logged = next(json.loads(p.read_text(encoding='utf-8')) for p in (E/'index').glob('*-index.json'))
assert '-threads' in logged['command'] and int(logged['command'][logged['command'].index('-threads')+1]) >= 2
single = subprocess.run([fp, '-v', 'error', '-threads', '1', '-select_streams', 'v:0', '-show_frames', '-show_entries',
                         'frame=best_effort_timestamp_time', '-of', 'csv=p=0', str(source_path)], capture_output=True, text=True)
def stamps(text):
    found = []                      # same parsing as FrameSource: side-data lines are not numbers
    for line in text.splitlines():
        try: found.append(float(line.split(',')[0].strip()))
        except ValueError: pass
    return found
assert stamps(single.stdout) == list(index.timestamps) and len(index.timestamps) == 90
print('PASS threaded_index_identical', len(index.timestamps))

# 3 -- render commands carry no two-thread limit; VP9 uses row multithreading
source = source_from_index(index, 's')
def plan(codec='H.264', container='MP4', audio='AAC'):
    return EditPlan((source,), (EditClip(source.id, 0, len(source.pts)),), EditOutput(container=container, video_codec=codec, audio_codec=audio))
def values(command, option):
    return [command[i+1] for i, x in enumerate(command) if x == option]
command = render_command(plan(), E/'x.mp4')
assert values(command, '-threads') == [str(decode), '0'], values(command, '-threads')
assert values(command, '-filter_complex_threads') == ['0']
vp9 = render_command(plan('VP9', 'WebM', 'Opus'), E/'x.webm')
assert values(vp9, '-row-mt') == ['1'] and values(vp9, '-threads')[-1] == '0'
os.environ['SCS_RENDER_THREADS'] = '2'
assert values(render_command(plan(), E/'x.mp4'), '-threads') == ['2', '2']
os.environ.pop('SCS_RENDER_THREADS')
print('PASS render_command_threads')

# 3b -- encoder options come from one helper shared with web.direct_transcode
from edit_engine import encoder_arguments
expected = {
 'H.264': ['-b:v', '8000k', '-preset', 'fast'],
 'H.265': ['-b:v', '8000k', '-preset', 'fast'],
 'VP9': ['-b:v', '8000k', '-deadline', 'realtime', '-cpu-used', '5', '-row-mt', '1'],
 'VP8': ['-b:v', '8000k', '-deadline', 'realtime', '-cpu-used', '5'],
 'AV1': ['-b:v', '8000k', '-preset', '10'],              # SVT-AV1 (bundled FFmpeg has it)
 'ProRes HQ': ['-profile:v', '3'],
 'MJPEG': ['-q:v', '3'],
}
for codec, args in expected.items():
    assert encoder_arguments(codec, 8000, 1920) == args, (codec, encoder_arguments(codec, 8000, 1920))
assert encoder_arguments('VP9', 0)[:2] == ['-b:v', '0k']   # 0 keeps meaning constant quality
assert '-b:v' not in encoder_arguments('H.264', None)
# No bitrate chosen (a whole download converted): constant quality.
assert encoder_arguments('H.264', None, 1920) == ['-crf', '18', '-preset', 'fast']
assert encoder_arguments('H.264', None, 3840) == ['-crf', '18', '-preset', 'veryfast']
assert encoder_arguments('H.265', None, 3840) == ['-crf', '22', '-preset', 'fast']
assert encoder_arguments('VP9', None)[:1] == ['-deadline'] and '-crf' not in encoder_arguments('VP9', None)
assert encoder_arguments('ProRes HQ', None) == ['-profile:v', '3']
assert edit_engine.video_encoder('AV1') == 'libsvtav1' and edit_engine.video_encoder('VP9') == 'libvpx-vp9'
assert encoder_arguments('AV1', None) == ['-crf', '32', '-preset', '10']
assert values(encoder_arguments('VP9', 8000, 3840), '-cpu-used') == ['8']   # 4K VP9: faster realtime
assert values(encoder_arguments('VP9', 8000, 1920), '-cpu-used') == ['5']
assert values(encoder_arguments('VP8', 8000, 3840), '-cpu-used') == ['5']
saved_encoders = dict(edit_engine._encoder_cache)
edit_engine._encoder_cache[media_engine('ffmpeg')] = {'libaom-av1', 'libx264'}      # FFmpeg without SVT-AV1
assert edit_engine.video_encoder('AV1') == 'libaom-av1'
assert encoder_arguments('AV1', 8000) == ['-b:v', '8000k', '-cpu-used', '6', '-row-mt', '1']
assert encoder_arguments('AV1', None) == ['-cpu-used', '6', '-row-mt', '1']
edit_engine._encoder_cache.clear(); edit_engine._encoder_cache.update(saved_encoders)
os.environ['SCS_HARDWARE_ENCODING'] = '0'      # CPU command shape below
h264 = render_command(plan(), E/'x.mp4')
del os.environ['SCS_HARDWARE_ENCODING']
start = h264.index('-pix_fmt') + 2
assert h264[start:start+len(expected['H.264'])] == ['-b:v', f"{plan().output.video_bitrate}k", '-preset', 'fast'], h264[start:start+6]
assert values(h264, '-x264-params') and values(vp9, '-deadline') == ['realtime']
# 4K H.264 uses veryfast; 4K H.265, 1080p and below keep fast.
assert values(encoder_arguments('H.264', 8000, 3840), '-preset') == ['veryfast']
assert values(encoder_arguments('H.264', 8000, 3000), '-preset') == ['veryfast']
assert values(encoder_arguments('H.264', 8000, 2560), '-preset') == ['fast']
assert values(encoder_arguments('H.264', 8000), '-preset') == ['fast']
assert values(encoder_arguments('H.265', 8000, 3840), '-preset') == ['fast']
import hardware_encoding
saved = hardware_encoding.enabled, hardware_encoding.available
try:
    hardware_encoding.enabled = lambda: True
    hardware_encoding.available = lambda: {'H.264': 'h264_nvenc'}
    gpu = hardware_encoding.apply(['ffmpeg', '-c:v', 'libx264', *encoder_arguments('H.264', 8000, 3840), 'o.mp4'], 'H.264')
    assert values(gpu, '-preset') == ['p2'] and 'veryfast' not in gpu and values(gpu, '-c:v') == ['h264_nvenc'], gpu
    assert values(gpu, '-b:v') == ['8000k'] and '-cq' not in gpu, gpu          # chosen bitrate kept
    gpu = hardware_encoding.apply(['ffmpeg', '-c:v', 'libx264', *encoder_arguments('H.264', None, 3840), 'o.mp4'], 'H.264')
    assert gpu == ['ffmpeg', '-c:v', 'h264_nvenc', '-rc', 'vbr', '-cq', '23', '-b:v', '0', '-spatial-aq', '1',
                   '-preset', 'p2', 'o.mp4'], gpu
    hardware_encoding.available = lambda: {'H.265': 'hevc_qsv'}
    gpu = hardware_encoding.apply(['ffmpeg', '-c:v', 'libx265', *encoder_arguments('H.265', None, 1920), 'o.mp4'], 'H.265')
    assert gpu == ['ffmpeg', '-c:v', 'hevc_qsv', '-global_quality', '27', '-preset', 'veryfast', 'o.mp4'], gpu
    assert hardware_encoding.encoder_in(gpu) == 'hevc_qsv' and hardware_encoding.encoder_in(['-c:v', 'libx264']) is None
    hardware_encoding.available = lambda: {'AV1': 'av1_nvenc'}
    gpu = hardware_encoding.apply(['ffmpeg', '-c:v', 'libsvtav1', *encoder_arguments('AV1', 8000), 'o.mkv'], 'AV1')
    assert gpu == ['ffmpeg', '-c:v', 'av1_nvenc', '-b:v', '8000k', '-preset', 'p2', 'o.mkv'], gpu
    gpu = hardware_encoding.apply(['ffmpeg', '-c:v', 'libaom-av1', '-cpu-used', '6', '-row-mt', '1', 'o.mkv'], 'AV1')
    assert gpu == ['ffmpeg', '-c:v', 'av1_nvenc', 'o.mkv'], gpu
    gpu = hardware_encoding.apply(['ffmpeg', '-c:v', 'libsvtav1', *encoder_arguments('AV1', None), 'o.mkv'], 'AV1')
    assert gpu == ['ffmpeg', '-c:v', 'av1_nvenc', '-rc', 'vbr', '-cq', '30', '-b:v', '0', '-spatial-aq', '1', '-preset', 'p2', 'o.mkv'], gpu
finally:
    hardware_encoding.enabled, hardware_encoding.available = saved
print('PASS encoder_arguments_shared')

# 4 -- one decode of the output: it validates and counts frames
calls = {'count_frames': 0, 'decode': 0}
real_probe, real_decode = edit_engine.probe, decode_media
def counting_probe(path, owner=None, count_frames=False):
    calls['count_frames'] += bool(count_frames); return real_probe(path, owner, count_frames=count_frames)
import media_validation
def counting_decode(*a, **k):
    calls['decode'] += 1; return real_decode(*a, **k)
edit_engine.probe, media_validation.decode_media = counting_probe, counting_decode
try:
    for codec, container, audio in (('H.264', 'MP4', 'AAC'), ('VP9', 'WebM', 'Opus')):
        result = EditRenderer().render(plan(codec, container, audio), E, 'speed-'+container)
        video = next(s for s in result['probe']['streams'] if s['codec_type'] == 'video')
        assert result['status'] == 'PASS' and int(video['nb_read_frames']) == len(source.pts), (result['status'], video.get('nb_read_frames'))
        counted = json.loads(subprocess.run([fp, '-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_streams', '-of', 'json',
                                             result['path']], capture_output=True, check=True).stdout)['streams'][0]
        assert int(counted['nb_read_frames']) == len(source.pts)        # independent count agrees
finally:
    edit_engine.probe, media_validation.decode_media = real_probe, real_decode
assert calls == {'count_frames': 0, 'decode': 2}, calls
print('PASS single_decode_validation', calls)

# 5 -- a damaged output still fails the single pass
broken = E/'broken.mp4'; good = next(E.glob('*speed-MP4*.mp4')); data = bytearray(good.read_bytes())
middle = len(data)//2
for i in range(middle, middle+4000): data[i] = 0xFF
broken.write_bytes(data)
owner = EditRenderer()
checked = decode_media(broken, owner, log_prefix=E/'broken', count_frames=True)
assert checked.returncode != 0 or checked.frames != len(source.pts), (checked.returncode, checked.frames)
print('PASS damaged_output_rejected', checked.returncode, checked.frames)

# 6 -- an owner with its own counted pass (hosted compression) keeps it
class Hosted(EditRenderer):
    counted = 0
    def probe_with_progress(self, path):
        Hosted.counted += 1
        return real_probe(path, None, count_frames=True)
hosted = Hosted().render(plan(), E, 'hosted')
assert hosted['status'] == 'PASS' and Hosted.counted == 1
print('PASS hosted_owner_keeps_counted_probe')

# 7 -- Convert tab encoder options: no thread limit, VP9 row multithreading
base = ['ffmpeg', '-y', '-i', 'in.mp4', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-c:a', 'aac', '-b:a', '192k', '-threads', '2', 'out.mp4']
chosen = codec_options.apply_codecs(base, {'container': 'MP4', 'video': 'H.264', 'audio': 'AAC', 'bitrate': '192', 'video_bitrate': ''})
assert '-threads' not in chosen and chosen[chosen.index('-preset')+1] == 'fast', chosen
webm = codec_options.apply_codecs(['ffmpeg', '-y', '-i', 'in.mp4', '-c:v', 'libvpx-vp9', '-c:a', 'libopus', 'out.webm'],
                                  {'container': 'WebM', 'video': 'VP9', 'audio': 'Opus', 'bitrate': '128', 'video_bitrate': ''})
assert webm[webm.index('-row-mt')+1] == '1' and '-threads' not in webm, webm
print('PASS convert_codec_options')
print('RENDER_SPEED_PATH_PASS')
