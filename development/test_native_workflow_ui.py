"""Hidden own-process Tk smoke; no user window or personal settings are controlled."""
import os,sys,time,json,importlib.util,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/test-outputs'/('native-workflow-'+str(time.time_ns()));out.mkdir(parents=True)
os.environ.update(LOCALAPPDATA=str(out/'localappdata'),SCS_DEV_STATE_DIR=str(out/'state'))
from runtime_paths import media_engine
os.environ['PATH']=str(Path(media_engine('ffmpeg')).parent)+os.pathsep+os.environ.get('PATH','')
spec=importlib.util.spec_from_file_location('native_fixture_launcher',ROOT/'development/run_dev.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
from native_test_service import install
install(out)
app=mod.studio.ModernDownloaderStudio();app.withdraw();errors=[]
app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
try:
 app.sekme_degistir('edit');app.update();panel=app.panel_edit
 source=out/'fixture.mkv';subprocess.run([media_engine('ffmpeg'),'-v','error','-f','lavfi','-i','color=black:s=320x180:r=30:d=1','-c:v','ffv1',str(source)],check=True,capture_output=True)
 from edit_models import EditSource,EditClip
 from frame_extract import prepare_source
 from edit_engine import source_from_index
 # Use the public source loader, with its ordinary background index and event loop.
 panel.add_sources([str(source)])
 until=time.monotonic()+30
 while time.monotonic()<until:
  app.update()
  if panel.records and all(r.get('model') for r in panel.records.values()):break
  time.sleep(.03)
 assert panel.records and all(r.get('model') for r in panel.records.values()),'source did not prepare'
 sid=next(iter(panel.records));panel.clips=[EditClip(sid,0,30)];panel.refresh_sequence();panel.set_clip_text(0,'native linked caption')
 assert panel.clips[0].text=='native linked caption'
 panel.edits.split(0,15);panel.refresh_sequence();panel.delete_clip(0)
 assert len(panel.clips)==1 and panel.clips[0].text=='native linked caption'
 panel.size_tick();assert 'MB' in str(panel.size_summary.cget('text'))
 panel.export(str(out))
 until=time.monotonic()+30
 while panel.busy and time.monotonic()<until:app.update();time.sleep(.03)
 assert not panel.busy and list(out.glob('CSS_*.mp4')),'native queued export failed'
 panel.recover_queue();app.update()
 app.secili_donusturulecek_dosya=str(source)
 app.recover_conversion_queue();app.public_url_panel.recover_downloads()
 until=time.monotonic()+15
 while time.monotonic()<until and '320' not in str(app.native_size_summary.cget('text')):
  for child in app.winfo_children():
   if hasattr(child,'withdraw'):child.withdraw()
  app.update();time.sleep(.03)
 assert '320' in str(app.native_size_summary.cget('text')),'conversion estimate metadata missing'
 assert not errors,errors
 (out/'results.json').write_text(json.dumps({'status':'PASS','hidden_tk':True,'caption':True,'linked_delete':True,'queue_export':True,'recovery_dialog':True,'errors':errors},indent=2));print(out)
finally:
 if app.panel_edit:app.panel_edit.shutdown()
 app.destroy()
