"""Only a permission-denied Deno stdin solver may cross the worker process guard."""
import os,shutil,subprocess
from pathlib import Path

BASE=['--ext=js','--no-code-cache','--no-prompt','--no-remote','--no-lock','--node-modules-dir=none','--no-config']

def runtime_path():
    value=os.environ.get('SCS_DENO_PATH') or shutil.which('deno')
    return str(Path(value).resolve()) if value and Path(value).is_file() else None

def allowed_command(executable,args,path):
    # Windows audit events carry the exact CreateProcess command string.
    if os.name=='nt' and isinstance(args,str) and path:
        commands=[[path,'--version'],[path,'run',*BASE,'--no-npm','--cached-only','-'],[path,'run',*BASE,'--cached-only','-']]
        return (executable is None or Path(executable).resolve()==Path(path)) and args in [subprocess.list2cmdline(c) for c in commands]
    if not path or not isinstance(args,(list,tuple)):return False
    try:
        if Path(executable).resolve()!=Path(path) or Path(args[0]).resolve()!=Path(path):return False
    except (TypeError,OSError,IndexError):return False
    tail=list(args[1:])
    return tail==['--version'] or tail in [
        ['run',*BASE,'--no-npm','--cached-only','-'],
        ['run',*BASE,'--cached-only','-']]

def diagnostics(path):
    """Safe build diagnostics: never return paths, environment or raw stderr."""
    import re
    from importlib.metadata import version,PackageNotFoundError
    data={'runtime_found':bool(path),'deno_version':None,'ejs_version':None,
          'subprocess_exit':None,'status':'runtime_missing'}
    if not path:return data
    try:
        out=subprocess.run([path,'--version'],capture_output=True,text=True,timeout=5)
        data['subprocess_exit']=out.returncode
        if out.returncode:
            data['status']='version_exit_nonzero';return data
        found=re.match(r'deno (\d+)\.(\d+)\.(\d+)',out.stdout)
        if not found:
            data['status']='version_parse_failed';return data
        data['deno_version']='.'.join(found.groups())
        if tuple(map(int,found.groups()))<(2,3,0):
            data['status']='version_unsupported';return data
    except PermissionError:
        data['status']='version_permission_denied';return data
    except subprocess.TimeoutExpired:
        data['status']='version_timeout';return data
    except OSError:
        data['status']='version_execution_failed';return data
    try:
        actual=version('yt-dlp-ejs')
        data['ejs_version']=actual if re.fullmatch(r'[0-9.]+',actual) else 'invalid_version'
    except PackageNotFoundError:
        data['status']='ejs_missing';return data
    data['status']='ready' if actual=='0.8.0' else 'ejs_version_mismatch'
    return data

def ready(path):
    return diagnostics(path)['status']=='ready'

if __name__=='__main__':
    # Docker build gate, not a live YouTube acceptance test.
    import json
    from web.network_guard import install
    path=runtime_path()
    preflight=diagnostics(path)
    print(json.dumps({'stage':'preflight',**preflight}),flush=True)
    if preflight['status']!='ready':raise SystemExit('restricted_js_runtime_unavailable:'+preflight['status'])
    install(path)
    guarded=diagnostics(path)
    print(json.dumps({'stage':'guarded_version',**guarded}),flush=True)
    if guarded['status']!='ready':raise SystemExit('restricted_js_runtime_unavailable:'+guarded['status'])
    # Use the pinned yt-dlp runtime discovery code without extracting a URL.
    from yt_dlp.utils._jsruntime import DenoJsRuntime
    from importlib.metadata import version
    runtime=DenoJsRuntime(path).info
    if not runtime or not runtime.supported:raise SystemExit('yt_dlp_deno_discovery_failed')
    print(json.dumps({'stage':'yt_dlp_discovery','deno_available':True,
                      'deno_version':guarded['deno_version'],'yt_dlp_version':version('yt-dlp'),
                      'ejs_version':guarded['ejs_version'],'remote_components':False}),flush=True)
    check="let denied=0;for(const fn of [()=>fetch('http://127.0.0.1/'),()=>Deno.readTextFile('/etc/passwd'),()=>Deno.env.get('PATH'),()=>new Deno.Command(Deno.build.os==='windows'?'cmd':'sh').output()]){try{await fn()}catch(e){if(e.name==='NotCapable')denied++}}if(denied!==4)Deno.exit(1);console.log('restricted_solver_ok');"
    try:
        result=subprocess.run([path,'run',*BASE,'--no-npm','--cached-only','-'],input=check,text=True,capture_output=True,timeout=20)
    except (OSError,subprocess.TimeoutExpired):
        raise SystemExit('restricted_js_permissions_execution_failed') from None
    print(json.dumps({'stage':'restricted_permissions','subprocess_exit':result.returncode,
                      'all_four_denied':result.stdout.strip()=='restricted_solver_ok'}),flush=True)
    if result.returncode or result.stdout.strip()!='restricted_solver_ok':raise SystemExit('restricted_js_permissions_failed')
    print('Restricted Deno and pinned EJS ready; network/file/env/child access denied')
