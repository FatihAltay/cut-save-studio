"""Desktop source admission and category policy; never infer streams from suffixes."""
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess

VIDEO = 'Video Dönüştür'
AUDIO = 'Ses Dönüştür'
EXTRACT = 'Videoyu Sese Dönüştür'
IMAGE = 'Görsel Formatı Değiştir'
PDF = 'Belge / Görsel -> PDF'
FRAMES = 'Video → Fotoğraf'
DOCUMENT = 'Belge Dönüştür (yerel Word)'


@dataclass(frozen=True)
class Source:
    path: str
    categories: tuple
    signature: tuple
    targets: dict | None = None


def signature(path):
    value = Path(path).stat()
    return (value.st_size, value.st_mtime_ns)


def inspect_source(path, ffprobe):
    """Bounded probe, run off the Tk thread. Cover art is not a video source."""
    path = str(Path(path).resolve())
    before = signature(path)
    from PIL import Image, UnidentifiedImageError
    image_source = False
    try:
        with Image.open(path) as image:
            image.verify()
        image_source = True
    except (UnidentifiedImageError, OSError):
        pass
    if image_source:
        categories = (IMAGE, PDF)
    elif Path(path).suffix.lower() in ('.docx', '.rtf', '.odt'):
        from document_convert import available, supported_targets
        if not available() or not supported_targets(path):
            raise ValueError('Yerel Word motoru veya belge hedefi bulunamadı.')
        categories = (DOCUMENT,)
    else:
        result = subprocess.run([ffprobe, '-v', 'error', '-protocol_whitelist', 'file,pipe', '-show_streams', '-of', 'json', path],
            capture_output=True, text=True, encoding='utf-8', timeout=15,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if result.returncode:
            raise ValueError('Kaynak medya okunamadı; geçerli bir ses, video veya görsel seçin.')
        streams = json.loads(result.stdout).get('streams', [])
        video = any(s.get('codec_type') == 'video' and not s.get('disposition', {}).get('attached_pic') for s in streams)
        audio = any(s.get('codec_type') == 'audio' for s in streams)
        categories = ((VIDEO, EXTRACT, FRAMES) if audio else (VIDEO, FRAMES)) if video else ((AUDIO,) if audio else ())
    if not categories or before != signature(path):
        raise ValueError('Kaynak değişti veya desteklenen medya akışı bulunamadı. Dosyayı yeniden seçin.')
    from conversion_matrix import allowed_targets
    from conversion_capabilities import available
    targets = allowed_targets(has_video=VIDEO in categories, has_audio=AUDIO in categories or EXTRACT in categories,
                              is_image=IMAGE in categories, runtime_targets=available()['native'])
    mapped = {VIDEO:'video',AUDIO:'audio',EXTRACT:'audio',IMAGE:'photo'}
    categories = tuple(c for c in categories if c not in mapped or targets.get(mapped[c]))
    if not categories:raise ValueError('Desteklenen çıktı kodlayıcısı bulunamadı.')
    return Source(path, categories, before, targets)


def validate_source(source, path, category, target=None):
    if source is None or source.path != str(Path(path).resolve()) or source.signature != signature(path):
        raise ValueError('Kaynak değişti; dosyayı yeniden seçin.')
    if category not in source.categories:
        raise ValueError('Bu işlem kaynak dosyanın türü için desteklenmiyor.')
    kind = {VIDEO:'video',AUDIO:'audio',EXTRACT:'audio',IMAGE:'photo'}.get(category)
    if target is not None and kind and (source.targets is None or target not in source.targets.get(kind, [])):
        raise ValueError('Bu kaynak veya çalışma motoru için hedef format desteklenmiyor.')


def preferred_target(values, preferred):
    """Invalid persisted/programmatic choices never escape the visible allowlist."""
    return preferred if preferred in values else values[0]
