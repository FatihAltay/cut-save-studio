"""Copy a libVLC runtime without the VLC desktop application/installer.

All plugins are retained: codec capabilities must not be pruned by guesswork.
Only documented runtime/data directories and DLLs are copied into a fresh stage.
"""
from pathlib import Path
import hashlib,json,shutil

def stage(source, destination):
    source,destination=Path(source).resolve(),Path(destination).resolve()
    if not (source/'libvlc.dll').is_file() or not (source/'plugins').is_dir():
        raise ValueError('VLC runtime root missing')
    destination.mkdir(parents=True,exist_ok=False)
    for file in source.glob('*.dll'):
        if file.name.lower()=='axvlc.dll':continue  # Browser ActiveX component, not libVLC.
        shutil.copy2(file,destination/file.name)
    for name in ('plugins','lua','hrtfs','locale'):
        if (source/name).is_dir():shutil.copytree(source/name,destination/name)
    for name in ('COPYING.txt','AUTHORS.txt','THANKS.txt','README.txt'):
        if (source/name).is_file():shutil.copy2(source/name,destination/name)
    rows=[]
    for file in destination.rglob('*'):
        if not file.is_file():continue
        if file.suffix.lower()=='.exe':raise ValueError('Unexpected executable in runtime data')
        with file.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
        rows.append({'file':file.relative_to(destination).as_posix(),'sha256':digest,'size_bytes':file.stat().st_size})
    (destination/'runtime-inventory.json').write_text(json.dumps(rows,indent=2))
    return rows

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--destination',required=True);a=p.parse_args()
    print(len(stage(a.source,a.destination)))
