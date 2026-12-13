"""Atomic history transactions within one application process."""
import json
import os
import tempfile
import threading
from pathlib import Path

_lock = threading.RLock()


def update_history(path, transform):
    path = Path(path)
    with _lock:
        records = json.loads(path.read_text(encoding='utf-8')) if path.exists() else []
        if not isinstance(records, list) or any(not isinstance(r, dict) for r in records):
            raise ValueError('Geçmiş dosyasının biçimi geçersiz; mevcut dosya korunuyor.')
        updated = transform(records)
        path.parent.mkdir(parents=True, exist_ok=True)
        # The temporary file shares the destination volume so replace is atomic.
        fd, temporary = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                json.dump(updated, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return updated
