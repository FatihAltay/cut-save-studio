from pathlib import Path
exec(Path(__file__).with_name('test_demo_brand_photo.py').read_text(encoding='utf8').split('try:\n positions={}')[0])
app.title('Cut Save Studio - AV ACCEPTANCE');app.geometry('1250x900');app.deiconify();app.sekme_degistir('edit');panel=app.panel_edit
from edit_models import EditClip
media=R.parent/'audit-evidence'/'demo-media'
panel.add_sources([str(media/'Demo video 6 seconds.mp4')]);pump(lambda:panel.records and all(r['model'] for r in panel.records.values()))
sid=next(iter(panel.records));panel.clips=[EditClip(sid,0,48),EditClip(sid,72,120),EditClip(sid,24,72)];panel.refresh_sequence();panel.final_timeline.scale=120;panel.final_timeline.draw()
def record():
 if app.winfo_exists():
  p=panel.player
  data={'position':panel.final_timeline.position,'player_ms':p.player.get_time() if p else None,'state':str(p.player.get_state()) if p else None,'audio_tracks':p.player.audio_get_track_count() if p else None,'mute':p.player.audio_get_mute() if p else None,'volume':p.player.audio_get_volume() if p else None,'proxy':p.path if p else None,'proxy_busy':panel.proxy_busy,'errors':errors,'surface':bool(panel.playback_surface.winfo_ismapped())}
  (out/'av-state.json').write_text(json.dumps(data,indent=2),encoding='utf8')
  with (out/'av-history.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(dict(data,monotonic=time.monotonic()))+'\n')
  app.after(80,record)
record();print(out,flush=True);app.mainloop()
