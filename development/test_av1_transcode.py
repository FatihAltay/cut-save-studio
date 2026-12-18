"""av1_transcode.device_can_play_av1: rule, override, cache, real lookup."""
import os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import av1_transcode as a

# The rule.
assert a.decide('win32', ['Microsoft.AV1VideoExtension_2.0.35.0_x64__8wekyb3d8bbwe', 'Other_1'])
assert not a.decide('win32', ['Microsoft.VP9VideoExtensions_1.2.48.0_x64__8wekyb3d8bbwe'])
assert not a.decide('win32', [])
assert not a.decide('win32', ['Contoso.Microsoft.AV1VideoExtension_1'])  # prefix only
assert a.decide('darwin') and a.decide('linux')

# Override, read once and cached.
saved = os.environ.get('SCS_AV1_PLAYABLE')
try:
    for value, expected in (('0', False), ('1', True)):
        os.environ['SCS_AV1_PLAYABLE'] = value; a.device_can_play_av1.cache_clear()
        assert a.device_can_play_av1() is expected
    os.environ['SCS_AV1_PLAYABLE'] = '0'
    assert a.device_can_play_av1() is True, 'answer must be cached for the process'
    # Unreadable repository on Windows -> False.
    os.environ.pop('SCS_AV1_PLAYABLE'); a.device_can_play_av1.cache_clear()
    if sys.platform.startswith('win'):
        real = a.windows_packages
        a.windows_packages = lambda: (_ for _ in ()).throw(PermissionError('locked'))
        assert a.device_can_play_av1() is False
        a.windows_packages = real; a.device_can_play_av1.cache_clear()
        # Real lookup: same answer as the package list, and fast.
        names = a.windows_packages(); assert names, 'package repository empty'
        t = time.perf_counter(); got = a.device_can_play_av1(); ms = (time.perf_counter() - t) * 1000
        assert got == any(n.startswith(a.AV1_PACKAGE) for n in names)
        print('this computer: AV1 playable =', got, f'({ms:.1f} ms, {len(names)} packages)')
finally:
    if saved is None: os.environ.pop('SCS_AV1_PLAYABLE', None)
    else: os.environ['SCS_AV1_PLAYABLE'] = saved
    a.device_can_play_av1.cache_clear()
print('AV1_PLAYABLE_PASS')
