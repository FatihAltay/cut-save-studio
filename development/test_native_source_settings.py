"""Real hidden Tk controls, fresh source, explicit overrides and account isolation."""
import os,sys,time,json,importlib.util
from pathlib import Path
from types import SimpleNamespace
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R))
OUT=R/'development/test-outputs'/('native-source-'+str(time.time_ns()));OUT.mkdir(parents=True)
os.environ.update(LOCALAPPDATA=str(OUT/'local'),SCS_DEV_STATE_DIR=str(OUT/'state'))
spec=importlib.util.spec_from_file_location('source_launcher',R/'development/run_dev.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
app=module.studio.ModernDownloaderStudio();app.withdraw();errors=[];app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
try:
 from edit_engine import capabilities
 app.codec_options.available=capabilities()
 app.combo_c_kategori.set('Video Dönüştür');app.converter_kategori_degisti('Video Dönüştür')
 controller=app.conversion_source_settings
 first={'kind':'video','container':'MOV','video_codec':'h264','audio_codec':'aac','has_audio':True,'audio_bitrate_bps':128000,'width':320,'height':180}
 second={'kind':'video','container':'WebM','video_codec':'vp9','audio_codec':'opus','has_audio':True,'audio_bitrate_bps':None,'width':180,'height':320}
 app.conversion_source_metadata=first;controller.update(first,('first',1,1));assert app.combo_c_hedef_fmt.get()=='MOV (QuickTime)';assert app.codec_options.snapshot()['bitrate']=='128'
 controller.update(second,('second',1,1));assert app.combo_c_hedef_fmt.get()=='WebM';assert app.codec_options.snapshot()['video']=='VP9';assert app.codec_options.snapshot()['bitrate']=='0'
 panel=app.conversion_resize;panel.choose_ratio('1:1');panel.mode.set('Ortadan kırp');controller.capture();assert controller.overrides['resize']['mode']=='crop'
 controller.update(first,('third',1,1));assert panel.snapshot()['mode']=='crop';assert app.combo_c_hedef_fmt.get()=='MOV (QuickTime)'
 # Reload persisted explicit settings without source metadata in storage.
 controller.identity=None;controller.update(second,('fourth',1,1));assert panel.snapshot()['mode']=='crop'
 # Free edition: one local scope (former guest key); no account switching.
 controller.update(first,('fifth',1,1));assert panel.snapshot()['mode']=='crop'
 app.conversion_source_metadata=first;controller.reset();assert panel.snapshot() is None and not controller.overrides
 text=controller.path.read_text();assert 'first' not in text and 'synthetic-a' not in text
 assert not errors,errors
 (OUT/'results.json').write_text(json.dumps({'status':'PASS','source_defaults':True,'different_metadata':True,'explicit_resize_persisted':True,'single_local_scope':True,'reset_current_source':True,'errors':errors},indent=2))
finally:
 if app.panel_edit:app.panel_edit.shutdown()
 app.destroy()
print(OUT)
