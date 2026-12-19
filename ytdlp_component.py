"""Self-updating yt-dlp component.

Sites change often and yt-dlp follows them within days, so a free downloader
must not wait for a full app release. The app keeps its bundled yt-dlp and may
additionally install the official release zip (the ``yt-dlp`` zipimport asset
of github.com/yt-dlp/yt-dlp) into the user's cache folder:

* the asset is verified against the release's ``SHA2-256SUMS`` file,
* it is test-imported in a separate process before it is activated,
* the URL worker loads it with an import hook that takes precedence over the
  bundled copy (also inside a frozen PyInstaller app),
* the bundled version is always one click away ("Paketli sürüme dön"), and an
  updated copy that fails its check is never activated.

Only release metadata and the two release files are downloaded; nothing about
the user is sent.
"""
import hashlib
import importlib.machinery
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

RELEASES = 'https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest'
ASSET = 'yt-dlp'
SUMS = 'SHA2-256SUMS'
CHECK_INTERVAL = 6 * 3600
USER_AGENT = 'CutSaveStudio-ComponentUpdater'
TIMEOUT = 30
MAX_ASSET_BYTES = 80 * 1024 * 1024


def folder():
    if os.environ.get('SCS_COMPONENT_DIR'):
        return Path(os.environ['SCS_COMPONENT_DIR']) / 'yt-dlp'
    from platform_compat import user_directory
    return user_directory('cache') / 'components' / 'yt-dlp'


def _state_file():
    return folder() / 'active.json'


def bundled_version():
    try:
        from yt_dlp.version import __version__
        return __version__
    except Exception:
        return None


def read_state():
    try:
        data = json.loads(_state_file().read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_state(data):
    path = _state_file(); path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(data, indent=2), encoding='utf-8')
    os.replace(temp, path)


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def active():
    """(zip_path, version) of a verified active update, or None."""
    state = read_state()
    if not state.get('enabled', True) or not state.get('file'):
        return None
    path = folder() / state['file']
    try:
        if path.resolve().parent != folder().resolve() or not path.is_file() or digest(path) != state.get('sha256'):
            return None
    except OSError:
        return None
    return path, state.get('version')


class _Finder:
    """Resolve yt_dlp and its submodules from the update zip before any other importer."""
    def __init__(self, zip_path):
        self.zip = str(zip_path)

    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'yt_dlp':
            return importlib.machinery.PathFinder.find_spec(fullname, [self.zip])
        if fullname.startswith('yt_dlp.'):
            return importlib.machinery.PathFinder.find_spec(fullname, path)
        return None


SOLVER_INFO = 'yt_dlp/extractor/youtube/jsc/_builtin/vendor/_info.py'
PYPI = 'https://pypi.org/pypi/yt-dlp-ejs/{version}/json'


class _SolverFinder(_Finder):
    """Resolve yt_dlp_ejs (YouTube challenge solver) from its matching wheel.

    A newer yt-dlp rejects an older solver package; the official release zip
    does not contain the complete solver, so the exact version it requires is
    installed next to it (verified against PyPI's SHA-256).
    """
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'yt_dlp_ejs':
            return importlib.machinery.PathFinder.find_spec(fullname, [self.zip])
        if fullname.startswith('yt_dlp_ejs.'):
            return importlib.machinery.PathFinder.find_spec(fullname, path)
        return None


_SOLVER_CACHE = {}


def required_solver(zip_path):
    """Solver version an update zip requires, or None for releases without one.

    Remembered per file (path, size, mtime): reading the zip's directory of
    ~1000 entries on every Settings open held the interpreter lock while the
    drawer was being painted.
    """
    try:
        stat = os.stat(zip_path)
        key = (str(zip_path), stat.st_size, stat.st_mtime_ns)
    except OSError:
        key = None
    if key is not None and key in _SOLVER_CACHE:
        return _SOLVER_CACHE[key]
    value = _read_required_solver(zip_path)
    if key is not None:
        _SOLVER_CACHE[key] = value
    return value


def _read_required_solver(zip_path):
    import re, zipfile
    try:
        with zipfile.ZipFile(zip_path) as z:
            text = z.read(SOLVER_INFO).decode('utf-8', 'replace')
    except (OSError, KeyError, zipfile.BadZipFile):
        return None
    m = re.search(r"VERSION\s*=\s*['\"]([0-9][0-9.]*)['\"]", text)
    return m.group(1) if m else None


def bundled_solver():
    try:
        import yt_dlp_ejs
        return str(yt_dlp_ejs.version)
    except Exception:
        return None


