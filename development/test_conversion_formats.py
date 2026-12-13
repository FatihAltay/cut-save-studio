"""Every extra conversion target really encodes, decodes and has the expected streams."""
import json, shutil, subprocess, sys, tempfile, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
import conversion_formats as cf
from runtime_paths import media_engine
from PIL import Image

ff, fp = media_engine('ffmpeg'), media_engine('ffprobe')
tmp = Path(tempfile.mkdtemp(prefix='scs-convert-'))
video = tmp / 'source.mp4'; audio = tmp / 'source.wav'; image = tmp / 'source.png'
subprocess.run([ff, '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25:d=2', '-f', 'lavfi', '-i', 'sine=f=440:r=48000:d=2',
                '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(video)], check=True)
subprocess.run([ff, '-v', 'error', '-f', 'lavfi', '-i', 'sine=f=440:r=48000:d=2', '-ac', '2', str(audio)], check=True)
im = Image.new('RGBA', (130, 70), (20, 120, 220, 255)); im.paste((0, 0, 0, 0), (0, 0, 30, 30)); im.save(image)


def probe(path):
    out = subprocess.run([fp, '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)], capture_output=True, check=True).stdout
    return json.loads(out)


def decodes(path):
    return subprocess.run([ff, '-v', 'error', '-xerror', '-i', str(path), '-f', 'null', '-'], capture_output=True).returncode == 0


rows, failures = [], []
for category, source in ((cf.VIDEO, video), (cf.AUDIO, audio), (cf.EXTRACT, video)):
    for name in cf.available(category):
        started = time.perf_counter()
        try:
            out, cmd = cf.command(category, name, str(source), str(tmp), f'{category[:3]}_{len(rows)}', ff)
            result = subprocess.run(cmd, capture_output=True)
            assert result.returncode == 0, result.stderr.decode(errors='replace')[-300:]
            meta = probe(out); kinds = {s['codec_type'] for s in meta['streams']}
            k = cf.kind(name)
            if k == 'video':
                assert kinds == {'video', 'audio'}, kinds
            elif k == 'animated':
                assert kinds == {'video'} and int(next(s for s in meta['streams'])['width']) <= cf.ANIMATED_WIDTH, meta['streams']
            else:
                assert kinds == {'audio'}, kinds
            assert decodes(out), 'decode failed'
            rows.append({'category': category, 'target': name, 'ext': Path(out).suffix, 'bytes': Path(out).stat().st_size,
                         'codecs': sorted(s['codec_name'] for s in meta['streams']), 'seconds': round(time.perf_counter() - started, 2)})
        except Exception as exc:
            failures.append((category, name, str(exc)[:300]))

for name in cf.available(cf.IMAGE):
    out = tmp / f'image_{len(rows)}{cf.image_extension(name)}'
    try:
        warnings = cf.convert_image(str(image), str(out), name, ff)
        if name == 'JPEG XL':
            meta = probe(out); assert meta['streams'][0]['codec_name'] == 'jpegxl' and decodes(out)
        else:
            with Image.open(out) as check:
                check.load(); assert min(check.size) >= 4
        rows.append({'category': cf.IMAGE, 'target': name, 'ext': out.suffix, 'bytes': out.stat().st_size, 'warnings': warnings})
    except Exception as exc:
        failures.append((cf.IMAGE, name, str(exc)[:300]))

# Compression switches the quality factor to the requested bitrate.
out, cmd = cf.command(cf.VIDEO, 'MP4 (H.265 / HEVC)', str(video), str(tmp), 'compressed', ff, compress=True, target_kbps='300')
assert '-b:v' in cmd and '-crf' not in cmd and '300k' in cmd
try:
    cf.command(cf.AUDIO, 'MP4 (H.265 / HEVC)', str(audio), str(tmp), 'x', ff); failures.append(('guard', 'category', 'accepted'))
except ValueError:
    pass

(R / 'development/test-outputs').mkdir(parents=True, exist_ok=True)
report = R / 'development/test-outputs' / f'conversion-formats-{time.strftime("%Y%m%d-%H%M%S")}.json'
report.write_text(json.dumps({'rows': rows, 'failures': failures}, ensure_ascii=False, indent=2), encoding='utf-8')
shutil.rmtree(tmp, ignore_errors=True)
print(json.dumps({'passed': len(rows), 'failed': failures}, ensure_ascii=False))
assert not failures, failures
print('PASS every extra conversion target encodes and decodes')
