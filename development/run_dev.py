"""Launch the canonical root source with isolated development data."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
sys.dont_write_bytecode = True
if __name__ == "__main__":
    import startup_splash
    startup_splash.show(Path(os.environ.get('SCS_DEV_STATE_DIR', str(ROOT / 'state'))) / 'settings.json')
from runtime_paths import media_engine
os.environ["PATH"] = str(Path(media_engine('ffmpeg')).parent) + os.pathsep + os.environ.get("PATH", "")
for folder in ("state", "logs", "media", "output"):
    (ROOT / folder).mkdir(exist_ok=True)
state_root=Path(os.environ.get('SCS_DEV_STATE_DIR',str(ROOT/'state')))
state_root.mkdir(parents=True,exist_ok=True)
settings = state_root / "settings.json"
if not settings.exists():
    settings.write_text(json.dumps({"indir_klasor": str(ROOT / "output"),
        "conv_klasor": str(ROOT / "output"), "cookie_dosyasi": ""}), encoding="utf-8")

spec = importlib.util.spec_from_file_location("studio_dev", ROOT.parent / "StudioPro.py")
studio = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = studio
spec.loader.exec_module(studio)
studio.SETTINGS_FILE = str(settings)
studio.HISTORY_FILE = str(state_root / "history.json")
studio.CLIPBOARD_AVAILABLE = False

if __name__ == "__main__":
    from desktop_app import create_app
    app = create_app(studio)
    from brand_identity import PRODUCT_NAME
    app.title(PRODUCT_NAME + " - GELISTIRME TESTI")
    def report_callback_exception(exc, value, tb):
        traceback.print_exception(exc, value, tb, file=sys.stderr)
        sys.stderr.flush()
    app.report_callback_exception = report_callback_exception
    import crash_log
    crash_log.install('modern-dev', Path(os.environ.get('SCS_CRASH_DIR', str(ROOT / 'logs' / 'crash'))))
    crash_log.attach_tk(app, dialog=os.environ.get('SCS_CRASH_DIALOG') != '0', echo=True)
    if os.environ.get('SCS_GUI_AUDIT'):
        def audit_key(event):
            print(json.dumps({'event':'key','keysym':event.keysym,'char':event.char,'state':event.state,'widget':str(event.widget),'focus':str(app.focus_get())}),flush=True)
        app.bind('<KeyPress>',audit_key,add='+')
        def audit_scroll(event=None):
            frame=app.gecmis_listesi;canvas=frame._parent_canvas
            print(json.dumps({'event':'archive_scroll','delta':getattr(event,'delta',None),
                'widget':str(getattr(event,'widget','')), 'view':canvas.yview(),
                'bbox':canvas.bbox('all'),'manager':frame.winfo_manager(),
                'bar_mapped':bool(frame._scrollbar.winfo_ismapped()),
                'bar_geometry':frame._scrollbar.winfo_geometry(),
                'callback':str(canvas.cget('yscrollcommand'))}),flush=True)
        app.bind_all('<MouseWheel>',audit_scroll,add='+')
        app.after(1600,audit_scroll)
    def report_ready():
        print(json.dumps({"status": "UI_READY", "pid": os.getpid(),
            "geometry": app.geometry(), "mapped": bool(app.winfo_ismapped()),
            "settings": studio.SETTINGS_FILE, "history": studio.HISTORY_FILE,
            "output": app.hedef_klasor, "clipboard_monitor": False}), flush=True)
    app.after(1500, report_ready)
    app.mainloop()
