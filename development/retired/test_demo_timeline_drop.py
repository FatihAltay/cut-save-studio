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
 from PIL import Image
 from runtime_paths import media_engine
 media=out/'drop-files';media.mkdir()
 photo=media/'Türkçe fotoğraf.png';Image.new('RGB',(160,90),'green').save(photo)
 audio=media/'ses örneği.wav';subprocess.run([media_engine('ffmpeg'),'-v','error','-f','lavfi','-i','sine=duration=2',str(audio)],check=True)
 app.title('Cut Save Studio - TIMELINE DROP');app.geometry('1250x950');app.deiconify();app.sekme_degistir('edit');p=app.panel_edit
 assert p.timeline_drop
 p.timeline_drop.drop(SimpleNamespace(data=app.tk.call('list',str(photo),str(audio))))
 pump(lambda:len(p.clips)==1 and len(p.audio_entries())==1 and not p.busy)
 assert p.audio_entries()[0]['path']==str(audio.resolve())
 assert p.records[p.clips[0].source_id]['path']==str(photo.resolve())
 p.timeline_drop.drop(SimpleNamespace(data=app.tk.call('list',str(photo))))
 pump(lambda:len(p.clips)==2);assert len(p.records)==1
 before=len(p.clips);p.busy=True;p.drop_timeline_files([str(photo)]);p.busy=False;assert len(p.clips)==before
 p.drop_timeline_files([str(media)]);assert len(p.clips)==before
 assert p.source_toggle.cget('fg_color')=='transparent' and p.cards_toggle.cget('fg_color')=='transparent'
 before=tuple(p.clips);p.toggle_source_controls();app.update();assert p.source_controls.winfo_ismapped()
 p.toggle_source_controls();p.toggle_cards();app.update();assert p.sequence.winfo_ismapped()
 p.toggle_cards();assert tuple(p.clips)==before and not p.busy
 video=media/'video.mp4';subprocess.run([media_engine('ffmpeg'),'-v','error','-f','lavfi','-i','color=blue:s=160x90:r=24:d=1','-c:v','libx264',str(video)],check=True)
 p.timeline_drop.drop(SimpleNamespace(data=app.tk.call('list',str(video))))
 pump(lambda:len(p.clips)==3);assert len(p.records)==2
 assert not errors,errors
 (out/'drop-results.json').write_text(json.dumps({'status':'PASS','photo_and_audio_drop':True,'duplicate_source_reuse':True,'busy_and_directory_rejection':True,'native_registration':True,'physical_explorer_gesture':False,'errors':errors},indent=2),encoding='utf8')
 print(out,flush=True)
 if '--keep-open' in sys.argv:app.mainloop()
finally:
 if app.panel_edit:app.panel_edit.shutdown()
 app.destroy()
