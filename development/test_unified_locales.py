"""Multi-output scope/copy/layout at 31 locales and 100/125/150% CTk scaling."""
import os,sys,json,faulthandler
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/test-outputs/multi-output-locales';out.mkdir(parents=True,exist_ok=True)
os.environ.update(LOCALAPPDATA=str(out/'local'),APPDATA=str(out/'roaming'),SCS_DEV_STATE_DIR=str(out/'state'))
import development.run_dev as dev
from desktop_app import create_app
import localization,customtkinter
from download_scope_copy import copy,ROWS
from download_thumbnail_copy import ROWS as THUMBNAILS,LABELS
faulthandler.dump_traceback_later(420,exit=True)
scale=float(os.environ.get('SCS_TEST_SCALE','1'));customtkinter.set_widget_scaling(scale);customtkinter.set_window_scaling(1)
app=create_app(dev.studio);p=app.public_url_panel;rows=[];errors=[]
app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
def pump(ms=350):
 # CTk's first mainloop() draws the window (update) before it enters Tk's loop,
 # and entering the loop clears a quit that fired during that draw: with a slow
 # start the single after(ms, quit) was lost and the test waited forever. Keep
 # asking until the loop has really returned.
 timer=[None]
 def stop():app.quit();timer[0]=app.after(50,stop)
 timer[0]=app.after(ms,stop);app.mainloop();app.after_cancel(timer[0])
def measured():return [p.outputs_ui.cover_box,*p.tab_buttons,*p.outputs_ui.boxes.values(),*(m for menus in p.outputs_ui.controls.values() for m in menus)]
def settle(limit=8):
 # One language change keeps the event loop busy for 0.5-1.4 s, so a fixed
 # 350 ms wait measured half-applied layouts (a resize still in flight looked
 # like a 54 px overflow). Wait until the geometry stops changing instead.
 import time
 end=time.monotonic()+limit;last=None;same=0
 while time.monotonic()<end:
  pump(120);now=(p.body.winfo_rootx(),p.body.winfo_width(),tuple((w.winfo_rootx(),w.winfo_width()) for w in measured()))
  same=same+1 if now==last else 0;last=now
  if same>=2:return
 raise AssertionError('layout did not settle')
try:
 pump();app.sekme_degistir('indir')
 for var in p.outputs_ui.selected.values():var.set(True)
 assert set(ROWS)==set(THUMBNAILS)==set(LABELS)==set(localization.LANGUAGES)
 for width,height in ((1300,880),(1050,720)):
  app.geometry(f'{width}x{height}');pump();settle()
  for code in ROWS:
   localization.set_language(code);pump();settle()
   assert [b.cget('text') for b in p.tab_buttons]==[copy(code)['whole'],copy(code)['cuts']],(code,[b.cget('text') for b in p.tab_buttons],copy(code))
   assert p.outputs_ui.cover_hint.cget('text')==THUMBNAILS[code]
   assert p.outputs_ui.cover_box.cget('text')==LABELS[code]
   right=p.body.winfo_rootx()+p.body.winfo_width()
   for widget in measured():
    assert widget.winfo_rootx()+widget.winfo_width()<=right+2,(scale,width,code,str(widget),'overflow')
   rows.append(dict(scale=scale,width=width,language=code,status='PASS'))
  print('LOCALE_WIDTH_PASS',scale,width,flush=True)
 assert not errors,errors
 (out/f'{scale}-results.json').write_text(json.dumps(dict(rows=rows,errors=errors,visual_acceptance='NOT_VERIFIED'),indent=2))
 print('MULTI_LOCALE_PASS',len(rows),flush=True)
finally:p.close();app.destroy();faulthandler.cancel_dump_traceback_later()
