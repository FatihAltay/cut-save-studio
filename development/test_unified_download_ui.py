"""Scope changes preserve selected outputs; isolated native UI."""
import os,sys,json,time,faulthandler
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/test-outputs/unified-download';out.mkdir(parents=True,exist_ok=True)
os.environ.update(LOCALAPPDATA=str(out/'local'),APPDATA=str(out/'roaming'),SCS_DEV_STATE_DIR=str(out/'state'))
import development.run_dev as dev
from desktop_app import create_app
from PIL import Image
from native_test_service import install
install(out)
faulthandler.dump_traceback_later(30, repeat=True)
print('DOWNLOAD_UI_STAGE create', flush=True)
app=create_app(dev.studio);p=app.public_url_panel;errors=[];rows=[]
p.ensure_preview=lambda:None # Synthetic UI fixture has no download session.
app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
def pump():
 # CTk's first mainloop performs a Windows titlebar update before entering
 # Tk's event loop. A pre-scheduled quit can fire there and be lost.
 end=time.monotonic()+.5
 while time.monotonic()<end:
  app.update()
  time.sleep(.01)
try:
 print('DOWNLOAD_UI_STAGE initial_pump', flush=True)
 pump();app.sekme_degistir('indir')
 image=out/'synthetic-cover.png';Image.new('RGB',(320,180),'#607080').save(image)
 p.metadata={'title':'Synthetic fixture','has_audio':True,'_thumbnail':str(image)}
 for fmt,var in p.outputs_ui.selected.items():var.set(fmt in ('MP3','WAV','MP4','MOV'))
 p.outputs_ui.refresh();p.outputs_ui.cover_selected.set(True)
 expected=p.outputs_ui.snapshot();assert len(expected)==5
 assert p.outputs_ui.photo is not None and p.outputs_ui.cover_box.cget('state')=='normal'
 for width,height in ((1300,880),(1050,720)):
  app.geometry(f'{width}x{height}')
  for cut in (False,True,False):
   print(f'DOWNLOAD_UI_STAGE width={width} cuts={cut}', flush=True)
   model=p.model;p.switch_mode(cut);pump()
   assert p.model is model and p.outputs_ui.snapshot()==expected
   assert p.cut_mode==cut and bool(p.main.winfo_ismapped())==cut
   assert not p.asset_buttons and p.outputs_ui.frame.winfo_ismapped()
   rows.append(dict(width=width,cuts=cut,status='PASS'))
 p.metadata={'has_audio':False};p.outputs_ui.refresh();pump()
 assert not p.outputs_ui.cover_selected.get()
 assert p.outputs_ui.cover_box.cget('state')=='disabled'
 assert all(not p.outputs_ui.selected[f].get() for f in ('MP3','WAV','FLAC','AAC'))
 assert not errors,errors
 (out/'results.json').write_text(json.dumps(dict(rows=rows,errors=errors,thumbnail='synthetic fixture',network_used=False),indent=2))
 print('MULTI_OUTPUT_UI_PASS',len(rows),flush=True)
finally:
 faulthandler.cancel_dump_traceback_later()
 p.close();app.destroy()
