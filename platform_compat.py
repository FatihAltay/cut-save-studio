"""Small OS boundary; no installation, migration or process-wide termination."""
import os
from pathlib import Path
import subprocess
import sys

CREATE_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0) if sys.platform == 'win32' else 0

def hidden_startupinfo():
    if sys.platform != 'win32':
        return None
    info = subprocess.STARTUPINFO()
    info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    info.wShowWindow = subprocess.SW_HIDE
    return info

def user_directory(kind, *, platform=None, home=None, environ=None):
    """Resolve without writing. XDG relative paths are not valid overrides."""
    if kind not in ('config', 'cache', 'logs'):
        raise ValueError('Unknown user directory kind')
    platform = platform or sys.platform
    home = Path(home) if home is not None else Path.home()
    env = os.environ if environ is None else environ
    if platform == 'win32':
        base = Path(env.get('APPDATA' if kind == 'config' else 'LOCALAPPDATA', home / 'AppData' / ('Roaming' if kind == 'config' else 'Local')))
        return base / 'Save Cut Studio' / kind
    if platform == 'darwin':
        return home / 'Library' / {'config': 'Application Support', 'cache': 'Caches', 'logs': 'Logs'}[kind] / 'Save Cut Studio'
    key, fallback = {'config': ('XDG_CONFIG_HOME', '.config'), 'cache': ('XDG_CACHE_HOME', '.cache'), 'logs': ('XDG_STATE_HOME', '.local/state')}[kind]
    override = Path(env[key]) if env.get(key) else None
    base = override if override is not None and override.is_absolute() else home / fallback
    return base / 'save-cut-studio' / ('logs' if kind == 'logs' else '')

def preference_file(name, legacy_name):
    """Keep existing legacy files in place; new users use OS directories."""
    legacy = Path.home() / legacy_name
    return legacy if legacy.is_file() else user_directory('config') / name

def modern_preference_file(name):
    """Keep durable Modern queues separate from legacy/Classic preferences."""
    if getattr(sys,'frozen',False):return user_directory('config') / name
    return Path(__file__).parent / 'development' / 'state' / name
