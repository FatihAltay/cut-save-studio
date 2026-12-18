"""Isolated real-Tk public navigation smoke; no personal settings or media."""
import os,sys,time,json,importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
OUT=ROOT/'development/test-outputs'/('editor-removal-desktop-'+str(time.time_ns()));OUT.mkdir(parents=True)
os.environ.update(LOCALAPPDATA=str(OUT/'local'),APPDATA=str(OUT/'roaming'),SCS_DEV_STATE_DIR=str(OUT/'state'))
spec=importlib.util.spec_from_file_location('dev_launch',ROOT/'development/run_dev.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
from desktop_app import create_app
app=create_app(mod.studio);errors=[];app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
def pump():
 # A quit that fires during CTk's first draw is lost when mainloop() enters Tk's
 # loop (see test_unified_locales); keep asking until the loop really returned.
 timer=[None]
 def stop():app.quit();timer[0]=app.after(50,stop)
 timer[0]=app.after(300,stop);app.mainloop();app.after_cancel(timer[0])
try:
 app.state('normal');app.geometry('1300x880+20+20');pump()
 assert app.panel_edit is None and not app.f_nav_edit.winfo_ismapped()
 assert 'edit' not in app.design_workspace.nav and not hasattr(app,'open_web_project')
 app.sekme_degistir('edit');pump();assert app.panel_edit is None and app.panel_convert.winfo_ismapped()
 app.sekme_degistir('indir');pump();assert app.public_url_panel.winfo_ismapped() and hasattr(app,'modern_cuts')
 assert len(app.public_url_panel.tab_buttons)==2
 app.public_url_panel.switch_mode(True);pump();assert app.public_url_panel.cut_mode
 app.public_url_panel.switch_mode(False);pump();assert not app.public_url_panel.cut_mode
 assert not errors,errors
 result={'status':'PASS','editor_removed':True,'conversion_navigation':True,'segmented_download_modes':True,'physical_input_tested':False}
 (OUT/'result.json').write_text(json.dumps(result));print(json.dumps(result),str(OUT))
finally:app.destroy()
