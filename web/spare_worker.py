"""One URL worker started ahead of time on the desktop, imports already done.

Starting a worker and loading yt-dlp took about 2 of the ~4.3 seconds a link
needed to resolve. The desktop keeps one worker waiting with those imports
finished; a job hands it its url-request.json path on stdin and starts a new
spare for the next link. A spare that waits on a closed stdin (the app quit)
exits by itself. The hosted service never uses this: every job there still
gets its own fresh process. A spare that has not taken a job also exits when
the app process ends (SCS_SPARE_PARENT), even while it is still loading.
"""
import subprocess
import sys
import threading
import time
from pathlib import Path

MAX_AGE = 30 * 60      # a component update installs between links: do not keep an old copy for hours
_lock = threading.Lock()
_spare = None          # (process, started)


def command(argument):
    if getattr(sys, 'frozen', False):
        return [sys.executable, '--scs-url-worker', argument]
    return [sys.executable, '-I', str(Path(__file__).with_name('url_worker.py')), argument]


def warm(env=None):
    """Start the spare worker if none is waiting. Never raises."""
    global _spare
    with _lock:
        if _spare and _spare[0].poll() is None and time.monotonic() - _spare[1] < MAX_AGE:
            return
        _stop(_spare)
        import os
        env = dict(os.environ if env is None else env, SCS_SPARE_PARENT=str(os.getpid()))
        try:
            from edit_engine import FLAGS
            process = subprocess.Popen(command('--spare'), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, creationflags=FLAGS, env=env)
        except OSError:
            _spare = None
            return
        try:
            from process_guard import adopt
            adopt(process)
        except Exception:
            pass
        _spare = (process, time.monotonic())


def take(request_file):
    """The waiting worker, now running request_file, or None."""
    global _spare
    with _lock:
        spare, _spare = _spare, None
    if not spare:
        return None
    process, started = spare
    if process.poll() is not None or time.monotonic() - started >= MAX_AGE:
        _stop(spare)
        return None
    try:
        process.stdin.write((str(request_file) + '\n').encode('utf-8'))
        process.stdin.close()
    except OSError:
        _stop(spare)
        return None
    return process


def stop():
    global _spare
    with _lock:
        _stop(_spare)
        _spare = None


def _stop(spare):
    if not spare:
        return
    process = spare[0]
    try:
        process.stdin.close()
    except OSError:
        pass
    if process.poll() is None:
        try:
            process.kill()
            process.wait(5)
        except (OSError, subprocess.SubprocessError):
            pass
