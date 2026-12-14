"""End-to-end through the Modern app's own conversion worker for extra targets.

Uses the real donustur_worker (source inspection, allowlist, FFmpeg run,
probe and full-decode validation, history), on a hidden window.
"""
import importlib.util, json, os, subprocess, sys, tempfile, threading, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
OUT = Path(tempfile.mkdtemp(prefix='scs-native-convert-'))
os.environ.update(SCS_DEV_STATE_DIR=str(OUT / 'state'), APPDATA=str(OUT / 'roaming'), LOCALAPPDATA=str(OUT / 'local'))
from development.native_test_service import install
install(OUT)
from runtime_paths import media_engine
from PIL import Image
ff = media_engine('ffmpeg')
video = OUT / 'kaynak video.mp4'; audio = OUT / 'kaynak ses.wav'; image = OUT / 'kaynak.png'
subprocess.run([ff, '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25:d=2', '-f', 'lavfi', '-i', 'sine=r=48000:d=2',
                '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(video)], check=True)
subprocess.run([ff, '-v', 'error', '-f', 'lavfi', '-i', 'sine=r=48000:d=2', '-ac', '2', str(audio)], check=True)
Image.new('RGB', (120, 80), (200, 40, 40)).save(image)

spec = importlib.util.spec_from_file_location('source_launcher', R / 'development/run_dev.py')
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
app = module.studio.ModernDownloaderStudio(); app.withdraw()
errors = []; app.report_callback_exception = lambda t, v, tb: errors.append(str(v))
cases = [(video, 'Video Dönüştür', 'MP4 (H.265 / HEVC)', '.mp4'), (video, 'Video Dönüştür', 'WMV (Windows Media)', '.wmv'),
         (video, 'Video Dönüştür', 'GIF (animasyon)', '.gif'), (video, 'Videoyu Sese Dönüştür', 'AC3 (Dolby Digital)', '.ac3'),
         (audio, 'Ses Dönüştür', 'M4R (iPhone zil sesi)', '.m4r'), (image, 'Görsel Formatı Değiştir', 'AVIF', '.avif'),
         (image, 'Görsel Formatı Değiştir', 'JPEG XL', '.jxl')]
results = []
try:
    # The category menu offers the new targets.
    app.combo_c_kategori.set('Video Dönüştür'); app.converter_kategori_degisti('Video Dönüştür')
    offered = list(app.combo_c_hedef_fmt._source_values)
    assert 'MP4 (H.265 / HEVC)' in offered and 'GIF (animasyon)' in offered and offered[0] == 'MP4 (Evrensel)', offered
    for source, category, fmt, ext in cases:
        target = OUT / ('out-' + ext[1:]); target.mkdir()
        options = {'quality': 90} if category == 'Görsel Formatı Değiştir' else None
        done = threading.Event()
        def run():
            try:app.donustur_worker(str(source), category, fmt, False, '', str(target), options)
            finally:
                done.set()
                app.after(0, app.quit)
        # Like the real app: the worker posts UI updates with after(), so Tk's main loop must be running.
        threading.Thread(target=run, daemon=True).start()
        watchdog = app.after(120000, app.quit)
        app.mainloop()
        app.after_cancel(watchdog)
        for _ in range(20):app.update(); time.sleep(.02)
        files = [p for p in target.iterdir() if p.is_file() and p.suffix.lower() == ext]
        status = str(app.lbl_c_durum.cget('text'))
        results.append({'format': fmt, 'files': [p.name for p in files], 'status': status})
        assert files, (fmt, status, list(target.iterdir()))
    assert not errors, errors
    print(json.dumps(results, ensure_ascii=False, indent=1))
    print('PASS app conversion worker produces and validates the extra targets')
finally:
    app.destroy()
