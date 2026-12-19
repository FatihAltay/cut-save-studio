"""Own-window header geometry and still-edge resize; synthetic media and real render."""
import os,sys,time,json,importlib.util,subprocess
from pathlib import Path
from types import SimpleNamespace
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R));sys.path.insert(0,str(R/'development'))
out=R.parent/'audit-evidence'/('brand-photo-'+str(time.time_ns()));out.mkdir()
os.environ.update(LOCALAPPDATA=str(out/'local'),APPDATA=str(out/'roaming'),SCS_DEV_STATE_DIR=str(out/'state'),SCS_DATA_DIR=str(out/'data'))
from native_test_service import install
install(out)
spec=importlib.util.spec_from_file_location('brand_fixture',R/'development/run_dev.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
from desktop_app import create_app
app=create_app(m.studio);app.withdraw();errors=[];app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
def pump(condition,timeout=40):
 end=time.monotonic()+timeout
 while time.monotonic()<end:
  app.update()
  if condition():return
  time.sleep(.02)
 raise AssertionError('timeout')
try:
 positions={}
 for tab in ('indir','convert','edit','home','web','contact','account'):
  app.sekme_degistir(tab);app.update();app.workspace_brand.arrange();app.update()
  positions[tab]=[app.workspace_brand.title.winfo_x(),app.workspace_brand.title.winfo_y(),app.workspace_brand.subtitle.winfo_x(),app.workspace_brand.subtitle.winfo_y()]
  assert app.workspace_brand.frame.grid_info()['row']==0
  for w in app.winfo_children():
   if w not in (app.workspace_brand.frame,app.nav_frame) and w.winfo_manager()=='grid' and w.grid_info().get('column')==1:assert w.grid_info()['row']==1
 assert len({tuple(x) for x in positions.values()})==1,positions
 app.sekme_degistir('edit');panel=app.panel_edit
 from PIL import Image
 src=out/'still.png';Image.new('RGB',(320,180),'red').save(src)
 panel.add_sources([str(src)]);pump(lambda:panel.records and all(r['model'] for r in panel.records.values()))
 sid=next(iter(panel.records));from edit_models import EditClip
 panel.clips=[EditClip(sid,0,150)];panel.refresh_sequence();tl=panel.final_timeline
 # Real timeline handler transaction: 5 -> 7 seconds; one asynchronous preparation.
 tl.position=0;tl.scale=60;past=len(panel.edits.past);x=12+5*60-2
 tl.press(SimpleNamespace(x=x,y=65));assert tl.drag[1]=='out'
 tl.motion(SimpleNamespace(x=x+120,y=65));assert not panel.busy
 tl.release(SimpleNamespace(x=x+120,y=65));pump(lambda:not panel.busy)
 assert panel.clips[0].end_frame==210,panel.clips
 assert len(panel.edits.past)==past+1
 tl.history(False);assert panel.clips[0].end_frame==150
 tl.history(True);assert panel.clips[0].end_frame==210
 # Shorten using the same handle, no preparation required.
 x=12+7*60-2;tl.position=0;tl.press(SimpleNamespace(x=x,y=65));tl.motion(SimpleNamespace(x=x-240,y=65));tl.release(SimpleNamespace(x=x-240,y=65))
 assert panel.clips[0].end_frame==90,panel.clips
 panel.export(str(out));pump(lambda:not panel.busy)
 from runtime_paths import media_engine
 result=next(out.glob('CSS_*.mp4'))
 probe=json.loads(subprocess.check_output([media_engine('ffprobe'),'-v','error','-count_frames','-show_streams','-of','json',str(result)]))
 assert int(next(s for s in probe['streams'] if s['codec_type']=='video')['nb_read_frames'])==90
 subprocess.run([media_engine('ffmpeg'),'-v','error','-i',str(result),'-f','null','-'],check=True,capture_output=True)
 assert not errors,errors
 (out/'results.json').write_text(json.dumps({'status':'PASS','positions':positions,'drag_extend_frames':210,'undo_frames':150,'drag_shorten_export_frames':90,'decode':'PASS','native_physical_mouse':False},indent=2),encoding='utf8');print(out)
finally:
 if app.panel_edit:app.panel_edit.shutdown()
 app.destroy()
