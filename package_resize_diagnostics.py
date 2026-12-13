"""Closed, generated-media frozen conversion diagnostic; no user input media."""
def run(folder):
    """Modern's actual conversion controls, worker, durable intent, preview and cancel."""
    import os,sys,time,json,importlib.util,subprocess,threading,traceback
    from pathlib import Path
    R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R))
    OUT=Path(folder).resolve();OUT.mkdir(parents=True,exist_ok=False)
    os.environ.update(APPDATA=str(OUT/'roaming'),LOCALAPPDATA=str(OUT/'localappdata'),SCS_DEV_STATE_DIR=str(OUT/'state'))
    from runtime_paths import media_engine
    from PIL import Image
    ff=media_engine('ffmpeg');fp=media_engine('ffprobe')
    def command(args):
     p=subprocess.run(args,capture_output=True,timeout=45);assert p.returncode==0,p.stderr.decode(errors='replace');return p.stdout
    command([ff,'-v','error','-f','lavfi','-i','testsrc2=s=320x180:r=30:d=2','-f','lavfi','-i','sine=f=440:r=48000:d=2','-c:v','libx264','-c:a','aac',str(OUT/'source.mp4')])
    Image.new('RGBA',(80,40),(20,80,160,100)).save(OUT/'source.png')
    import StudioPro
    (OUT/'state').mkdir(exist_ok=True)
    StudioPro.SETTINGS_FILE=str(OUT/'state/settings.json');StudioPro.HISTORY_FILE=str(OUT/'state/history.json')
    from types import SimpleNamespace
    mod=SimpleNamespace(studio=StudioPro)
    app=mod.studio.ModernDownloaderStudio();app.withdraw();errors=[];records=[];dialogs=[]
    app.conversion_queue.root=OUT/'queue';app.conversion_queue.root.mkdir()
    app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
    mod.studio.messagebox.showerror=lambda *args,**kw:dialogs.append(str(args))
    mod.studio.messagebox.showwarning=lambda *args,**kw:dialogs.append(str(args))
    app.c_hedef_klasor=str(OUT);app.sekme_degistir('convert')
    def fill(widget,value):widget.configure(state='normal');widget.delete(0,'end');widget.insert(0,str(value))
    def setup(photo=False):
     source=OUT/('source.png' if photo else 'source.mp4')
     app.conversion_sources([str(source)])
     deadline=time.monotonic()+20
     while getattr(app,'_conversion_probe_pending',False) and time.monotonic()<deadline:
      app.update();time.sleep(.02)
     assert not app._conversion_probe_pending,'Source probe timed out'
     assert Path(app.secili_donusturulecek_dosya)==source,dialogs
     kind='Görsel Formatı Değiştir' if photo else 'Video Dönüştür';app.combo_c_kategori.set(kind);app.converter_kategori_degisti(kind)
     fmt='WEBP' if photo else 'MP4 (Evrensel)';app.combo_c_hedef_fmt.set(fmt);app.converter_format_degisti(fmt)
     panel=app.conversion_resize;panel.preset.set('Özel');panel.choose('Özel');fill(panel.width,320 if photo else 640);fill(panel.height,320 if photo else 360)
     if not photo:
      from edit_engine import capabilities
      app.codec_options.available=capabilities();app.codec_options.enabled.set(True);app.codec_options.toggle();app.codec_options.menus['video'].set('H.264');app.codec_options.menus['audio'].set('AAC');app.codec_options.menus['bitrate'].set('192');app.codec_options.audio_changed()
      app.chk_sikistir_aktif.set_state(True);fill(app.entry_tbitrate,500)
     else:fill(app.image_quality,72)
    def rows():return [json.loads(p.read_text(encoding='utf-8')) for p in app.conversion_queue.root.glob('*.json')]
    def finish(error=None):
     if error:errors.append(error)
     (OUT/'results.json').write_text(json.dumps({'status':'FAIL' if errors else 'PASS','cases':records,'errors':errors,'dialogs':dialogs},indent=2))
     if app.panel_edit:app.panel_edit.shutdown()
     app.destroy()
    def poll(stage,start):
     try:
      if time.monotonic()-start>70:raise AssertionError('native timeout '+str(rows()))
      if app.btn_donustur_baslat.cget('state')=='disabled':app.after(60,lambda:poll(stage,start));return
      data=rows();assert len(data)==stage+1,data
      if any(r['state'] in ('queued','running') for r in data):app.after(60,lambda:poll(stage,start));return
      if stage<2:
       assert all(r['state']=='completed' for r in data),data
       output=Path(app._convert_last_output)
       if stage==0:
        meta=json.loads(command([fp,'-v','error','-count_frames','-show_streams','-show_format','-of','json',str(output)]));v=next(s for s in meta['streams'] if s['codec_type']=='video');assert (v['width'],v['height'],v['codec_name'],int(v['nb_read_frames']))==(640,360,'h264',60)
        assert any(s['codec_name']=='aac' for s in meta['streams']);assert abs(float(meta['format']['duration'])-2)<.12
       else:
        with Image.open(output) as im:assert im.size==(320,160) and im.getpixel((5,5))[3]==100
        assert '120.000s' not in output.name
       app.conversion_resize.preview();window=app.conversion_resize.preview_window;window.withdraw();app.conversion_resize.preview();assert app.conversion_resize.preview_window==window
       if stage==0:
        assert getattr(window,'preview_player',None),'VLC preview did not open'
        if window.preview_player.tick()<=.05:app.after(100,lambda:poll(stage,start));return
       # Invoke the real close action, including the private VLC instance cleanup.
       for widget in window.winfo_children():
        if isinstance(widget,mod.studio.ctk.CTkButton):widget.invoke()
       records.append({'output':output.name,'preview_open_close':True,'duplicate_start_rejected':True})
      else:
       assert any(r['state']=='interrupted' for r in data),data
       records.append({'cancelled':True,'no_extra_published_output':len(list(OUT.glob('CSS_*')))==2})
       assert len(list(OUT.glob('CSS_*')))==2
       # Reopened queue retains the precise scaling intent.
       from native_conversion_queue import ConversionQueue
       pending=ConversionQueue(app.conversion_queue.root).pending();assert pending and pending[0]['args'][-1]['resize']=={'width':640,'height':360}
       assert not dialogs,dialogs;finish();return
      app.after(20,lambda:run(stage+1))
     except Exception:finish(traceback.format_exc())
    def run(stage):
     try:
      setup(photo=stage==1)
      if stage==0:
       panel=app.conversion_resize;fill(panel.width,9000);app.donustur_islemini_baslat();assert dialogs and not rows();dialogs.clear();fill(panel.width,640)
      app.donustur_islemini_baslat();app.donustur_islemini_baslat()
      if stage==2:app.donustur_islemini_iptal()
      app.after(60,lambda:poll(stage,time.monotonic()))
     except Exception:finish(traceback.format_exc())
    import tkinter as tk
    app.after(50,lambda:run(0));tk.Tk.mainloop(app);print(OUT)
    assert not errors,errors
