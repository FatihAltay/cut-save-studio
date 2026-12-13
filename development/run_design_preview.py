"""Launch the opt-in design with isolated settings; no installed package changes."""
import os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
state=ROOT/'development/design-state';state.mkdir(exist_ok=True)
os.environ.update(LOCALAPPDATA=str(state/'local'),APPDATA=str(state/'roaming'),SCS_DEV_STATE_DIR=str(state))
import run_dev
from desktop_design_preview import install
from desktop_preview_bootstrap import create_app
app=create_app(run_dev.studio)
install(app)
app.title('Cut Save Studio')
def show_preview():
    # A hidden console launch can suppress Windows' first ShowWindow request.
    app.withdraw()
    app.deiconify()
    app.lift()
app.after(150,show_preview)
app.mainloop()
