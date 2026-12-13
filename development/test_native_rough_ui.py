"""Own Tk event loop, generated media, exact edits and real mixed export."""
import os,sys,time,json,importlib.util,subprocess
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/test-outputs'/('native-rough-'+str(time.time_ns()));out.mkdir(parents=True)
os.environ.update(LOCALAPPDATA=str(out/'local'),APPDATA=str(out/'roaming'),SCS_DEV_STATE_DIR=str(out/'state'))
from runtime_paths import media_engine
from PIL import Image
ff=media_engine('ffmpeg');fp=media_engine('ffprobe')
def command(args):
 p=subprocess.run(args,capture_output=True,timeout=60);assert p.returncode==0,p.stderr.decode(errors='replace');return p.stdout
command([ff,'-v','error','-f','lavfi','-i','color=blue:s=320x180:r=30:d=2','-f','lavfi','-i','sine=f=440:r=48000:d=2','-c:v','libx264','-c:a','aac',str(out/'base.mp4')])
Image.new('RGB',(320,180),'red').save(out/'still.png')
spec=importlib.util.spec_from_file_location('rough_fixture_launcher',ROOT/'development/run_dev.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
from native_test_service import install
install(out)
app=mod.studio.ModernDownloaderStudio();app.withdraw();errors=[];app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
def pump(condition,seconds=60):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  app.update()
  if condition():return
  time.sleep(.02)
 raise AssertionError('UI timeout '+str(panel.status.cget('text'))+' / '+str(panel.result.cget('text')))
try:
 app.sekme_degistir('edit');app.update();panel=app.panel_edit
 panel.photo_seconds.delete(0,'end');panel.photo_seconds.insert(0,'1')
 panel.add_sources([str(out/'base.mp4'),str(out/'still.png')]);pump(lambda:len(panel.records)==2 and all(r.get('model') for r in panel.records.values()))
 ids=list(panel.records);from edit_models import EditClip
 assert len(panel.records[ids[1]]['model'].pts)==30
 panel.clips=[EditClip(ids[0],0,60),EditClip(ids[1],0,30)];panel.refresh_sequence();panel.set_clip_text(0,'Linked caption')
 timeline=panel.final_timeline;timeline.seek(.5);timeline.split();assert len(panel.clips)==3
 timeline.delete();assert len(panel.clips)==2
 timeline.history(False);assert len(panel.clips)==3
 timeline.history(True);assert len(panel.clips)==2
 timeline.history(False);assert len(panel.clips)==3
 # Pointer transaction: cancel commits nothing; release commits one exact trim.
 timeline.position=0;timeline.selected=1;old=tuple(panel.clips);past=len(panel.edits.past)
 _,start,end=timeline.spans()[1];x=12+end*timeline.scale-1
 timeline.press(SimpleNamespace(x=x,y=50));timeline.motion(SimpleNamespace(x=x-15,y=50));timeline.cancel_gesture();assert tuple(panel.clips)==old
 timeline.position=0;timeline.press(SimpleNamespace(x=x,y=50));timeline.motion(SimpleNamespace(x=x-15,y=50));timeline.release(SimpleNamespace(x=x-15,y=50));assert tuple(panel.clips)!=old;assert len(panel.edits.past)==past+1
 timeline.history(False);assert tuple(panel.clips)==old
 panel.toggle_inspector();panel.toggle_inspector();app.update()
 panel.export(str(out));pump(lambda:not panel.busy)
 result=list(out.glob('CSS_*.mp4'));assert result
 command([ff,'-v','error','-xerror','-i',str(result[0]),'-f','null','-'])
 meta=json.loads(command([fp,'-v','error','-count_frames','-show_streams','-of','json',str(result[0])]))
 assert int(next(s for s in meta['streams'] if s['codec_type']=='video')['nb_read_frames'])==90
 assert any(s['codec_type']=='audio' for s in meta['streams'])
 assert not errors,errors
 (out/'results.json').write_text(json.dumps({'status':'PASS','photo_frames':30,'mixed_export_frames':90,'audio':True,'split_ripple_history':True,'pointer_trim_cancel':True,'pointer_trim_single_history':True,'inspector_toggle':True,'errors':errors},indent=2));print(out)
finally:
 if app.panel_edit:app.panel_edit.shutdown()
 app.destroy()
