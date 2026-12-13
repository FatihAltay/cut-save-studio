"""Real decoded waveform and linked timeline lane regression, synthetic media only."""
from pathlib import Path
exec(Path(__file__).with_name('test_demo_brand_photo.py').read_text(encoding='utf8').split('try:\n positions={}')[0])
from edit_models import EditClip
from runtime_paths import media_engine
try:
 app.title('Cut Save Studio - AUDIO LANES');app.geometry('1250x900');app.deiconify();app.sekme_degistir('edit');p=app.panel_edit
 p.add_sources([str(R.parent/'audit-evidence/demo-media/Demo video 6 seconds.mp4')]);pump(lambda:p.records and all(r['model'] for r in p.records.values()))
 sid=next(iter(p.records));p.clips=[EditClip(sid,0,48),EditClip(sid,48,96),EditClip(sid,96,144)];p.refresh_sequence();tl=p.final_timeline;tl.scale=120
 app.sekme_degistir('edit');app.update();tl.fit();p.prepare_assets()
 pump(lambda:all(c in p.asset_cache for c in p.clips));tl.draw()
 assert len(tl.canvas.find_withtag('source_audio'))==3
 assert len(tl.canvas.find_withtag('source_wave'))>=384
 wav=out/'6000Hz.wav';subprocess.run([media_engine('ffmpeg'),'-v','error','-f','lavfi','-i','sine=frequency=6000:duration=6:sample_rate=48000',str(wav)],check=True)
 p.apply_layers({'canvas':'640x360','source_gain_db':0,'music':{'path':str(wav),'start':0,'duration':5,'source_start':0,'gain_db':0,'fade_in':0,'fade_out':0}},None)
 pump(lambda:not p.busy and 'legacy-music' in p.track_waves);tl.draw();assert max(p.track_waves['legacy-music'][1])>.05
 assert len(tl.canvas.find_withtag('music_wave'))==129
 # Same linked edge transaction from the A1 lane; source identity remains exact.
 x=12+2*tl.scale-2;tl.press(SimpleNamespace(x=x,y=154));assert tl.drag[1]=='out';tl.motion(SimpleNamespace(x=x-.5*tl.scale,y=154));tl.release(SimpleNamespace(x=x-.5*tl.scale,y=154));assert p.clips[0].end_frame==36
 tl.history(False);assert p.clips[0].end_frame==48
 assert not errors,errors
 (out/'audio-lanes-results.json').write_text(json.dumps({'status':'PASS','source_lanes':3,'music_peaks':len(p.track_waves['legacy-music'][1]),'high_frequency_peak':max(p.track_waves['legacy-music'][1]),'linked_audio_trim_frames':36,'undo_frames':48,'errors':errors},indent=2),encoding='utf8')
 print(out,flush=True)
 if '--keep-open' in sys.argv:app.mainloop()
finally:
 print('diagnostics',errors, 'cache', len(p.asset_cache) if 'p' in globals() else None, flush=True)
 if app.panel_edit:app.panel_edit.shutdown()
 try:app.destroy()
 except Exception:pass
