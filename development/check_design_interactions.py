import os,sys,time,importlib.util,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/design-evidence'
os.environ.update(LOCALAPPDATA=str(out/'focus-local'),APPDATA=str(out/'focus-roaming'),SCS_DEV_STATE_DIR=str(out/'focus-state'))
spec=importlib.util.spec_from_file_location('launcher',ROOT/'development/run_dev.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
app=mod.studio.ModernDownloaderStudio()
from desktop_design_preview import install
install(app);w=app.design_workspace
app.after(250,app.quit);app.mainloop();app.sekme_degistir('convert')
w.preview_drop.highlight(True);assert w.source.cget('border_width')==2
w.preview_drop.highlight(False);assert w.source.cget('border_width')==0
w.toggle_advanced();app.update();assert w.advanced.winfo_ismapped()
app.state('normal');app.geometry('1300x880+20+20');app.after(250,app.quit);app.mainloop()
from PIL import ImageGrab
import ctypes
ImageGrab.grab(window=ctypes.windll.user32.GetParent(app.winfo_id())).save(out/'advanced-settings.png')
app.destroy();print('PASS native source drag highlight, advanced options')
