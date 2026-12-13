"""Modern stills reuse bounded photo preparation; original files remain untouched."""
from pathlib import Path
import uuid,threading
from edit_engine import RenderCancelled

PHOTO_EXTENSIONS={'.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff'}
_prepare_slot=threading.Semaphore(1)

def prepare_still(path, seconds, owner):
    while not _prepare_slot.acquire(timeout=.1):
        if owner.cancelled.is_set():raise RenderCancelled()
    try:
        if owner.cancelled.is_set():raise RenderCancelled()
        return _prepare_still(path,seconds,owner)
    finally:_prepare_slot.release()

def _prepare_still(path, seconds, owner):
    from web.limits import media_kind,check_size
    from web.photo_sequence import photo_source
    from platform_compat import user_directory
    path=Path(path).resolve(strict=True)
    check_size('photo',path.stat().st_size)
    if media_kind(path,True)['kind']!='photo':raise ValueError('Fotoğraf dosyası bekleniyor.')
    root=user_directory('cache')/'edit-photos'
    root.mkdir(parents=True,exist_ok=True)
    # Do not remove old media or queue inputs to free capacity automatically.
    if sum(1 for p in root.iterdir() if p.is_dir())>=64:raise ValueError('Fotoğraf hazırlama sınırı: 64. Eski kurgu kuyruklarını kontrol edin.')
    folder=root/uuid.uuid4().hex;folder.mkdir()
    source,_=photo_source({'path':path,'folder':folder},seconds,owner)
    return source.path
