"""Tie media helper processes (FFmpeg/FFprobe) to this app's lifetime on Windows.

Only processes passed to adopt() join one private kill-on-close job. The app process
itself is never placed in the job, so browsers or Explorer windows opened by the app
survive it. When the app exits or crashes, Windows closes the job handle and ends
every adopted helper, so no orphaned encoder keeps running or locking output files.
Elsewhere, and if Windows refuses the assignment, adopt() is a logged no-op.
"""
import logging
import os
import threading

_lock = threading.Lock()
_job = None
_unavailable = os.name != 'nt'


def _shared_job():
    global _job, _unavailable
    with _lock:
        if _job is None and not _unavailable:
            try:
                from windows_job import PrivateJob
                _job = PrivateJob()
            except Exception:
                _unavailable = True
                logging.getLogger(__name__).warning('process_guard_unavailable', exc_info=True)
        return _job


def adopt(process):
    """Assign a started subprocess.Popen to the app job; return True on success."""
    job = _shared_job()
    handle = getattr(process, '_handle', None)
    if job is None or handle is None or process.poll() is not None:
        return False
    try:
        job.assign(int(handle))
        return True
    except OSError:
        # e.g. the process already exited, or a parent job forbids nesting.
        logging.getLogger(__name__).warning('process_guard_assign_failed', exc_info=True)
        return False
