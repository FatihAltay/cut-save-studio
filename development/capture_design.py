import os,sys,time,importlib.util,ctypes,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/design-evidence';out.mkdir(exist_ok=True)
os.environ.update(LOCALAPPDATA=str(out/'local'),APPDATA=str(out/'roaming'),SCS_DEV_STATE_DIR=str(out/'state'))
spec=importlib.util.spec_from_file_location('launcher',ROOT/'development/run_dev.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
app=mod.studio.ModernDownloaderStudio()
errors=[];app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
from PIL import ImageGrab
def pump(seconds=1):
 end=time.monotonic()+seconds
 while time.monotonic()<end:app.update();time.sleep(.03)
def shot(name):
 app.state('normal');app.geometry('1300x880+20+20');pump();app.lift();app.update()
 hwnd=ctypes.windll.user32.GetParent(app.winfo_id())
 ImageGrab.grab(window=hwnd).save(out/name)
pump();shot('before-home.png');app.sekme_degistir('convert');shot('before-convert.png')
from desktop_design_preview import install
install(app);pump();shot('after-home.png');app.sekme_degistir('convert');shot('after-convert.png')
print(json.dumps(errors));app.destroy()
