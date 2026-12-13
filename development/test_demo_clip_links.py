"""Synthetic multitrack edits, undo and real mixed render acceptance."""
from pathlib import Path
exec(Path(__file__).with_name('test_demo_brand_photo.py').read_text(encoding='utf8').split('try:\n positions={}')[0])
from edit_models import EditClip
from edit_engine import EditRenderer
from runtime_paths import media_engine
import array,math
try:
 ff=media_engine('ffmpeg');video=out/'source.mp4'
 subprocess.run([ff,'-v','error','-f','lavfi','-i','color=blue:s=160x90:r=24:d=3','-f','lavfi','-i','sine=frequency=440:duration=3:sample_rate=48000','-c:v','libx264','-c:a','aac',str(video)],check=True)
 for frequency in (660,880):subprocess.run([ff,'-v','error','-f','lavfi','-i',f'sine=frequency={frequency}:duration=3:sample_rate=48000',str(out/f'{frequency}.wav')],check=True)
 print('stage UI',flush=True);app.title('Cut Save Studio - MULTITRACK');app.geometry('1250x950');app.deiconify();app.sekme_degistir('edit');p=app.panel_edit
 assert p.add_button.cget('fg_color')=='transparent' and p.photo_button.cget('border_width')==0
 assert p.view_button.cget('fg_color')=='transparent' and p.export_button.cget('fg_color')=='transparent'
 print('stage add',flush=True);p.add_sources([str(video)]);pump(lambda:p.records and all(r['model'] for r in p.records.values()))
 print('stage records',flush=True);sid=next(iter(p.records));p.clips=[EditClip(sid,0,72)];p.refresh_sequence();app.sekme_degistir('edit');app.update();tl=p.final_timeline;tl.fit();tl.selected=0
 print('stage detach',flush=True);p.detach_audio();pump(lambda:not p.busy);assert p.clips[0].audio_muted and len(p.audio_entries())==1,(p.status.cget('text'),p.audio_entries())
 detached=p.audio_entries()[0];detached_id=detached['id']
 tl.history(False);assert not p.clips[0].audio_muted and not p.audio_entries()
 tl.history(True);assert p.clips[0].audio_muted and p.audio_entries()[0]['id']==detached_id
 p.update_audio(dict(detached,start=1.,duration=1.));pump(lambda:not p.busy)
 config=p.audio_config()
 for n,f in enumerate((660,880)):
  config['audio_tracks'].append(dict(id=f'tone{f}',path=str(out/f'{f}.wav'),start=float(n*2),duration=1.,source_start=0.,gain_db=0.,fade_in=0.,fade_out=0.))
 p.apply_layers(config,None);pump(lambda:not p.busy);assert len(p.native_layers.audio_tracks)==3
 pump(lambda:len(p.track_waves)==3);tl.draw();assert len(tl.canvas.find_withtag('music_wave'))==3*129
 tl.selected_audio=detached_id;tl.position=1.5;p.split_audio();pump(lambda:not p.busy);assert len(p.audio_entries())==4
 assert len({row for row,item in p.audio_lane_rows()})==3
 tl.history(False);assert len(p.audio_entries())==3
 tl.selected_audio=detached_id;p.update_audio(dict(p.audio_entries()[0],gain_db=-6.));pump(lambda:not p.busy)
 from dataclasses import replace
 app.title('Cut Save Studio - LINKED CLIPS')
 original=p.clips[0];p.clips=[replace(original,start_frame=i*24,end_frame=(i+1)*24) for i in range(3)];p.refresh_sequence()
 tl.selection={('video',1),('audio',detached_id)};p.link_selection()
 group=p.clips[1].link_id;assert group and p.audio_entries()[0]['link_id']==group
 p.move_linked_video(1,0);assert p.clips[0].start_frame==24 and p.audio_entries()[0]['start']==0
 tl.history(False);assert p.clips[1].start_frame==24 and p.audio_entries()[0]['start']==1
 tl.history(True);assert p.clips[0].start_frame==24 and p.audio_entries()[0]['start']==0
 # Dragging the audio member uses the same video reorder operation.
 a=p.audio_entries()[0];p.move_linked_audio(a,dict(a,start=1.));assert p.clips[1].start_frame==24 and p.audio_entries()[0]['start']==1
 tl.selection={('audio',detached_id)};p.link_selection(True);assert not p.clips[1].link_id and not p.audio_entries()[0]['link_id']
 # Audio-only linked movement preserves offsets and levels.
 tl.selection={('audio',detached_id),('audio','tone880')};p.link_selection();group=p.audio_entries()[0]['link_id']
 a=p.audio_entries()[0];p.move_linked_audio(a,dict(a,start=.5));assert p.audio_entries()[0]['start']==.5 and p.audio_entries()[2]['start']==1.5
 assert p.audio_entries()[0]['gain_db']==-6
 tl.history(False);assert p.audio_entries()[0]['start']==1 and p.audio_entries()[2]['start']==2
 tl.selection={('audio',detached_id)};p.link_selection(True)
 tl.selection={('video',1),('audio',detached_id)};p.link_selection();group=p.clips[1].link_id
 from local_edit_queue import LocalEditQueue
 queue=LocalEditQueue(out/'linked-queue');jid=queue.add(p.plan(),out)
 saved=json.loads((out/'linked-queue'/(jid+'.json')).read_text(encoding='utf8'));assert saved['plan']['clips'][1]['link_id']==group and saved['plan']['layers']['audio_tracks'][0]['link_id']==group
 result=EditRenderer().render(p.plan(),out,'linked',lambda _:None)
 # Direct Ctrl-selection toggles without starting a drag.
 from types import SimpleNamespace
 tl.selection=set();tl.selected_audio=None;tl.canvas.yview_moveto(0);tl.fit();app.update()
 x=12+.5*tl.scale
 tl.press(SimpleNamespace(x=x-tl.canvas.canvasx(0),y=60-tl.canvas.canvasy(0),state=4));assert ('video',0) in tl.selection and tl.drag is None
 assert not tl.canvas.find_withtag('source_audio'), 'Detached source left an empty audio box'
 assert not any(tl.canvas.itemcget(i,'text')=='Ses ayrıldı' for i in tl.canvas.find_all() if tl.canvas.type(i)=='text')
 assert not errors,errors
 (out/'linked-results.json').write_text(json.dumps({'status':'PASS','video_audio_move':True,'audio_drives_video_reorder':True,'audio_group_offsets':True,'undo_redo':True,'unlink':True,'ctrl_selection':True,'render':str(result['path']),'queue_job':jid,'errors':errors},indent=2),encoding='utf8')
 print(out,flush=True)
 if '--keep-open' in sys.argv:app.mainloop()
finally:
 print(errors,flush=True)
 if app.panel_edit:app.panel_edit.shutdown()
 try:app.destroy()
 except Exception:pass