def prepared(zip_path, sha256):
    """Extracted, byte-compiled copy of a verified update zip, or None.

    Importing yt-dlp straight from the release zip compiles every module again
    on each worker start: 2.5-4 s on every inspect, download and preview
    (measured 18 Dec 2026: inspect 5.3-7.0 s with the zip, 2.7-2.9 s bundled).
    The copy is made once and then imports from cached bytecode. It belongs to
    the zip's verified SHA-256 (marker file); anything unexpected falls back to
    the zip itself.
    """
    import compileall, shutil, zipfile
    if not sha256 or len(str(sha256)) != 64:
        return None
    root = folder(); target = root / ('compiled-' + str(sha256)[:16])
    try:
        if (target / '.source-sha256').read_text(encoding='ascii').strip() == sha256:
            return target
    except OSError:
        pass
    temp = None
    try:
        temp = Path(tempfile.mkdtemp(dir=root, prefix='.compiled-'))
        with zipfile.ZipFile(zip_path) as archive:
            for member in archive.infolist():
                parts = Path(member.filename).parts
                if member.filename.startswith(('/', '\\')) or '..' in parts or ':' in member.filename:
                    raise ValueError('component_unsafe_member')
            archive.extractall(temp)
        compileall.compile_dir(str(temp), quiet=1)
        (temp / '.source-sha256').write_text(sha256, encoding='ascii')
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
        os.replace(temp, target)
        return target
    except Exception:
        if temp is not None:
            shutil.rmtree(temp, ignore_errors=True)
        return None


def _install_hooks(zip_path, solver_path=None):
    if solver_path:
        sys.meta_path.insert(0, _SolverFinder(solver_path))
    sys.meta_path.insert(0, _Finder(zip_path))


def _solver_file(state):
    if not state.get('solver_file'):
        return None
    path = folder() / state['solver_file']
    try:
        if path.resolve().parent == folder().resolve() and path.is_file() and digest(path) == state.get('solver_sha256'):
            return path
    except OSError:
        pass
    return False   # recorded but missing/tampered: do not use the update


def fetch_solver(version):
    """Download the yt-dlp-ejs wheel of ``version`` from PyPI, verified by its published SHA-256."""
    data = json.loads(_get(PYPI.format(version=version), 2_000_000, 'application/json'))
    wheel = next((u for u in data.get('urls') or [] if u.get('packagetype') == 'bdist_wheel'
                  and str(u.get('url', '')).startswith('https://files.pythonhosted.org/')), None)
    if not wheel or len(str(wheel.get('digests', {}).get('sha256', ''))) != 64:
        raise ValueError('component_solver_unavailable')
    blob = _get(wheel['url'], 20 * 1024 * 1024)
    if hashlib.sha256(blob).hexdigest() != wheel['digests']['sha256']:
        raise ValueError('component_solver_checksum_mismatch')
    name = 'yt_dlp_ejs-' + ''.join(c for c in version if c.isdigit() or c == '.') + '.whl'
    target = folder() / name
    with tempfile.NamedTemporaryFile(dir=folder(), delete=False, suffix='.part') as temp:
        temp.write(blob)
    os.replace(temp.name, target)
    return target, wheel['digests']['sha256']


def apply():
    """Called by the URL worker before importing yt_dlp. Returns the version used."""
    if os.environ.get('SCS_YTDLP_BUNDLED') == '1':
        return bundled_version()
    selected = active()
    if not selected or 'yt_dlp' in sys.modules:
        return bundled_version()
    solver = _solver_file(read_state())
    needed = required_solver(selected[0])
    if solver is False or (solver is None and needed and (bundled_solver() or '').split('.')[:2] != needed.split('.')[:2]):
        # The update needs a solver package we do not have: keep YouTube working with the bundled pair.
        return bundled_version()
    _install_hooks(prepared(selected[0], read_state().get('sha256')) or selected[0], solver)
    return selected[1]


def _get(url, limit, accept=None):
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT, **({'Accept': accept} if accept else {})})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler())
    with opener.open(request, timeout=TIMEOUT) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError('component_download_too_large')
    return data


def latest():
    """{'version', 'asset_url', 'sums_url'} of the newest official release."""
    data = json.loads(_get(RELEASES, 2_000_000, 'application/vnd.github+json'))
    assets = {a.get('name'): a.get('browser_download_url') for a in data.get('assets') or []}
    version = str(data.get('tag_name') or '').strip()
    if not version or ASSET not in assets or SUMS not in assets:
        raise ValueError('component_release_incomplete')
    for url in (assets[ASSET], assets[SUMS]):
        if not str(url).startswith('https://github.com/yt-dlp/yt-dlp/releases/download/'):
            raise ValueError('component_release_untrusted_url')
    return {'version': version, 'asset_url': assets[ASSET], 'sums_url': assets[SUMS]}


def _version_key(value):
    return tuple(int(x) for x in str(value).replace('-', '.').split('.') if x.isdigit())


def usable():
    """(zip, solver) the worker will really load, or None for the bundled copy."""
    selected = active()
    if not selected:
        return None
    solver = _solver_file(read_state()); needed = required_solver(selected[0])
    if solver is False or (solver is None and needed and (bundled_solver() or '').split('.')[:2] != needed.split('.')[:2]):
        return None
    return selected[0], solver


def current_version():
    selected = active()
    return selected[1] if selected and usable() else bundled_version()


def check_command(zip_path, solver_path=None):
    """Command that imports the candidate in a clean process and prints its version."""
    extra = [str(solver_path)] if solver_path else []
    if getattr(sys, 'frozen', False):
        return [sys.executable, '--scs-ytdlp-check', str(zip_path), *extra]
    return [sys.executable, '-I', str(Path(__file__).resolve()), '--check', str(zip_path), *extra]


