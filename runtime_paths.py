"""Runtime assets and engines, independent of any desktop UI.

Frozen applications never fall back to the user's PATH. A server deployment can
set MEDIA_STUDIO_RESOURCE_ROOT to its managed assets directory before startup.
"""
from pathlib import Path
import json
import os
import shutil
import sys

def resource_root():
    return Path(getattr(sys, '_MEIPASS', os.environ.get('MEDIA_STUDIO_RESOURCE_ROOT', Path(__file__).parent)))

def asset(name):
    return resource_root() / name

def media_engine(name):
    if name not in ('ffmpeg', 'ffprobe'):
        raise ValueError('Unknown media engine')
    filename=name+('.exe' if os.name=='nt' else '')
    roots=[resource_root()]
    if getattr(sys,'frozen',False):roots.append(Path(sys.executable).parent)
    for root in roots:
        for folder in (root/'bin',root):
            path=folder/filename
            if path.is_file():return str(path)
    if not getattr(sys,'frozen',False):
        root=Path(__file__).parent
        path=root/'development/tools'/filename
        if path.is_file():return str(path)
        config=root/'development/environment.json'
        if os.name == 'nt' and config.is_file():
            data=json.loads(config.read_text(encoding='utf-8-sig'))
            path=Path(data.get('FFmpeg' if name=='ffmpeg' else 'FFprobe',''))
            if path.is_file():return str(path)
        found=shutil.which(name)
        if found:return found
    from brand_identity import PRODUCT_NAME
    raise FileNotFoundError(f'{PRODUCT_NAME}: {name} bulunamadı. İşletim sisteminize uygun FFmpeg/FFprobe ikililerini uygulamanın bin klasörüne koyun; geliştirmede PATH de kullanılabilir.')
