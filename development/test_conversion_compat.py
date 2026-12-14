"""Video conversion compatibility regressions found by the 21-format x 16-source matrix.

Runs the Modern app's own conversion worker on a hidden window. Set
SCS_TEST_FFMPEG_DIR to a folder with ffmpeg.exe/ffprobe.exe (for example the
packaged app's _internal\\bin) to check the FFmpeg users actually get.
"""
import json, os, subprocess, sys, tempfile, threading, traceback
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
OUT = Path(tempfile.mkdtemp(prefix='scs-convert-compat-'))
os.environ.update(SCS_DEV_STATE_DIR=str(OUT / 'state'), APPDATA=str(OUT / 'roaming'), LOCALAPPDATA=str(OUT / 'local'))
import runtime_paths
if os.environ.get('SCS_TEST_FFMPEG_DIR'):
    folder = Path(os.environ['SCS_TEST_FFMPEG_DIR'])
    runtime_paths.media_engine = lambda name: str(folder / (name + ('.exe' if os.name == 'nt' else '')))
from development.native_test_service import install
install(OUT)
import conversion_formats as cf
FF, FP = runtime_paths.media_engine('ffmpeg'), runtime_paths.media_engine('ffprobe')
failures = []


def check(label, condition, detail=''):
    print(('PASS ' if condition else 'FAIL ') + label + ('' if condition else f' :: {detail}'), flush=True)
    if not condition: failures.append((label, detail))


def make(name, *args):
    path = OUT / name
    subprocess.run([FF, '-v', 'error', '-y', *args, str(path)], check=True)
    return path


def video_stream(path):
    data = json.loads(subprocess.run([FP, '-v', 'error', '-show_streams', '-of', 'json', str(path)],
                                     capture_output=True, check=True).stdout)
    return next(s for s in data['streams'] if s['codec_type'] == 'video')


# --- pure helpers -------------------------------------------------------------
cmd = ['ffmpeg', '-i', 'in', '-c:v', 'libx264', '-f', 'mp4', 'out.mp4']
check('even size: even source unchanged', cf.even_dimensions(cmd, 640, 360) == cmd)
odd = cf.even_dimensions(cmd, 641, 361)
check('even size: odd source gets one scale before the output', odd[-3:-1] != cmd[-3:-1] and 'scale=trunc(iw/2)*2:trunc(ih/2)*2' in odd and odd[-1] == 'out.mp4', odd)
merged = cf.even_dimensions(['ffmpeg', '-i', 'in', '-vf', "scale='min(640,iw)':-2", 'o.3gp'], 641, 361)
check('even size: merges into an existing -vf', merged[merged.index('-vf') + 1].endswith(',scale=trunc(iw/2)*2:trunc(ih/2)*2'), merged)
copy = ['ffmpeg', '-i', 'in', '-c:v', 'copy', 'o.mkv']
check('even size: stream copy untouched', cf.even_dimensions(copy, 641, 361) == copy)
check('MPEG-2 audio resampled to 48 kHz', '-ar' in cf.VIDEO_TARGETS['MPEG-2 (DVD .mpg)'][4] and '48000' in cf.VIDEO_TARGETS['MPEG-2 (DVD .mpg)'][4])

# OGV is only offered when this FFmpeg's Theora output decodes.
cf._theora_works.cache_clear(); cf._ffmpeg_support.cache_clear()
works = cf._theora_works()
check(f'OGV offered exactly when Theora round-trips (works={works})', ('OGV (Theora)' in cf.available(cf.VIDEO)) == works)
original = cf._theora_works
cf._theora_works = lambda: False
check('OGV hidden when Theora output is undecodable', 'OGV (Theora)' not in cf.available(cf.VIDEO))
cf._theora_works = original

# --- through the app's own worker ---------------------------------------------
tenbit = make('tenbit.mkv', '-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=25:d=2', '-f', 'lavfi', '-i', 'sine=r=48000:d=2',
              '-c:v', 'libx265', '-pix_fmt', 'yuv420p10le', '-c:a', 'aac', '-shortest')
odd_src = make('odd.mp4', '-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=25:d=2', '-f', 'lavfi', '-i', 'sine=r=48000:d=2',
               '-vf', 'scale=641:361', '-c:v', 'libx264', '-pix_fmt', 'yuv444p', '-c:a', 'aac', '-shortest')
