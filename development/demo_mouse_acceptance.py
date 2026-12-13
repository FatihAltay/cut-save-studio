from pathlib import Path
exec(Path(__file__).with_name('test_demo_brand_photo.py').read_text(encoding='utf8').split('try:\n positions={}')[0])
app.title('Cut Save Studio - MOUSE ACCEPTANCE');app.geometry('1250x900');app.deiconify();app.sekme_degistir('edit');panel=app.panel_edit
from edit_models import EditClip
media=R.parent/'audit-evidence'/'demo-media'
from PIL import Image
photo=out/'Mouse photo.png';Image.new('RGB',(320,180),'red').save(photo)
panel.add_sources([str(photo),str(media/'Demo video 6 seconds.mp4')]);pump(lambda:len(panel.records)==2 and all(r['model'] for r in panel.records.values()))
ids=sorted(panel.records,key=lambda sid:0 if Path(panel.records[sid]['path']).suffix=='.png' else 1);panel.clips=[EditClip(ids[0],0,150),EditClip(ids[1],0,len(panel.records[ids[1]]['model'].pts))];panel.refresh_sequence()
panel.apply_layers({'source_gain_db':0,'canvas':'İlk kaynak','music':{'path':str(media/'Demo audio 6 seconds.wav'),'start':0.,'duration':5.,'source_start':0.,'gain_db':-12.,'fade_in':.1,'fade_out':.1}},None);pump(lambda:not panel.busy)
panel.final_timeline.scale=50;panel.final_timeline.draw()
def record():
 if app.winfo_exists():
  data={'clips':[{'source':c.source_id,'start':c.start_frame,'end':c.end_frame} for c in panel.clips],'layers':panel.layer_config,'errors':errors,'busy':panel.busy,'proxy_busy':panel.proxy_busy,'canvas_height':panel.final_timeline.canvas.winfo_height(),'drag':str(panel.final_timeline.audio_drag)}
  (out/'mouse-state.json').write_text(json.dumps(data,indent=2),encoding='utf8');app.after(300,record)
app.deiconify();app.sekme_degistir('edit');record();print(out,flush=True);app.mainloop()



