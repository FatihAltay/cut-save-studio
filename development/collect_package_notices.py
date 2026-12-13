"""Collect available notices, explicitly retaining unresolved release obligations."""
from pathlib import Path
import importlib.metadata
import shutil
import sys


def collect(bundle, ffmpeg_root, vlc_root, pyz=None):
    bundle=Path(bundle);licenses=bundle/'THIRD_PARTY_LICENSES';licenses.mkdir(exist_ok=True)
    for root,prefix in [(Path(ffmpeg_root).parent,'FFmpeg'),(Path(vlc_root),'VLC')]:
        for name in ('LICENSE','LICENSE.txt','COPYING.txt','README.txt','AUTHORS.txt'):
            file=root/name
            if file.is_file():shutil.copyfile(file,licenses/(prefix+'-'+name))
    rows=[]
    names={'pyinstaller','customtkinter','tkinterdnd2','pillow','python-vlc','yt-dlp','yt-dlp-ejs','fastapi','pydantic','darkdetect','packaging','pyperclip'}
    if sys.platform == 'win32':
        names.add('pywin32')
    if pyz:
        from PyInstaller.archive.readers import ZlibArchiveReader
        mapping=importlib.metadata.packages_distributions()
        for module in ZlibArchiveReader(str(pyz)).toc:
            names.update(mapping.get(module.split('.')[0],[]))
    for name in sorted(names):
        dist=importlib.metadata.distribution(name);rows.append(name+' '+dist.version)
        for file in dist.files or []:
            if (any(n in file.name.upper() for n in ('LICENSE','COPYING','NOTICE')) or 'sboms' in file.parts) and file.suffix not in ('.py','.pyc'):
                src=Path(dist.locate_file(file))
                if src.is_file():
                    target=licenses/name/str(file).replace('..','_').replace(':','_')
                    target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,target)
    python_license=Path(sys.base_prefix)/'LICENSE.txt'
    if python_license.is_file():shutil.copyfile(python_license,licenses/'Python-LICENSE.txt')
    for source in bundle.rglob('license.terms'):
        if licenses not in source.parents:shutil.copyfile(source,licenses/('_'.join(source.parts[-3:])))
    deno_notice=Path(__file__).parent/'licenses/Deno-2.9.6-LICENSE.md'
    if deno_notice.is_file():shutil.copyfile(deno_notice,licenses/deno_notice.name)
    (bundle/'THIRD_PARTY_NOTICES.txt').write_text('Cut Save Studio beta — third-party notices; license review remains incomplete\n'+'\n'.join(rows)+
        '\nNative FFmpeg, libVLC, Deno, Python and Tk are bundled.\n'
        'A complete native/transitive license inventory, corresponding sources/build details and redistribution review remain required. '
        'Included notices do not prove all obligations are fulfilled. No publisher signature is claimed.\n'
        'https://www.ffmpeg.org/legal.html\nhttps://download.videolan.org/vlc/3.0.24/\n'
        'https://github.com/denoland/deno/tree/v2.9.6\n',encoding='utf-8')
