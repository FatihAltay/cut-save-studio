"""Manual private CI candidate build. Unapproved native runtime sets fail closed."""
import argparse, hashlib, json, os, platform, shutil, subprocess, sys, urllib.request, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('--target',required=True);a=p.parse_args()
    config=json.loads((ROOT/'development/native-runtime-lock.json').read_text())[a.target]
    if config['status']!='PINNED':
        raise SystemExit('BLOCKED: '+config['reason'])
    if a.target!='windows-x64' or sys.platform!='win32' or platform.machine().lower() not in ('amd64','x86_64'):
        raise SystemExit('Native platform mismatch')
    root=ROOT/'development/build/ci';root.mkdir(parents=True,exist_ok=True)
    paths={}
    for name,item in config.items():
        if not isinstance(item,dict):continue
        suffix='.7z' if '.7z' in item['url'] else '.zip'
        archive=root/(name+suffix)
        # One bounded retry, cache accepted only after its pinned hash is checked.
        valid=lambda:archive.is_file() and hashlib.file_digest(archive.open('rb'),'sha256').hexdigest()==item['sha256']
        if not valid():
            for attempt in range(2):
                try:
                    with urllib.request.urlopen(item['url'],timeout=45) as response,archive.open('wb') as stream:shutil.copyfileobj(response,stream)
                    if not valid():raise ValueError('Pinned checksum mismatch: '+name)
                    break
                except Exception:
                    if attempt:raise
        dest=root/name;dest.mkdir(exist_ok=True)
        subprocess.run(['7z','x','-y',str(archive),'-o'+str(dest)],check=True,stdout=subprocess.DEVNULL)
        paths[name]=dest
    ff=next(paths['ffmpeg'].rglob('ffmpeg.exe')).parent
    vlc=next(paths['vlc'].rglob('libvlc.dll')).parent
    deno=next(paths['deno'].rglob('deno.exe'))
    nsis=next(paths['nsis'].rglob('makensis.exe'))
    supplement=ROOT/'development/licenses/windows-beta6-notices.zip'
    if hashlib.sha256(supplement.read_bytes()).hexdigest()!='85212742d24bc0365dc5795c5251b8acaf8357a19c4dad1debc101b68b7457dc':
        raise RuntimeError('Notice supplement checksum mismatch')
    notices=root/'notices';notices.mkdir()
    with zipfile.ZipFile(supplement) as archive:
        if len(archive.infolist())>100 or sum(x.file_size for x in archive.infolist())>2_000_000:
            raise RuntimeError('Unexpected notice archive size')
        for item in archive.infolist():
            if not (notices/item.filename).resolve().is_relative_to(notices.resolve()):
                raise RuntimeError('Unsafe notice archive path')
        archive.extractall(notices)
    closure=json.loads((notices/'LICENSE_CLOSURE_STATUS.json').read_text())
    native={'deno.exe':deno,'ffmpeg.exe':ff/'ffmpeg.exe','ffprobe.exe':ff/'ffprobe.exe',
            'libvlc.dll':vlc/'libvlc.dll','libvlccore.dll':vlc/'libvlccore.dll'}
    for name, path in native.items():
        if hashlib.file_digest(path.open('rb'),'sha256').hexdigest()!=closure['inputs'][name]:
            raise RuntimeError('Notice/runtime identity mismatch: '+name)
    out=root/'onedir'
    subprocess.run([sys.executable,str(ROOT/'development/build_desktop.py'),'--ffmpeg-root',str(ff),'--vlc-root',str(vlc),'--deno',str(deno),'--output',str(out),'--notices-root',str(notices)],check=True)
    exe=out/'CutSaveStudio/CutSaveStudio.exe'
    env={**os.environ,'PATH':os.environ['SystemRoot']+'\\System32;'+os.environ['SystemRoot']}
    subprocess.run([str(exe),'--scs-runtime-check',str(root/'runtime.json')],check=True,env=env,timeout=120)
    subprocess.run([str(exe),'--scs-media-check',str(root/'media-check')],check=True,env=env,timeout=180)
    if not (root/'media-check/results.json').is_file():raise RuntimeError('Missing frozen media evidence')
    subprocess.run([sys.executable,str(ROOT/'development/package_windows.py'),'--bundle',str(exe.parent),'--makensis',str(nsis),'--output',str(root/'candidate')],check=True)

if __name__=='__main__':main()
