"""Small local-only previews, one worker, bounded pending work and result cache."""
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict
from pathlib import Path
from io import BytesIO
import subprocess
from PIL import Image, ImageOps
from runtime_paths import media_engine

_worker=ThreadPoolExecutor(max_workers=1,thread_name_prefix='library-preview')
_jobs={}
_cache=OrderedDict()

def _decode(path):
    suffix=Path(path).suffix.lower()
    if suffix in {'.jpg','.jpeg','.png','.webp','.tif','.tiff','.bmp'}:
        with Image.open(path) as source: image=ImageOps.exif_transpose(source).convert('RGB')
    elif suffix in {'.mp4','.mkv','.mov','.webm','.avi','.m4v'}:
        result=subprocess.run([media_engine('ffmpeg'),'-v','error','-threads','1','-ss','1','-i',path,
            '-frames:v','1','-vf','scale=160:-2','-f','image2pipe','-vcodec','png','-threads','1','pipe:1'],
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=8,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode or not result.stdout:return None
        with Image.open(BytesIO(result.stdout)) as source:image=source.convert('RGB')
    else:return None
    image.thumbnail((80,60),Image.Resampling.LANCZOS)
    return image

def request(path):
    # A card can disappear while its preview is loading. Collect those completions
    # too, otherwise abandoned futures eventually occupy all pending slots.
    for completed,job in list(_jobs.items()):
        if job.done():
            try:_cache[completed]=job.result()
            except Exception:_cache[completed]=None
            del _jobs[completed]
    while len(_cache)>32:_cache.popitem(last=False)
    try: stat=Path(path).stat();key=(path,stat.st_size,stat.st_mtime_ns)
    except OSError:return None,True
    if key in _cache:
        _cache.move_to_end(key);return _cache[key],True
    future=_jobs.get(key)
    if future is not None and future.done():
        try: image=future.result()
        except Exception:image=None
        del _jobs[key];_cache[key]=image
        while len(_cache)>32:_cache.popitem(last=False)
        return image,True
    if future is None and not _jobs:_jobs[key]=_worker.submit(_decode,path)
    return None,False
