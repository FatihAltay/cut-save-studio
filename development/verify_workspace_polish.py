"""Run native acceptance sequentially so windows and pointer tests cannot race."""
import os,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
env=dict(os.environ);env.pop('SCS_QUICK_CHECK',None)
for script in ('test_workspace_polish.py','test_workspace_archive.py','test_desktop_design.py','test_workspace_revision.py'):
    print('VERIFY '+script,flush=True)
    subprocess.run([sys.executable,str(root/'development'/script)],cwd=root,env=env,check=True)
print('ALL NATIVE CHECKS COMPLETED',flush=True)
