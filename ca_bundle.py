"""Give curl (curl_cffi, used by yt-dlp) a CA bundle path it can open.

curl on Windows cannot open a CA file whose path has non-ASCII characters
(error 77), e.g. a Windows user name like 'Gökhan' or a folder named 'Dosyaları'. curl_cffi
reads SSL_CERT_FILE once, when it is imported, so this must run before yt-dlp
is imported. Python's own ssl module accepts the same file either way.
"""
import os



def _ascii(path):
    try:
        path.encode('ascii');return True
    except UnicodeEncodeError:
        return False


def _short_path(path):
    """Windows 8.3 alias (ASCII when 8.3 names are enabled on the volume)."""
    try:
        import ctypes
        buffer=ctypes.create_unicode_buffer(32768)
        if ctypes.windll.kernel32.GetShortPathNameW(path,buffer,len(buffer)):return buffer.value
    except Exception:pass
    return None


def ensure_ascii_ca(base=None):
    """Point SSL_CERT_FILE at an ASCII path of certifi's bundle. Returns the path used, or None."""
    if os.name!='nt' or os.environ.get('SSL_CERT_FILE'):return None
    try:
        import certifi
        source=certifi.where()
    except Exception:return None
    if _ascii(source):return None
    short=_short_path(source)
    if short and _ascii(short) and os.path.isfile(short):
        os.environ['SSL_CERT_FILE']=short;return short
    # 8.3 names disabled: copy to a machine-wide ASCII folder. The name carries the
    # content hash, so a certifi update gets a new file and no Windows user ever
    # overwrites another user's copy; writing via a temp file keeps readers safe.
    import hashlib
    try:
        with open(source,'rb') as handle:data=handle.read()
    except OSError:return None
    name='cacert-'+hashlib.sha256(data).hexdigest()[:12]+'.pem'
    for root in filter(None,(base,os.environ.get('ProgramData'),os.environ.get('PUBLIC'),'C:\\ProgramData')):
        target=os.path.join(root,'CutSaveStudio',name)
        if not _ascii(target):continue
        try:
            if not os.path.isfile(target):
                os.makedirs(os.path.dirname(target),exist_ok=True)
                temp=f'{target}.{os.getpid()}.tmp'
                with open(temp,'wb') as handle:handle.write(data)
                os.replace(temp,target)
            with open(target,'rb') as handle:
                if handle.read()!=data:continue
            os.environ['SSL_CERT_FILE']=target;return target
        except OSError:continue
    return None
