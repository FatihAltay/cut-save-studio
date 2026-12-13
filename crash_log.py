"""Local crash records for the desktop apps (D5).

Nothing is sent anywhere. Uncaught exceptions (main thread, worker threads
and Tk callbacks) become a readable report file; hard crashes (access
violations, aborts) are written by faulthandler; warnings and errors also go
to a small rotating log. The user decides whether to open the folder and
share a report. Reports may contain local file paths, so the header says so.
"""
import faulthandler
import logging
import logging.handlers
import os
import platform
import sys
import threading
import time
import traceback
from pathlib import Path

KEEP_REPORTS = 20
_state = {'folder': None, 'fatal': None, 'dialog_shown': False}


def default_folder():
    override = os.environ.get('SCS_CRASH_DIR')
    if override:
        return Path(override)
    from platform_compat import user_directory
    return user_directory('logs') / 'crash'


def folder():
    return _state['folder']


def _prune(target):
    reports = sorted(target.glob('crash-*.txt'), key=lambda p: p.stat().st_mtime)
    for old in reports[:-KEEP_REPORTS]:
        try:
            old.unlink()
        except OSError:
            pass


def write_report(where, exc_type, exc, tb):
    """Write one report; never raises (a crash handler must not crash)."""
    target = _state['folder']
    if target is None:
        return None
    try:
        from app_version import VERSION
    except Exception:
        VERSION = 'unknown'
    stamp = time.strftime('%Y%m%d-%H%M%S')
    path = target / f'crash-{stamp}-{os.getpid()}-{where}.txt'
    try:
        lines = [
            'Cut Save Studio crash report',
            'This file stays on this computer. It can contain local file and folder names;',
            'read it before sharing it with anyone.',
            '',
            f'version: {VERSION}',
            f'where: {where}',
            f'time: {time.strftime("%Y-%m-%d %H:%M:%S %z")}',
            f'python: {platform.python_version()} ({"frozen" if getattr(sys, "frozen", False) else "source"})',
            f'system: {platform.platform()}',
            '',
            ''.join(traceback.format_exception(exc_type, exc, tb)),
        ]
        target.mkdir(parents=True, exist_ok=True)
        path.write_text('\n'.join(lines), encoding='utf-8')
        _prune(target)
        logging.getLogger('scs.crash').error('Unhandled %s in %s; report %s', exc_type.__name__, where, path.name)
        return path
    except Exception:
        return None


def install(app_name, log_dir=None):
    """Idempotent. Call once at process start, before the UI is created."""
    if _state['folder'] is not None:
        return _state['folder']
    target = Path(log_dir) if log_dir is not None else default_folder()
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None
    _state['folder'] = target
    try:
        _state['fatal'] = open(target / 'fatal.log', 'a', encoding='utf-8')
        faulthandler.enable(file=_state['fatal'], all_threads=True)
    except (OSError, RuntimeError, ValueError):
        pass
    try:
        handler = logging.handlers.RotatingFileHandler(target / f'{app_name}.log', maxBytes=1_000_000,
                                                       backupCount=3, encoding='utf-8')
        handler.setLevel(logging.WARNING)
        handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(name)s %(message)s'))
        logging.getLogger().addHandler(handler)
    except OSError:
        pass

    previous_hook = sys.excepthook

    def excepthook(exc_type, exc, tb):
        if not issubclass(exc_type, KeyboardInterrupt):
            write_report('main', exc_type, exc, tb)
        previous_hook(exc_type, exc, tb)

    previous_thread_hook = threading.excepthook

    def thread_hook(args):
        if args.exc_type is not SystemExit:
            write_report('thread', args.exc_type, args.exc_value, args.exc_traceback)
        previous_thread_hook(args)

    sys.excepthook = excepthook
    threading.excepthook = thread_hook
    return target


def _ask_to_open(root, path):
    """Once per session: tell the user and let them open the folder themselves."""
    if _state['dialog_shown'] or os.environ.get('SCS_CRASH_DIALOG') == '0':
        return
    _state['dialog_shown'] = True
    try:
        from tkinter import messagebox
        import localization
        from localization import Message
        text = localization.tr(Message('Beklenmeyen bir hata oluştu. Ayrıntılar yalnız bu bilgisayarda bir rapor dosyasına kaydedildi. Rapor klasörünü açmak ister misiniz?'))
        title = localization.tr(Message('Hata raporu'))
        if messagebox.askyesno(title, text, parent=root):
            if os.name == 'nt':
                os.startfile(str(path.parent))
            else:
                import subprocess
                subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(path.parent)])
    except Exception:
        pass


def attach_tk(root, dialog=True, echo=False):
    """Tk callback errors bypass sys.excepthook; route them here as well."""
    def report(exc_type, exc, tb):
        path = write_report('ui', exc_type, exc, tb)
        if echo:
            traceback.print_exception(exc_type, exc, tb, file=sys.stderr)
            sys.stderr.flush()
        if dialog and path is not None:
            _ask_to_open(root, path)
    root.report_callback_exception = report
    return report
