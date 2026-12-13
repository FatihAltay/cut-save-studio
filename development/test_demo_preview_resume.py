"""Real libVLC replay regression in an isolated Modern window; no speaker claim."""
from pathlib import Path
exec(Path(__file__).with_name('test_demo_brand_photo.py').read_text(encoding='utf8').split('try:\n positions={}')[0])
from edit_models import EditClip
try:
 app.title('Cut Save Studio - AV REGRESSION');app.deiconify();app.sekme_degistir('edit');p=app.panel_edit
 p.add_sources([str(R.parent/'audit-evidence/demo-media/Demo video 6 seconds.mp4')]);pump(lambda:p.records and all(r['model'] for r in p.records.values()))
 sid=next(iter(p.records));p.clips=[EditClip(sid,0,144)];p.refresh_sequence();p.play_sequence();pump(lambda:p.player and not p.proxy_busy and p.player.player.is_playing())
 p.final_timeline.seek(3);p.play_sequence();pump(lambda:3000<=p.player.player.get_time()<4500)
 assert p.player.player.is_playing();p.final_timeline.draw();assert p.final_timeline.icon_states['▶ / Ⅱ'][0]=='pause'
 p.player.player.set_pause(1);pump(lambda:not p.player.player.is_playing());p.final_timeline.draw();assert p.final_timeline.icon_states['▶ / Ⅱ'][0]=='play'
 p.player.player.stop();p.final_timeline.seek(2);p.play_sequence();pump(lambda:2000<=p.player.player.get_time()<3500)
 pump(lambda:str(p.player.player.get_state())=='State.Ended',15)
 p.final_timeline.seek(3);p.play_sequence();pump(lambda:3000<=p.player.player.get_time()<4500)
 assert not errors,errors
 (out/'replay-results.json').write_text(json.dumps({'status':'PASS','paused_selection_seconds':3,'stopped_selection_seconds':2,'ended_selection_seconds':3,'single_play_pause_icon':True,'errors':errors,'physical_audio_listening':'NOT TESTED'},indent=2),encoding='utf8');print(out)
finally:
 if app.panel_edit:app.panel_edit.shutdown()
 app.destroy()