def self_check(zip_path, solver_path=None):
    _install_hooks(zip_path, solver_path)
    import yt_dlp
    from yt_dlp.version import __version__
    yt_dlp.YoutubeDL({'quiet': True})  # constructs extractors and networking
    solver = None
    try:
        from yt_dlp.extractor.youtube.jsc._builtin import vendor
        # The YouTube challenge solver must load from the same release.
        if not vendor.load_script('yt.solver.core.js'):
            raise RuntimeError('vendored_solver_unreadable')
        solver = vendor.VERSION
        import yt_dlp_ejs
        # Same check yt-dlp itself applies: major.minor of the solver package must match.
        if str(yt_dlp_ejs.version).split('.')[:2] != str(solver).split('.')[:2]:
            raise RuntimeError('solver_version_mismatch')
        if not (yt_dlp_ejs.yt.solver.core() and yt_dlp_ejs.yt.solver.lib()):
            raise RuntimeError('solver_scripts_missing')
    except ImportError:
        pass  # older releases without the solver keep the bundled package
    return {'version': __version__, 'file': str(Path(yt_dlp.__file__)), 'solver': solver}


def install(info=None, *, run=subprocess.run):
    """Download, verify and activate the latest release. Returns the new state."""
    info = info or latest()
    root = folder(); root.mkdir(parents=True, exist_ok=True)
    sums = _get(info['sums_url'], 100_000).decode('utf-8', 'replace')
    expected = next((line.split()[0].lower() for line in sums.splitlines()
                     if len(line.split()) == 2 and line.split()[1].lstrip('*') == ASSET), None)
    if not expected or len(expected) != 64:
        raise ValueError('component_checksum_missing')
    data = _get(info['asset_url'], MAX_ASSET_BYTES)
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('component_checksum_mismatch')
    name = 'yt-dlp-' + ''.join(c for c in info['version'] if c.isalnum() or c in '.-') + '.zip'
    target = root / name
    with tempfile.NamedTemporaryFile(dir=root, delete=False, suffix='.part') as temp:
        temp.write(data)
    os.replace(temp.name, target)
    solver_path = solver_sha = None
    needed = required_solver(target)
    if needed and (bundled_solver() or '').split('.')[:2] != needed.split('.')[:2]:
        solver_path, solver_sha = fetch_solver(needed)
    check = run(check_command(target, solver_path), capture_output=True, timeout=120,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        report = json.loads(check.stdout.decode('utf-8', 'replace').strip().splitlines()[-1])
    except (ValueError, IndexError):
        report = {}
    if check.returncode or report.get('version') != info['version'] or Path(report.get('file', '')).resolve().parts[:len(target.resolve().parts)] != target.resolve().parts:
        target.unlink(missing_ok=True)
        if solver_path:
            Path(solver_path).unlink(missing_ok=True)
        raise ValueError('component_self_check_failed')
    previous = read_state()
    state = {'enabled': True, 'version': info['version'], 'file': name, 'sha256': expected,
             'solver_file': solver_path.name if solver_path else None, 'solver_sha256': solver_sha,
             'solver_version': needed, 'installed_at': time.time(), 'checked_at': time.time(),
             'previous': previous.get('file')}
    _write_state(state)
    keep = {name, previous.get('file'), state['solver_file'], previous.get('solver_file')}
    for old in [*root.glob('yt-dlp-*.zip'), *root.glob('yt_dlp_ejs-*.whl')]:
        if old.name not in keep:
            old.unlink(missing_ok=True)
    # Compile now, so even the first link after an update starts fast.
    prepared(target, expected)
    import shutil
    current = {'compiled-' + str(expected)[:16], 'compiled-' + str(previous.get('sha256') or '')[:16]}
    for old in root.glob('compiled-*'):
        if old.name not in current:
            shutil.rmtree(old, ignore_errors=True)
    return state


def use_bundled():
    state = read_state(); state['enabled'] = False; _write_state(state)


def update_if_due(force=False):
    """Background auto-update. Returns ('updated'|'current'|'skipped', version)."""
    state = read_state()
    if not force and time.time() - float(state.get('checked_at') or 0) < CHECK_INTERVAL:
        return 'skipped', current_version()
    info = latest()
    newest = info['version']
    have = current_version()
    selected = active()
    incomplete = bool(selected) and _solver_file(state) is None and bool(required_solver(selected[0])) and \
        (bundled_solver() or '').split('.')[:2] != (required_solver(selected[0]) or '').split('.')[:2]
    if have and not incomplete and _version_key(have) >= _version_key(newest) and (state.get('enabled', True) or not state.get('file')):
        state['checked_at'] = time.time(); _write_state(state)
        return 'current', have
    if state.get('enabled') is False and not force:
        state['checked_at'] = time.time(); _write_state(state)
        return 'skipped', have
    install(info)
    return 'updated', newest


if __name__ == '__main__' and len(sys.argv) in (3, 4) and sys.argv[1] == '--check':
    print(json.dumps(self_check(sys.argv[2], sys.argv[3] if len(sys.argv) == 4 else None)))
