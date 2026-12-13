import os,sys,runpy
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R));sys.path.insert(0,str(R/'development'))
out=R.parent/'audit-evidence'/'native-manual';out.mkdir(exist_ok=True)
os.environ.update(SCS_DEV_STATE_DIR=str(out/'state'),SCS_DATA_DIR=str(out/'data'),LOCALAPPDATA=str(out/'local'),APPDATA=str(out/'roaming'),SCS_ENV='local')
from native_test_service import install
install(out)
runpy.run_path(str(R/'development/run_dev.py'),run_name='__main__')