phone = make('phone.3gp', '-f', 'lavfi', '-i', 'testsrc2=s=352x288:r=15:d=2', '-f', 'lavfi', '-i', 'sine=r=8000:d=2',
             '-c:v', 'h263', '-c:a', 'libopencore_amrnb', '-ar', '8000', '-ac', '1', '-b:a', '12.2k', '-shortest') \
    if 'libopencore_amrnb' in cf._ffmpeg_support()[0] else \
    make('phone.mkv', '-f', 'lavfi', '-i', 'testsrc2=s=352x288:r=15:d=2', '-f', 'lavfi', '-i', 'sine=r=8000:d=2',
         '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'pcm_s16le', '-shortest')
sd = make('sd.mp4', '-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=25:d=2', '-f', 'lavfi', '-i', 'sine=r=48000:d=2',
          '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest')

import importlib.util
spec = importlib.util.spec_from_file_location('source_launcher', R / 'development/run_dev.py')
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
studio = module.studio
studio.ffmpeg_yolunu_getir = lambda: FF; studio.ffprobe_yolunu_getir = lambda: FP
from tkinter import messagebox
shown = []
for n in ('showerror', 'showwarning', 'showinfo'):
    setattr(messagebox, n, lambda *a, _n=n, **k: shown.append((_n, [str(x)[:200] for x in a])))
app = studio.ModernDownloaderStudio(); app.withdraw()


def convert(source, target, name):
    folder = OUT / name; folder.mkdir()
    result = app.donustur_worker(str(source), 'Video Dönüştür', target, False, '', str(folder), None) or {}
    return folder, result


def frame(path, w, h):
    return subprocess.run([FF, '-v', 'error', '-i', str(path), '-vf', f'select=eq(n\\,25),scale={w}:{h},format=rgb24',
                           '-fps_mode', 'passthrough', '-frames:v', '1', '-f', 'rawvideo', '-'], capture_output=True).stdout


def drive():
    try:
        for target in ('MP4 (Evrensel)', 'MOV (QuickTime)'):
            folder, res = convert(tenbit, target, 'tenbit-' + target[:3])
            v = video_stream(res['path']) if res.get('state') == 'completed' else {}
            check(f'{target}: 10-bit source gives playable 8-bit 4:2:0 H.264', v.get('pix_fmt') == 'yuv420p' and v.get('profile') in ('High', 'Main', 'Constrained Baseline'), v)
        for target in ('MP4 (H.265 / HEVC)', 'M4V (Apple)', 'MPEG-TS (.ts)', 'WMV (Windows Media)', 'FLV (Flash Video)', 'MP4 (Evrensel)'):
            if target not in app.combo_c_hedef_fmt._source_values and not cf.is_extra(cf.VIDEO, target) and target != 'MP4 (Evrensel)':
                continue
            folder, res = convert(odd_src, target, 'odd-' + ''.join(c for c in target if c.isalnum()))
            v = video_stream(res['path']) if res.get('state') == 'completed' else {}
            check(f'{target}: 641x361 source converts (to 640x360)', (v.get('width'), v.get('height')) == (640, 360), res)
        folder, res = convert(phone, 'MPEG-2 (DVD .mpg)', 'phone-mpeg2')
        check('MPEG-2: 8 kHz phone audio converts', res.get('state') == 'completed', res)
        folder, res = convert(sd, 'DNxHR (Kurgu Master)', 'dnxhr')
        ok = res.get('state') == 'completed'
        a, b = frame(sd, 640, 360), frame(res['path'], 640, 360) if ok else b''
        diff = sum(abs(x - y) for x, y in zip(a[::5], b[::5])) / max(1, len(a[::5])) if ok and len(a) == len(b) else 999
        check(f'DNxHR keeps colours of an untagged SD source (mean diff {diff:.1f})', diff < 4, res)
        # A failed validation must not leave the undecodable file next to the user's outputs.
        real = studio.donusturme_decodunu_dogrula
        def broken(*a, **k): raise RuntimeError('synthetic decode failure')
        studio.donusturme_decodunu_dogrula = broken
        try:
            folder, res = convert(sd, 'AVI', 'failed-avi')
        finally:
            studio.donusturme_decodunu_dogrula = real
        left = [p.name for p in folder.iterdir() if p.is_file()]
        check('failed conversion leaves no partial output file', res.get('state') == 'failed' and not left, (res, left))
    except Exception:
        failures.append(('exception', traceback.format_exc()))
    finally:
        app.after(0, app.quit)


threading.Thread(target=drive, daemon=True).start()
app.mainloop()
try: app.destroy()
except Exception: pass
print(json.dumps({'ffmpeg': FF, 'failures': failures}, ensure_ascii=False, indent=1))
print('CONVERSION_COMPAT_PASS' if not failures else 'CONVERSION_COMPAT_FAIL')
sys.exit(1 if failures else 0)
