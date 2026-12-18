"""GPU encoding is automatic, cached, and falls back to the CPU when it fails.

1. No setting file -> automatic (on); the user's explicit off/on is kept.
2. Verification runs once per FFmpeg build and is cached on disk.
3. A GPU encoder that fails mid-render (h264_amf on a PC without AMD) is
   marked broken, and both the editor export and the whole-download
   conversion finish on the CPU with a valid H.264 file.
Usage: python development/test_hardware_encoding_auto.py
"""
import json, os, subprocess, sys, tempfile, threading
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
os.environ.pop('SCS_HARDWARE_ENCODING', None)
import hardware_encoding as hw

E = Path(tempfile.mkdtemp(prefix='scs-hw-auto-'))
hw._preference = lambda name: E / 'prefs' / name

# 1 -- automatic by default, explicit choice kept
assert hw.setting() is None and hw.enabled() is True
hw.set_enabled(False); assert hw.setting() is False and hw.enabled() is False
hw.set_enabled(True); assert hw.setting() is True and hw.enabled() is True
(E / 'prefs' / 'hardware-encoding.json').write_text('{"enabled": "yes"}', encoding='utf-8')
assert hw.setting() is None and hw.enabled() is True          # unreadable value -> automatic
(E / 'prefs' / 'hardware-encoding.json').unlink()
os.environ['SCS_HARDWARE_ENCODING'] = '0'; assert not hw.enabled(); del os.environ['SCS_HARDWARE_ENCODING']
print('PASS automatic_default')

# 2 -- verified once per FFmpeg build, then read from the cache
trials = []
real_trial, real_key = hw._trial, hw._build_key
hw._trial = lambda name: trials.append(name) or name in ('h264_nvenc', 'hevc_qsv', 'av1_nvenc')
hw._build_key = lambda: 'ffmpeg-A'
hw._verified = None
FOUND = {'H.264': 'h264_nvenc', 'H.265': 'hevc_qsv', 'AV1': 'av1_nvenc'}
assert hw.available() == FOUND and len(trials) == 9, trials
cached = json.loads((E / 'prefs' / 'hardware-encoders.json').read_text(encoding='utf-8'))
assert cached == {'ffmpeg': 'ffmpeg-A', 'encoders': FOUND}, cached
hw._verified = None; trials.clear()
assert hw.available() == FOUND and trials == []
hw._build_key = lambda: 'ffmpeg-B'                              # new FFmpeg build: verify again
hw._verified = None; trials.clear(); hw.available(); assert len(trials) == 9
assert 'av1_nvenc' in real_key() and 'h264_nvenc' in real_key()  # candidate list is part of the key
hw.mark_broken('h264_nvenc')
assert hw.available() == {'H.265': 'hevc_qsv', 'AV1': 'av1_nvenc'} and not (E / 'prefs' / 'hardware-encoders.json').exists()
hw._broken.clear()
hw.warm()                                                       # already verified: nothing to start
assert not any(t.name == 'hardware-encoding-warm' for t in threading.enumerate())
hw._trial, hw._build_key = real_trial, real_key
print('PASS verified_once_cached')

# 3 -- a failing GPU encoder falls back to the CPU (editor export and download conversion)
from runtime_paths import media_engine
from edit_engine import EditRenderer, probe, source_from_index
from edit_models import EditPlan, EditOutput, EditClip
from frame_extract import prepare_source
ff, fp = media_engine('ffmpeg'), media_engine('ffprobe')
assert not real_trial('h264_amf'), 'this check needs a PC where h264_amf does not work'
source_path = E / 'source.mkv'
made = subprocess.run([ff, '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=320x180:rate=30:duration=2',
                       '-f', 'lavfi', '-i', 'sine=duration=2', '-c:v', 'libx264', '-preset', 'ultrafast',
                       '-c:a', 'aac', '-shortest', str(source_path)], capture_output=True)
assert made.returncode == 0, made.stderr
hw._verified = {'H.264': 'h264_amf'}                            # pretend it was verified
job = prepare_source(source_path, ff, fp, E / 'index'); assert job['ready'].wait(60) and not job['error'], job['error']
index = job['source']; assert index.index_done.wait(60) and not index.index_error, index.index_error
source = source_from_index(index, 's')
plan = EditPlan((source,), (EditClip(source.id, 0, len(source.pts)),), EditOutput(container='MP4', video_codec='H.264', audio_codec='AAC'))
report = EditRenderer().render(plan, E / 'out', 'fallback')
assert report['status'] == 'PASS' and report['gpu_fallback'] == 'h264_amf', report.get('status')
assert 'h264_amf' not in report['command'] and 'libx264' in report['command']
video = next(s for s in probe(report['path'], EditRenderer())['streams'] if s['codec_type'] == 'video')
assert video['codec_name'] == 'h264'
print('PASS editor_export_gpu_fallback')

hw._broken.clear(); hw._verified = {'H.264': 'h264_amf'}
from web import direct_transcode
from desktop_url_download import DesktopRenderer
folder = E / 'direct'; folder.mkdir()
seen = []
metadata = {'duration': 2.0, 'has_audio': True, 'width': 320, 'audio_codec': 'aac'}
result = direct_transcode.transcode(source_path, folder, 'MP4', 'H.264', 'AAC', metadata, DesktopRenderer(), seen.append)
assert 'h264_amf' in hw._broken and seen[-1] == 1.0 and 0.0 in seen, seen
video = next(s for s in probe(result, DesktopRenderer())['streams'] if s['codec_type'] == 'video')
assert video['codec_name'] == 'h264'
print('PASS download_conversion_gpu_fallback')
print('HARDWARE_ENCODING_AUTO_PASS')
