"""Can this computer play an AV1 download outside the app?

4K "Auto" downloads take the AV1 stream when the answer is yes (about half the
size of VP9, so roughly half the download time) and the VP9 stream otherwise.

What decides it, per system:
- Windows: the default player (Media Player / Photos / Movies & TV) plays AV1
  only with Microsoft's "AV1 Video Extension" Store package; without it the
  file opens to "codec missing". The package registers itself under the
  user's AppModel package repository, so a registry lookup finds it in
  well under a millisecond without starting PowerShell.
  Hardware decoding is deliberately not part of the test: on the owner's
  i7-14700KF the software decoder (dav1d) decodes 4K60 AV1 at ~930 fps while
  the GPU paths (d3d11va, dxva2, cuda) manage ~165 fps, and the extension
  falls back to software where the GPU has no AV1 block.
- macOS and Linux: True. Linux players use dav1d; on macOS QuickTime plays
  neither AV1 nor VP9 on most Macs, so VP9 would not open anywhere AV1 fails
  and AV1 at least downloads faster.
The app's own player (bundled VLC) plays AV1 everywhere.

SCS_AV1_PLAYABLE=1 / 0 forces the answer (tests, support cases).
"""
import functools
import os
import sys

PACKAGES_KEY = (r'Software\Classes\Local Settings\Software\Microsoft\Windows'
                r'\CurrentVersion\AppModel\Repository\Packages')
AV1_PACKAGE = 'Microsoft.AV1VideoExtension_'


def windows_packages(key=PACKAGES_KEY):
    """Names of the Store packages installed for the current user."""
    import winreg
    names = []
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as root:
        index = 0
        while True:
            try:
                names.append(winreg.EnumKey(root, index))
            except OSError:
                return names
            index += 1


def decide(platform, packages=None):
    """The rule itself, without touching the system (see module docstring)."""
    if not platform.startswith('win'):
        return True
    return any(name.startswith(AV1_PACKAGE) for name in (packages or ()))


@functools.lru_cache(maxsize=1)
def device_can_play_av1():
    forced = os.environ.get('SCS_AV1_PLAYABLE', '').strip()
    if forced in ('0', '1'):
        return forced == '1'
    if not sys.platform.startswith('win'):
        return decide(sys.platform)
    try:
        return decide(sys.platform, windows_packages())
    except OSError:
        # Unreadable repository (locked-down profile): say no, so the
        # download stays VP9, which Windows plays out of the box.
        return False
