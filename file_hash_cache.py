"""SHA-256 of a local file, computed once while the file stays unchanged.

Desktop downloads check the same file at several steps (prepared source,
queue entry, finishing, published hard link). Hashing a 4K download takes
about 0.8 s each time. The result is kept per file identity: device, file ID,
size, modification time and change time. The change time (NTFS ChangeTime on
Windows, st_ctime elsewhere) moves on every write, even when the modification
time is set back, so a rewritten file is always read again. Unknown identity
(no file ID or no change time) is never cached.
"""
import hashlib
import os
import sys
import threading
from pathlib import Path

_lock = threading.Lock()
_known = {}


def _change_time(path, st):
    if sys.platform != 'win32':
        return st.st_ctime_ns
    import ctypes, msvcrt
    from ctypes import wintypes

    class FILE_BASIC_INFO(ctypes.Structure):
        _fields_ = [('CreationTime', ctypes.c_longlong), ('LastAccessTime', ctypes.c_longlong),
                    ('LastWriteTime', ctypes.c_longlong), ('ChangeTime', ctypes.c_longlong),
                    ('FileAttributes', wintypes.DWORD)]
    try:
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.GetFileInformationByHandleEx.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        info = FILE_BASIC_INFO()
        with open(path, 'rb') as f:
            if not kernel.GetFileInformationByHandleEx(msvcrt.get_osfhandle(f.fileno()), 0, ctypes.byref(info), ctypes.sizeof(info)):
                return None
        return info.ChangeTime
    except (OSError, AttributeError, ValueError):
        return None


def _identity(path):
    st = os.stat(path)
    change = _change_time(path, st)
    if not st.st_ino or change is None:
        return None
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, change)


def sha256(path):
    path = Path(path)
    key = _identity(path)
    if key:
        with _lock:
            known = _known.get(key)
        if known:
            return known
    with path.open('rb') as stream:
        value = hashlib.file_digest(stream, 'sha256').hexdigest()
    if key and _identity(path) == key:
        with _lock:
            if len(_known) >= 256:
                _known.clear()
            _known[key] = value
    return value


def link(source, target):
    """os.link that keeps a known digest: our own new link changes only the change time."""
    before = _identity(source)
    os.link(source, target)
    after = _identity(source)
    if before and after and before[:4] == after[:4]:
        with _lock:
            known = _known.get(before)
            if known:
                _known[after] = known
