"""Deterministic build diagnostics and POSIX audit regression on any host."""
import json, os, subprocess, sys, unittest
from pathlib import Path
from unittest.mock import patch
from importlib.metadata import PackageNotFoundError

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from web.js_runtime import diagnostics

class BuildGate(unittest.TestCase):
    def test_diagnostics(self):
        cases=[(None,None,'runtime_missing'),
               (PermissionError('private path'),'0.8.0','version_permission_denied'),
               (OSError('private path'),'0.8.0','version_execution_failed'),
               (subprocess.TimeoutExpired('private path',5),'0.8.0','version_timeout'),
               (subprocess.CompletedProcess([],1,'','private'),'0.8.0','version_exit_nonzero'),
               (subprocess.CompletedProcess([],0,'unexpected secret',''),'0.8.0','version_parse_failed'),
               (subprocess.CompletedProcess([],0,'deno 2.2.0',''),'0.8.0','version_unsupported'),
               (subprocess.CompletedProcess([],0,'deno 2.9.6\nv8 example',''),PackageNotFoundError(),'ejs_missing'),
               (subprocess.CompletedProcess([],0,'deno 2.9.6',''),'0.7.0','ejs_version_mismatch'),
               (subprocess.CompletedProcess([],0,'deno 2.9.6',''),'0.8.0','ready')]
        for result,ejs,status in cases:
            with self.subTest(status=status),patch('web.js_runtime.subprocess.run') as run,patch('importlib.metadata.version') as version:
                if isinstance(result,Exception):run.side_effect=result
                else:run.return_value=result
                if isinstance(ejs,Exception):version.side_effect=ejs
                else:version.return_value=ejs
                data=diagnostics('private path' if result else None)
                self.assertEqual(data['status'],status)
                self.assertNotIn('private',json.dumps(data));self.assertNotIn('secret',json.dumps(data))

    def test_posix_double_event_and_denials(self):
        code='''
import sys,subprocess,socket
from pathlib import Path
from web.js_runtime import BASE
from web.network_guard import install
p=str(Path('development/tools/deno-2.9.6/deno.exe').resolve())
install(p)
for tail in [['--version'],['run',*BASE,'--no-npm','--cached-only','-'],['run',*BASE,'--cached-only','-']]:
    sys.audit('subprocess.Popen',p,[p,*tail],None,None)
    sys.audit('os.posix_spawn',p,[p,*tail],{})
for event in ['subprocess.Popen','os.posix_spawn']:
    for exe,args in [(p,[p,'eval','1']),(p,[p,'run','--allow-all','-']),(p,[p,'run',*BASE,'--allow-net','-']),('sh',['sh','-c','true'])]:
        try:sys.audit(event,exe,args,None,None) if event=='subprocess.Popen' else sys.audit(event,exe,args,{})
        except PermissionError:pass
        else:raise AssertionError('unsafe launch allowed')
for event,args in [('os.system',('echo unsafe',)),('socket.connect',(socket.socket(),('127.0.0.1',80)))]:
    try:sys.audit(event,*args)
    except PermissionError:pass
    else:raise AssertionError('unsafe operation allowed')
print('PASS both audit paths exact allowlist and forbidden commands/network')
'''
        p=subprocess.run([sys.executable,'-c',code],cwd=ROOT,text=True,capture_output=True,timeout=15)
        self.assertEqual(p.returncode,0,p.stderr)

if __name__=='__main__':unittest.main(verbosity=2)
