"""Real HTTPS metadata reaching native widgets; no personal state or media."""
import os,sys,time,json,faulthandler
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/test-outputs/unified-metadata-ui';out.mkdir(parents=True,exist_ok=True)
os.environ.update(LOCALAPPDATA=str(out/'local'),APPDATA=str(out/'roaming'),SCS_DEV_STATE_DIR=str(out/'state'))
faulthandler.dump_traceback_later(90,exit=True)
import development.run_dev as mod
from desktop_app import create_app
app=create_app(mod.studio)
errors=[];app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
panel=app.public_url_panel
url='https://raw.githubusercontent.com/mdn/shared-assets/main/videos/flower.mp4'
print('METADATA_UI_CREATED',flush=True)
def wait_for(predicate,seconds=65):
 deadline=time.monotonic()+seconds
 def check():
  if predicate() or time.monotonic()>deadline:app.quit()
  else:app.after(250,check)
 app.after(250,check);app.mainloop()
try:
 app.geometry('1300x880')
 app.after(300,lambda:app.sekme_degistir('indir'))
 app.after(600,lambda:(panel.url.set(url),panel.resolve_now()))  # Resolve button: the result shows when pressed
 wait_for(lambda:bool(panel.metadata))
 assert panel.metadata,(panel.status.cget('text'),errors)
 assert panel.metadata['duration']>0
 assert panel.start_button.cget('state')=='normal'
 assert panel.values()['resolution']
 assert panel.url.get()==url
 for fmt,var in panel.outputs_ui.selected.items():var.set(fmt in ('MP3','WAV','MP4','MOV'))
 panel.outputs_ui.layout();panel.folder=out/'outputs';panel.folder.mkdir(exist_ok=True)
 panel.start_button.invoke()
 wait_for(lambda:not panel.operation)
 assert panel.session.state=='completed',panel.session.error
 assert len(panel.session.result)==4,panel.session.result
 from edit_engine import probe
 for item in panel.session.result:
  assert abs(float(probe(item['path'])['format']['duration'])-panel.metadata['duration'])<.25
 assert not errors,errors
 # Desktop-coordinate capture can show an occluding unrelated application.
 # Do not capture it or mistake nonblack pixels for target-window evidence.
 result=dict(status='PASS',source=url,outputs=panel.session.result,values=panel.values(),callback_errors=errors,visual_acceptance='NOT_VERIFIED')
 (out/('production-results.json' if os.environ.get('SCS_TEST_PRODUCTION') else 'results.json')).write_text(json.dumps(result,indent=2),encoding='utf-8')
 print('REAL_METADATA_UI_PASS',flush=True)
finally:
 panel.close();app.destroy();faulthandler.cancel_dump_traceback_later()
