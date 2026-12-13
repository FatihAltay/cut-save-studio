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
 app.title('Cut Save Studio - MULTITRACK');app.geometry('1250x950');app.deiconify();app.sekme_degistir('edit');p=app.panel_edit
 p.add_sources([str(video)]);pump(lambda:p.records and all(r['model'] for r in p.records.values()))
 sid=next(iter(p.records));p.clips=[EditClip(sid,0,72)];p.refresh_sequence();app.sekme_degistir('edit');app.update();tl=p.final_timeline;tl.fit();tl.selected=0
 p.detach_audio();pump(lambda:not p.busy);assert p.clips[0].audio_muted and len(p.audio_entries())==1,(p.status.cget('text'),p.audio_entries())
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
 app.title('Cut Save Studio - GAIN LINE');tl.selected_audio=detached_id;tl.draw();app.update()
 from types import SimpleNamespace
 def event(x,y,**kw):return SimpleNamespace(x=x-tl.canvas.canvasx(0),y=y-tl.canvas.canvasy(0),state=0,**kw)
 row,item=next((r,a) for r,a in p.audio_lane_rows() if a['id']==detached_id)
 x=12+(item['start']+.25)*tl.scale;y=tl.gain_y(row,item['gain_db']);old=len(p.edits.past)
 tl.press(event(x,y));assert tl.gain_drag
 tl.motion(event(x,y+13));assert not p.busy and p.audio_entries()[0]['gain_db']==-6
 tl.release(event(x,y+13));pump(lambda:not p.busy)
 assert p.audio_entries()[0]['gain_db']==-36 and len(p.edits.past)==old+1
 tl.history(False);assert p.audio_entries()[0]['gain_db']==-6
 tl.selected_audio=detached_id;tl.press(event(x,tl.gain_y(row,-6)));tl.motion(event(x,y+10));tl.cancel_gesture()
 assert p.audio_entries()[0]['gain_db']==-6
 p.audio_gain();app.update();assert tl.gain_editor.winfo_ismapped()
 tl.gain_entry.delete(0,'end');tl.gain_entry.insert(0,'nan');tl.apply_gain_editor();assert not p.busy and tl.gain_editor_id
 tl.gain_entry.delete(0,'end');tl.gain_entry.insert(0,'-12,0');tl.apply_gain_editor();pump(lambda:not p.busy)
 assert p.audio_entries()[0]['gain_db']==-12
 assert all(b.cget('fg_color')=='transparent' and b.cget('border_width')==0 for b in [*tl.actions.values(),*tl.tool_buttons.values()])
 plan=p.plan();result=EditRenderer().render(plan,out,'gain-line',lambda _:None)
 raw=array.array('f');raw.frombytes(subprocess.check_output([ff,'-v','error','-i',str(result['path']),'-vn','-ac','1','-ar','48000','-f','f32le','-']))
 samples=raw[int(1.2*48000):int(1.4*48000)];amplitude=2*abs(sum(v*complex(math.cos(2*math.pi*440*i/48000),math.sin(2*math.pi*440*i/48000)) for i,v in enumerate(samples)))/len(samples)
 assert .028<amplitude<.035,amplitude
 assert not errors,errors
 (out/'gain-line-results.json').write_text(json.dumps({'status':'PASS','drag_gain_db':-36,'single_undo':'PASS','escape_cancel':'PASS','inline_validation':'PASS','inline_gain_db':-12,'render_amplitude':amplitude,'transparent_icons':'PASS','errors':errors},indent=2),encoding='utf8')
 print(out,flush=True)
 if '--keep-open' in sys.argv:app.mainloop()
finally:
 print('diagnostics',errors,flush=True)
 if app.panel_edit:app.panel_edit.shutdown()
 try:app.destroy()
 except Exception:pass

