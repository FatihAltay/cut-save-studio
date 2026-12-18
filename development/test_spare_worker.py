"""The waiting URL worker takes a job, writes its own log there, and exits when unused.

Before: every link started a worker and loaded yt-dlp first (~2 s of each
resolve). Measured 18 Dec 2026: median inspect 7.2 s -> 5.2 s.
"""
import json, os, sys, tempfile, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from desktop_url_download import DesktopRenderer
from web import spare_worker
from web.download_api import action

# 1) A job handed to the spare runs there: no new worker process is started.
spare_worker.warm(DesktopRenderer.worker_env())
waiting = spare_worker._spare[0]
folder = Path(tempfile.mkdtemp(prefix='scs-spare-'))
owner = DesktopRenderer(); started = []
original = owner._start
owner._start = lambda *a, **k: started.append(a) or original(*a, **k)
try:
    action({'folder': folder}, owner, 'https://localhost/blocked', 'inspect')
    raise AssertionError('a blocked URL must fail')
except ValueError as error:
    print('worker refused as expected:', error)
assert owner.process is waiting, 'the spare did not take the job'
assert not started, started
assert json.loads((folder / 'download-error.json').read_text(encoding='utf-8'))['category']
assert (folder / 'download.stderr.log').stat().st_size > 0, 'worker log is not in the job folder'

# 2) A fresh spare is waiting for the next link.
for _ in range(100):
    if spare_worker._spare: break
    time.sleep(.05)
assert spare_worker._spare and spare_worker._spare[0] is not waiting

# 3) A spare with no job (the app closed its end) exits by itself.
process = spare_worker._spare[0]; spare_worker._spare = None
process.stdin.close()
assert process.wait(30) == 0
# 4) A cancelled job kills a spare instead of keeping it.
spare_worker.warm(DesktopRenderer.worker_env()); spare = spare_worker.take(folder / 'url-request.json')
owner = DesktopRenderer(); owner.cancel()
try:
    owner.adopt_worker(spare); raise AssertionError('cancelled owner adopted a worker')
except Exception as error:
    assert type(error).__name__ == 'RenderCancelled'
assert spare.wait(10) is not None
spare_worker.stop()
print('PASS spare worker')

# 5) A spare whose app ends goes away within seconds, even while still loading yt-dlp.
import subprocess
app = subprocess.Popen([sys.executable, '-c', 'import sys,time;sys.path.insert(0,sys.argv[1]);from web import spare_worker;spare_worker.warm();print(spare_worker._spare[0].pid,flush=True);time.sleep(1)', str(R)],
                       stdout=subprocess.PIPE, text=True)
spare_pid = int(app.stdout.readline()); app.wait(30)
import ctypes
def alive(pid):
    h = ctypes.windll.kernel32.OpenProcess(0x00100000, False, pid)
    if not h: return False
    try: return ctypes.windll.kernel32.WaitForSingleObject(h, 0) == 0x102
    finally: ctypes.windll.kernel32.CloseHandle(h)
deadline = time.monotonic() + 5
while alive(spare_pid) and time.monotonic() < deadline: time.sleep(.1)
assert not alive(spare_pid), 'spare outlived its app'
print('PASS spare ends with its app')
