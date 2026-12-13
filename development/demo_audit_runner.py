"""Bounded, isolated demo regression runner; no production credentials or media."""
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT.parent / 'audit-evidence' / ('regression-' + str(time.time_ns()))
OUT.mkdir(parents=True, exist_ok=True)
if os.name == 'nt':
    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    kernel.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x4000)
    kernel.SetProcessAffinityMask(kernel.GetCurrentProcess(), 3)
env = dict(os.environ)
env.update(SCS_ENV='local', SCS_WEB_DATA=str(OUT/'web'), SCS_DATA_DIR=str(OUT/'data'),
           SCS_DEV_STATE_DIR=str(OUT/'state'), LOCALAPPDATA=str(OUT/'local'),
           APPDATA=str(OUT/'roaming'), PYTHONPATH=str(ROOT), OMP_NUM_THREADS='2',
           OPENBLAS_NUM_THREADS='2', PYTHONIOENCODING='utf-8')
for key in list(env):
    if key.startswith('SCS_') and key not in ('SCS_ENV','SCS_WEB_DATA','SCS_DATA_DIR','SCS_DEV_STATE_DIR'):
        env.pop(key)
tests = sys.argv[1:] or '''source_target_matrix desktop_conversion_filter output_budget_boundaries
conversion_validation multi_output audio_scope unified_download media_edge_acceptance
output_naming download_guard network_policy_offline queue_atomic_write publication_retry
editor_queue_projection portable_project native_layer_duration conversion_project_settings
native_source_settings native_file_drop native_drop_workspaces demo_pairwise
codec_selection native_workflow_ui native_resize_ui native_rough_ui native_layers_ui
unified_download_ui download_index_cache demo_frame_exports demo_rehearsal'''.split()
rows=[]
run_root=OUT/'isolated-state'/(str(os.getpid())+'-'+str(time.time_ns()))
for name in tests:
    start=time.monotonic()
    log=OUT/(name+'.log')
    test_root=run_root/name
    child_env=dict(env,SCS_WEB_DATA=str(test_root/'web'),SCS_DATA_DIR=str(test_root/'data'),
                   SCS_DEV_STATE_DIR=str(test_root/'state'),LOCALAPPDATA=str(test_root/'local'),
                   APPDATA=str(test_root/'roaming'))
    with log.open('w',encoding='utf-8') as handle:
        child=subprocess.Popen([sys.executable,str(ROOT/'development'/('test_'+name+'.py'))],cwd=ROOT,env=child_env,stdout=handle,stderr=subprocess.STDOUT)
        try:
            code=child.wait(timeout=900 if name=='conversion_matrix' else 180)
            status='PASS' if code==0 else 'FAIL'
        except subprocess.TimeoutExpired:
            subprocess.run(['taskkill','/PID',str(child.pid),'/T','/F'],capture_output=True)
            child.wait()
            code=None;status='TIMEOUT'
    row=dict(test=name,status=status,exit=code,seconds=round(time.monotonic()-start,2),log=str(log))
    rows.append(row)
    (OUT/('results-'+str(os.getpid())+'.json')).write_text(json.dumps(rows,indent=2),encoding='utf-8')
    print(json.dumps(row),flush=True)
    if status == 'TIMEOUT':
        print('STOPPED after timeout; remaining tests not started', flush=True)
        break
print('FINISHED',len(rows),'PASS',sum(r['status']=='PASS' for r in rows),flush=True)
