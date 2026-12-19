"""Focused native callbacks, with real layer validation and final decode."""
import faulthandler
faulthandler.dump_traceback_later(45,exit=True)
from pathlib import Path
exec(Path(__file__).with_name('test_demo_brand_photo.py').read_text(encoding='utf8').split('try:\n positions={}')[0])
from edit_models import EditClip
try:
 app.title('Cut Save Studio - EDGE AUTOMATED');app.geometry('1100x850');app.deiconify();app.sekme_degistir('edit');p=app.panel_edit;media=R.parent/'audit-evidence'/'demo-media'
 p.add_sources([str(media/'Demo video 6 seconds.mp4')]);pump(lambda:p.records and all(r['model'] for r in p.records.values()))
 sid=next(iter(p.records));p.clips=[EditClip(sid,0,144)];p.refresh_sequence();t=p.final_timeline;t.scale=60
 def drag(a,b,y):
  t.press(SimpleNamespace(x=a,y=y));t.motion(SimpleNamespace(x=b,y=y));t.release(SimpleNamespace(x=b,y=y));pump(lambda:not p.busy)
 drag(370,250,65);assert p.clips[0].end_frame==96
 t.position=4;drag(250,310,65);assert p.clips[0].end_frame==120 # playhead no longer steals edge
 drag(310,900,65);assert p.clips[0].end_frame==144 # finite video source
 config={'source_gain_db':0,'canvas':'İlk kaynak','music':{'path':str(media/'Demo audio 6 seconds.wav'),'start':0.,'duration':5.,'source_start':0.,'gain_db':-12.,'fade_in':.1,'fade_out':.1}}
 p.apply_layers(config,None);pump(lambda:not p.busy)
 y=max(90,t.canvas.winfo_height())-20
 drag(310,190,y);assert abs(p.native_layers.music.duration-3)<.001
 drag(190,310,y);assert abs(p.native_layers.music.duration-5)<.001
 drag(13,73,y);assert abs(p.native_layers.music.source_start-1)<.001 and abs(p.native_layers.music.start-1)<.001
 p.export(str(out));pump(lambda:not p.busy)
 from runtime_paths import media_engine
 result=next(out.glob('CSS_*.mp4'));probe=json.loads(subprocess.check_output([media_engine('ffprobe'),'-v','error','-count_frames','-show_streams','-of','json',str(result)]))
 assert int(next(s for s in probe['streams'] if s['codec_type']=='video')['nb_read_frames'])==144
 assert any(s['codec_type']=='audio' for s in probe['streams'])
 subprocess.run([media_engine('ffmpeg'),'-v','error','-i',str(result),'-f','null','-'],capture_output=True,check=True)
 assert not errors,errors
 (out/'trim-results.json').write_text(json.dumps({'status':'PASS','video_frames':[96,120,144],'audio_duration':[3,5],'audio_left_trim':1,'final_frames':144,'decode':'PASS','physical_mouse':False},indent=2),encoding='utf8');print(out)
finally:
 p.shutdown();app.destroy()


