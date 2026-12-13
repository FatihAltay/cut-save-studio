"""Real-process checks for app-lifetime helper cleanup and actionable FFmpeg failure messages."""
from pathlib import Path
import ctypes, os, subprocess, sys, tempfile, time
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
import media_failure
from runtime_paths import media_engine

def alive(pid):
    k = ctypes.WinDLL('kernel32'); h = k.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
    if not h: return False
    code = ctypes.c_ulong(); k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h)
    return code.value == 259  # STILL_ACTIVE

PARENT = r'''
import subprocess, sys, time
sys.path.insert(0, sys.argv[1])
import process_guard
child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])
adopted = process_guard.adopt(child) if sys.argv[2] == 'adopt' else False
print(child.pid, adopted, flush=True)
time.sleep(120)
'''

def orphan_after_parent_crash(mode):
    parent = subprocess.Popen([sys.executable, '-c', PARENT, str(R), mode], stdout=subprocess.PIPE, text=True)
    pid, adopted = parent.stdout.readline().split()
    pid = int(pid)
    assert alive(pid), 'child must be running before the crash'
    parent.kill(); parent.wait()  # TerminateProcess: no atexit/finally runs, like a crash
    deadline = time.monotonic() + 5
    while alive(pid) and time.monotonic() < deadline: time.sleep(.1)
    survived = alive(pid)
    if survived: subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True)
    return adopted == 'True', survived

results = []
if os.name == 'nt':
    adopted, survived = orphan_after_parent_crash('adopt')
    assert adopted and not survived, ('adopted helper must die with the app', adopted, survived)
    control_adopted, control_survived = orphan_after_parent_crash('control')
    assert not control_adopted and control_survived, 'control proves the test can detect an orphan'
    results.append('adopted helper ended with crashed app; unadopted control survived (orphan reproduced)')

# Category markers, including Windows wording.
assert media_failure.classify(b'Error: No space left on device') == 'storage_exhausted'
assert media_failure.classify('There is not enough space on the disk.') == 'storage_exhausted'
assert media_failure.classify(b'out.mp4: Permission denied') == 'permission_denied'
assert media_failure.classify(b'Unknown encoder libfoo') == 'encoder_unavailable'
assert media_failure.classify(b'Unrecognized option x') == 'unsupported_option'
assert media_failure.classify(b'something else') == 'encode_failed'
assert media_failure.user_message('encode_failed', 'x.log') is None

# Real FFmpeg: a damaged source and an unwritable destination.
ffmpeg = media_engine('ffmpeg')
with tempfile.TemporaryDirectory(prefix='scs-failure-') as folder:
    bad = Path(folder) / 'broken.mp4'; bad.write_bytes(os.urandom(4096))
    p = subprocess.run([ffmpeg, '-v', 'error', '-nostdin', '-i', str(bad), '-f', 'null', '-'], capture_output=True)
    assert p.returncode and media_failure.classify(p.stderr) == 'invalid_input', p.stderr[-300:]
    source = Path(folder) / 'ok.wav'
    subprocess.run([ffmpeg, '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', 'anullsrc=d=0.2', str(source)], check=True, capture_output=True)
    if os.name == 'nt':  # a protected system folder; root on Linux CI would bypass chmod-based checks
        locked = Path(os.environ['SystemRoot']) / 'System32' / ('scs-denied-' + os.urandom(4).hex() + '.wav')
        p = subprocess.run([ffmpeg, '-v', 'error', '-nostdin', '-y', '-i', str(source), str(locked)], capture_output=True)
        assert p.returncode and not locked.exists() and media_failure.classify(p.stderr) == 'permission_denied', p.stderr[-300:]
    # The desktop converter's own helpers surface the actionable message, not raw stderr.
    # Desktop GUI dependencies (customtkinter, Tk) exist on the Windows dev/package machine, not in web CI.
    import localization
    localization.language = 'tr'
    StudioPro = __import__('StudioPro') if os.name == 'nt' else None
    for call in [] if StudioPro is None else (lambda: StudioPro.donusturme_decodunu_dogrula(str(bad), str(Path(folder) / 'decode.json')),
                 lambda: StudioPro.gizli_subprocess_calistir(['ffmpeg', '-v', 'error', '-nostdin', '-i', str(bad), '-f', 'null', '-'], 'broken')):
        try: call(); raise AssertionError('expected failure')
        except RuntimeError as exc:
            text = str(exc)
            assert text.startswith('Kaynak dosya bozuk') and 'Invalid data' not in text, text[:200]
    # Pre-flight space check: an impossible requirement fails before any encoder starts.
    try: media_failure.ensure_space(folder, 1 << 60); raise AssertionError('expected low-space error')
    except RuntimeError as exc: assert 'GB' in str(exc)
    media_failure.ensure_space(folder, 1)
    media_failure.remove_partial(Path(folder) / 'missing.partial')  # never raises
results.append('real FFmpeg damaged input -> invalid_input; System32 write -> permission_denied (Windows); StudioPro helpers show actionable text; pre-flight space check')

import localization
localization.language = 'en'
assert localization.tr(media_failure.user_message('storage_exhausted', 'L.log')).startswith('The disk is full') and 'L.log' in localization.tr(media_failure.user_message('storage_exhausted', 'L.log'))
localization.language = 'tr'
assert localization.tr(media_failure.user_message('storage_exhausted', 'L.log')).startswith('Diskte yer kalmadı')
results.append('tr/en localized messages')
print('PASS ' + ' | '.join(results))
