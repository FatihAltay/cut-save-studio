"""Real FFmpeg media + Tk drop/selection acceptance; isolated synthetic data only."""
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import faulthandler
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
out = ROOT / 'development/design-evidence/source-filter'
out.mkdir(parents=True, exist_ok=True)
isolated=tempfile.TemporaryDirectory(prefix='scs-source-filter-')
faulthandler.dump_traceback_later(45, repeat=True)
def stage(value):
    print('SOURCE_FILTER_STAGE '+value, flush=True)
stage('generate media')
os.environ.update(LOCALAPPDATA=str(out/'local'), APPDATA=str(out/'roaming'))
os.environ['SCS_DEV_STATE_DIR']=str(Path(isolated.name)/'state')
from runtime_paths import media_engine
from desktop_conversion_filter import *
from PIL import Image, ImageGrab
ffmpeg, ffprobe = media_engine('ffmpeg'), media_engine('ffprobe')
# Keep current UI assets while testing the selected packaged media runtime.
os.environ.pop('MEDIA_STUDIO_RESOURCE_ROOT', None)
os.environ['PATH'] = str(Path(ffmpeg).parent) + os.pathsep + os.environ.get('PATH','')
def run(*args):
    subprocess.run([ffmpeg, '-v', 'error', '-y', *map(str,args)], check=True, capture_output=True, timeout=30,
                   creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
mp3=out/'Türkçe ses.mp3'; video=out/'video.mp4'; silent=out/'silent.mp4'; image=out/'image.png'; covered=out/'cover.mp3'
Image.new('RGB',(320,240),'#546F88').save(image)
run('-f','lavfi','-i','sine=duration=0.4','-c:a','libmp3lame',mp3)
run('-f','lavfi','-i','color=c=blue:s=320x240:r=25:d=0.4','-f','lavfi','-i','sine=duration=0.4','-c:v','libx264','-c:a','aac','-shortest',video)
run('-i',video,'-an','-c:v','copy',silent)
run('-i',mp3,'-i',image,'-map','0:a','-map','1:v','-c:a','copy','-c:v','png','-disposition:v','attached_pic',covered)
audio_mov=out/'audio.mov';run('-i',mp3,'-vn','-c:a','aac',audio_mov)
renamed=out/'misleading.mp4';shutil.copyfile(mp3,renamed)
renamed_image=out/'picture.mp4';shutil.copyfile(image,renamed_image)
bad=out/'invalid.mp3';bad.write_text('not media')
report={'engines':{'ffmpeg':ffmpeg,'ffprobe':ffprobe},'sources':{},'checks':[], 'errors':[]}
stage('classify sources')
for path,expected in [(mp3,(AUDIO,)),(covered,(AUDIO,)),(audio_mov,(AUDIO,)),(renamed,(AUDIO,)),(video,(VIDEO,EXTRACT,FRAMES)),(silent,(VIDEO,FRAMES)),(image,(IMAGE,PDF)),(renamed_image,(IMAGE,PDF))]:
    source=inspect_source(path,ffprobe);assert source.categories==expected,(path,source)
    report['sources'][path.name]=source.categories
assert preferred_target(['MP3','WAV'],'MOV (QuickTime)')=='MP3'
try: inspect_source(bad,ffprobe)
except ValueError: pass
else: raise AssertionError('invalid media accepted')
report['checks'].append('real stream classification, cover art, misleading suffix, silent video, invalid settings')
spec=importlib.util.spec_from_file_location('filter_launcher',ROOT/'development/run_dev.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
from desktop_preview_bootstrap import create_app
from desktop_design_preview import install
import platform_compat
# public service or a previously failed durable conversion queue.
preferences=patch.object(platform_compat,'modern_preference_file',side_effect=lambda name:Path(isolated.name)/'state'/name)
preferences.start()
stage('create preview app')
app=create_app(mod.studio);install(app)
stage('preview app created')
import traceback
app.report_callback_exception=lambda t,v,tb:report['errors'].append(''.join(traceback.format_exception(t,v,tb)))
warnings=[];mod.studio.messagebox.showwarning=lambda *a,**k:warnings.append(a)
mod.studio.messagebox.showerror=lambda *a,**k:warnings.append(a)
mod.studio.messagebox.showinfo=lambda *a,**k:None
def pump(ms=100):
    # Do not schedule quit before CTk's first Windows titlebar update: it can
    # fire before mainloop starts. Workers still need a real Tk mainloop to
    # marshal their callbacks, so initialize first and then schedule quit.
    if not app._window_exists:
        app.update()
    app.after(ms,app.quit)
    app.mainloop()
def await_probe():
    until=time.monotonic()+20
    while getattr(app,'_conversion_probe_pending',False) and time.monotonic()<until:pump(40)
    assert not app._conversion_probe_pending,report['errors']
def select(path):
    stage('select '+path.name)
    app.conversion_drop.drop(SimpleNamespace(data=app.tk.call('list',str(path))))
    await_probe()
    assert app.secili_donusturulecek_dosya==str(path.resolve()),warnings
    pump(120)
def shot(name):
    stage('capture '+name)
    pump(150);hwnd=ctypes.windll.user32.GetParent(app.winfo_id())
    ctypes.windll.user32.RedrawWindow(hwnd,None,None,0x185);pump(50)
    capture=ImageGrab.grab(window=hwnd)
    assert any(high-low>20 for low,high in capture.getextrema()),'Blank window capture'
    capture.save(out/name)
try:
    pump(500);app.withdraw();app.deiconify();app.state('normal');app.lift()
    app.geometry('1050x720+20+20');app.sekme_degistir('convert');pump()
    select(mp3)
    assert app.combo_c_kategori._source_values==[AUDIO]
    assert not any(x in app.combo_c_hedef_fmt._source_values for x in ['MOV (QuickTime)','MP4 (Evrensel)'])
    for theme in ('dark','light'):
        app.apply_theme(theme,initial=True);shot('audio-'+theme+'.png')
    app.combo_c_kategori.set(VIDEO);app.converter_kategori_degisti(VIDEO)
    assert app.combo_c_kategori.get()==AUDIO
    app.combo_c_hedef_fmt.set('MOV (QuickTime)');app.donustur_islemini_baslat();assert warnings;warnings.clear()
    select(video);assert EXTRACT in app.combo_c_kategori._source_values
    app.combo_c_kategori.set(EXTRACT);app.converter_kategori_degisti(EXTRACT)
    assert 'MP3' in app.combo_c_hedef_fmt._source_values;shot('video-to-audio.png')
    select(silent);assert EXTRACT not in app.combo_c_kategori._source_values
    select(image);assert app.combo_c_kategori.get()==IMAGE
    previous=app.secili_donusturulecek_dosya
    # Several files go to the batch queue (not a warning) and leave the single selection alone.
    batches=[];app.open_batch_convert=lambda paths:batches.append(list(paths))
    app.conversion_sources([str(mp3),str(image)])
    assert batches==[[str(mp3),str(image)]] and not warnings and app.secili_donusturulecek_dosya==previous,(batches,warnings)
    warnings.clear();app.conversion_sources([str(bad)])
    await_probe()
    assert warnings and app.secili_donusturulecek_dosya==previous
    app.btn_donustur_baslat.configure(state='disabled');app.conversion_sources([str(mp3)])
    assert app.secili_donusturulecek_dosya==previous;app.btn_donustur_baslat.configure(state='normal')
    app.conversion_sources([str(video)]);app.conversion_sources([str(mp3)])
    await_probe()
    assert app.combo_c_kategori.get()==AUDIO
    report['checks'].append('native DND callback; audio-only target UI; manual invalid category/target; video extraction; mixed batch atomic rejection; failed source retention; busy drop; stale probe exclusion')
    warnings.clear();app.c_hedef_klasor=str(out)
    from conversion_capabilities import available, AUDIO as AUDIO_FORMATS, PHOTO
    native=available()['native']
    video_extensions={'MOV (QuickTime)':'.mov','MP4 (Evrensel)':'.mp4','MKV':'.mkv','AVI':'.avi','WebM':'.webm','Apple ProRes 422 HQ':'.mov','DNxHR (Kurgu Master)':'.mov'}
    import conversion_formats as extra
    video_extensions.update({k:'.'+v[0] for k,v in extra.VIDEO_TARGETS.items()});video_extensions.update({k:'.'+v[0] for k,v in extra.ANIMATED_TARGETS.items()})
    audio_extensions={k:'.'+v[0] for k,v in extra.AUDIO_TARGETS.items()}
    photo_extensions={k:'.'+v[0] for k,v in extra.IMAGE_TARGETS.items()}
    cases=[(video,VIDEO,target,video_extensions[target]) for target in native['video']]
    for category,path in [(AUDIO,mp3),(EXTRACT,video)]:
        cases.extend((path,category,target,audio_extensions.get(target) or '.'+(AUDIO_FORMATS[target][0] if target in AUDIO_FORMATS else 'wav')) for target in native['audio'])
    cases.extend((image,IMAGE,target,photo_extensions.get(target) or '.'+(PHOTO.get('JPEG' if target=='JPG / JPEG' else target,'ico'))) for target in native['photo'])
    for path,category,target,suffix in cases:
        stage('convert '+path.name+' to '+target)
        select(path);app.combo_c_kategori.set(category);app.converter_kategori_degisti(category)
        app.combo_c_hedef_fmt.set(target);app.converter_format_degisti(target)
        before=set(out.glob('CSS_*'+suffix));app.donustur_islemini_baslat()
        until=time.monotonic()+30
        while app.btn_donustur_baslat.cget('state')=='disabled' and time.monotonic()<until:pump(60)
        while app.conversion_queue.pending() and time.monotonic()<until:pump(60)
        assert not app.conversion_queue.pending(),('Conversion queue did not finish',app.conversion_queue.pending(),warnings)
        generated=set(out.glob('CSS_*'+suffix))-before
        assert generated,(category,target,warnings)
        if target=='ICO':
            # The worker schedules this warning through two Tk callbacks. Queue
            # completion proves the output exists, not that the UI delivered it.
            warning_deadline=time.monotonic()+3
            while not warnings and time.monotonic()<warning_deadline:pump(40)
            assert len(warnings)==1 and '256' in warnings[0][1],warnings
            with Image.open(next(iter(generated))) as icon:
                icon.load();assert icon.format=='ICO' and max(icon.size)<=256
            warnings.clear()
        if target in ('GIF (tek kare)','ICNS (macOS simgesi)','DDS (oyun dokusu)'):
            # Expected, explained format limits (palette, square icon, 4-pixel blocks).
            warning_deadline=time.monotonic()+3
            while not warnings and time.monotonic()<warning_deadline:pump(40)
            assert len(warnings)<=1,warnings;warnings.clear()
        assert not warnings,warnings
        result_path=next(iter(generated))
        if category in (VIDEO,AUDIO,EXTRACT):
            subprocess.run([ffmpeg,'-v','error','-xerror','-i',str(result_path),'-f','null','-'],check=True,capture_output=True,timeout=30)
            metadata=json.loads(subprocess.check_output([ffprobe,'-v','error','-show_streams','-show_format','-of','json',str(result_path)],timeout=30))
            assert any(s['codec_type']=='video' for s in metadata['streams'])==(category==VIDEO)
            animated=target in extra.ANIMATED_TARGETS
            # Animated images carry no audio by design.
            assert any(s['codec_type']=='audio' for s in metadata['streams'])!=animated
            if not animated:assert abs(float(metadata['format'].get('duration') or 0)-.4)<.15
        elif result_path.suffix=='.jxl':
            subprocess.run([ffmpeg,'-v','error','-xerror','-i',str(result_path),'-f','null','-'],check=True,capture_output=True,timeout=30)
        else:
            with Image.open(result_path) as decoded:decoded.load()
        if target in ('AIFF','ALAC'):
            meta=json.loads(subprocess.check_output([ffprobe,'-v','error','-show_streams','-of','json',str(next(iter(generated)))],timeout=30))
            assert [stream['codec_name'] for stream in meta['streams']]==[{'AIFF':'pcm_s16be','ALAC':'alac'}[target]]
        report['checks'].append('real UI conversion '+category+' -> '+target+': '+str(next(iter(generated))))
    assert not report['errors'],report['errors']
finally:
    stage('destroy preview app')
    app.destroy();(out/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    preferences.stop()
faulthandler.cancel_dump_traceback_later()
print(json.dumps(report,ensure_ascii=False,indent=2))
