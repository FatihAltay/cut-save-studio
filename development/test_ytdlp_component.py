"""yt-dlp component updater: checksum, self-check, activation, import precedence, rollback.

Offline: a candidate zip is built from the installed yt-dlp package with a
patched version string, and "downloads" are served from memory. The live
GitHub path is exercised by development/live_ytdlp_update.py.
"""
import hashlib, json, os, subprocess, sys, tempfile, zipfile
from pathlib import Path
from unittest.mock import patch
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
tmp = Path(tempfile.mkdtemp(prefix='scs-component-'))
os.environ['SCS_COMPONENT_DIR'] = str(tmp)
import ytdlp_component as yc
import yt_dlp

FAKE = '2099.01.01'
pkg = Path(yt_dlp.__file__).parent
blob = tmp / 'candidate.zip'
with zipfile.ZipFile(blob, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in pkg.rglob('*'):
        if not f.is_file() or '__pycache__' in f.parts:
            continue
        rel = 'yt_dlp/' + f.relative_to(pkg).as_posix()
        if rel == 'yt_dlp/version.py':
            z.writestr(rel, f.read_text(encoding='utf-8').replace(yt_dlp.version.__version__, FAKE))
        else:
            z.write(f, rel)   # includes the vendored YouTube solver scripts
data = b'#!/usr/bin/env python3\n' + blob.read_bytes()   # official asset has a shebang prefix
good = hashlib.sha256(data).hexdigest()
info = {'version': FAKE, 'asset_url': 'https://github.com/yt-dlp/yt-dlp/releases/download/x/yt-dlp',
        'sums_url': 'https://github.com/yt-dlp/yt-dlp/releases/download/x/SHA2-256SUMS'}


def serve(sums):
    def get(url, limit, accept=None):
        return sums.encode() if url.endswith('SUMS') else data
    return get


# 1) wrong checksum is refused and nothing is activated
with patch.object(yc, '_get', serve('0' * 64 + '  yt-dlp\n')):
    try:
        yc.install(info); raise AssertionError('bad checksum accepted')
    except ValueError as exc:
        assert str(exc) == 'component_checksum_mismatch'
assert yc.active() is None

# 2) correct checksum: self-check in a separate process, then activation
with patch.object(yc, '_get', serve(good + '  yt-dlp\n' + '1' * 64 + '  yt-dlp.exe\n')):
    state = yc.install(info)
assert state['version'] == FAKE and yc.active()[1] == FAKE

# 3) the worker import hook really loads the updated copy first
probe = subprocess.run([sys.executable, '-c', 'import sys;sys.path.insert(0,r"%s");import os;os.environ["SCS_COMPONENT_DIR"]=r"%s";'
                        'import ytdlp_component as c;v=c.apply();import yt_dlp;from yt_dlp.version import __version__ as x;'
                        'print(v,x,yt_dlp.__file__)' % (R, tmp)], capture_output=True, text=True, check=True)
version, loaded, where = probe.stdout.split(maxsplit=2)
# The verified zip is imported from its byte-compiled copy (compiled-<sha>), see test_ytdlp_compiled.
assert version == loaded == FAKE and ('.zip' in where or 'compiled-' in where), probe.stdout

# 4) tampering disables the update (falls back to bundled)
zip_path = yc.active()[0]
zip_path.write_bytes(zip_path.read_bytes() + b'x')
assert yc.active() is None
zip_path.write_bytes(data)
assert yc.active() is not None

# 5) explicit return to the bundled version
yc.use_bundled(); assert yc.active() is None and yc.current_version() == yt_dlp.version.__version__
print(json.dumps({'activated': FAKE, 'hook_loaded': where.strip()[-60:]}))
print('PASS checksum refusal, self-check, activation, import precedence, tamper fallback, rollback')
