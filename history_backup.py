"""Plain-text copy of the archive (history) that outlives reinstalls.

history.json keeps only the newest 60 records and lives in the app's config
folder. Every record is also appended to one readable text file in the user's
Documents folder (``Cut Save Studio - Geçmiş Yedeği.txt``). The file is never
shortened by the app, so the full history survives a new version, a clean
reinstall or a lost config folder. Dropping the file (or an old history.json)
onto the settings drawer merges the records back into the archive.

Each record is a readable block; its last line ``kayit: {...}`` holds the
exact JSON record, which is the only thing read back. People may edit or
delete blocks freely.
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from history_store import _lock, update_history

BACKUP_NAME = 'Cut Save Studio - Geçmiş Yedeği.txt'
DATA_PREFIX = 'kayit: '
HISTORY_LIMIT = 60
HEADER = (
    'Cut Save Studio — Geçmiş yedeği / History backup\n'
    'Bu dosya Arşiv\'deki her kaydı saklar ve uygulama tarafından hiç kısaltılmaz.\n'
    'Geri yüklemek için: Ayarlar > Geçmiş yedeği alanına bu dosyayı sürükleyin.\n'
    'Every archive record is kept here. To restore: drag this file onto Settings > History backup.\n'
    '"kayit:" satırlarını değiştirmeyin; bir kaydı silmek için bloğunun tamamını silin.\n'
)


def documents_folder():
    if sys.platform == 'win32':
        try:
            import ctypes
            from ctypes import wintypes
            class GUID(ctypes.Structure):
                _fields_ = [('a', wintypes.DWORD), ('b', wintypes.WORD), ('c', wintypes.WORD), ('d', ctypes.c_ubyte * 8)]
            # FOLDERID_Documents {FDD39AD0-238F-46AF-ADB4-6C85480369C7}; follows OneDrive/folder redirection.
            folder = GUID(0xFDD39AD0, 0x238F, 0x46AF, (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
            pointer = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(folder), 0, None, ctypes.byref(pointer)) == 0:
                try:
                    return Path(pointer.value)
                finally:
                    ctypes.windll.ole32.CoTaskMemFree(pointer)
        except (OSError, AttributeError, ValueError):
            pass
    return Path.home() / 'Documents'


def backup_path(history_file, default_history_file):
    """Documents for the real profile; isolated/test profiles keep it beside their history."""
    history_file = Path(history_file)
    try:
        real = history_file.resolve() == Path(default_history_file).resolve()
    except OSError:
        real = False
    folder = documents_folder() / 'Cut Save Studio' if real else history_file.parent
    return folder / BACKUP_NAME


def record_key(record):
    return json.dumps([record.get(k) for k in ('title', 'path', 'eylem', 'tarih', 'saat')], ensure_ascii=False)


def _moment(record):
    try:
        return datetime.strptime(f"{record.get('tarih', '')} {record.get('saat', '')}", '%d.%m.%Y %H:%M:%S')
    except ValueError:
        return datetime.min


def format_block(record):
    settings = record.get('ayarlar') if isinstance(record.get('ayarlar'), dict) else {}
    lines = [f"── {record.get('tarih', '?')} {record.get('saat', '')} · {record.get('eylem', '')}".rstrip(),
             f"Başlık / Title: {record.get('title', '')}"]
    if settings.get('link'):
        lines.append(f"Link: {settings['link']}")
    lines.append(f"Dosya / File: {record.get('path', '')}")
    if record.get('detaylar'):
        lines.append('Ayrıntı / Details: ' + ' '.join(str(record['detaylar']).split()))
    cuts = settings.get('cuts') or []
    if cuts:
        lines.append(f"Kesitler / Cuts: {len(cuts)}")
    lines.append(DATA_PREFIX + json.dumps(record, ensure_ascii=False))
    return '\n'.join(lines) + '\n\n'


def parse_records(text):
    """Records from a backup text file or an old history.json."""
    stripped = text.lstrip('﻿').strip()
    if stripped.startswith('['):
        data = json.loads(stripped)
        return [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []
    records = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith(DATA_PREFIX):
            try:
                value = json.loads(line[len(DATA_PREFIX):])
            except ValueError:
                continue
            if isinstance(value, dict) and ('title' in value or 'path' in value):
                records.append(value)
    return records


def read_backup(path):
    path = Path(path)
    if not path.is_file():
        return []
    return parse_records(path.read_text(encoding='utf-8', errors='replace'))


def sync(history_file, backup_file):
    """Append every history record the backup does not hold yet; returns how many."""
    history_file, backup_file = Path(history_file), Path(backup_file)
    with _lock:
        try:
            records = json.loads(history_file.read_text(encoding='utf-8')) if history_file.is_file() else []
        except ValueError:
            return 0
        if not isinstance(records, list):
            return 0
        known = {record_key(r) for r in read_backup(backup_file)}
        fresh = [r for r in records if isinstance(r, dict) and record_key(r) not in known]
        if not fresh:
            return 0
        fresh.sort(key=_moment)  # oldest first: the file reads like a log
        backup_file.parent.mkdir(parents=True, exist_ok=True)
        new_file = not backup_file.is_file() or backup_file.stat().st_size == 0
        with open(backup_file, 'a', encoding='utf-8', newline='\n') as stream:
            if new_file:
                stream.write(HEADER + '\n')
            for record in fresh:
                stream.write(format_block(record))
            stream.flush()
            os.fsync(stream.fileno())
        return len(fresh)


def restore(history_file, source):
    """Merge records from ``source`` into history; returns how many were new."""
    records = parse_records(Path(source).read_text(encoding='utf-8', errors='replace'))
    added = 0

    def merge(current):
        nonlocal added
        known = {record_key(r) for r in current}
        fresh = []
        for record in records:
            key = record_key(record)
            if key not in known:
                known.add(key); fresh.append(record)
        added = len(fresh)
        return sorted([*current, *fresh], key=_moment, reverse=True)[:HISTORY_LIMIT]

    update_history(history_file, merge)
    return added, len(records)
