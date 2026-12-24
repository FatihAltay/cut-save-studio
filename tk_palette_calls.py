"""Skip Tk's per-draw palette calls on true-colour screens (Windows).

Tk selects and realizes a colour palette around every single drawing
operation (a leftover for 256-colour screens). On a 24/32-bit screen both
calls do nothing, but each one is a kernel call that takes the global window
manager lock: native sampling of a window resize showed about a third of the
time in SelectPalette/RealizePalette. The two entries in Tk's own import table
are pointed at a trivial system function instead. Nothing else in the process
changes, and any doubt (paletted screen, unknown layout) leaves Tk as it is.
"""
import os

NAMES = (b'SelectPalette', b'RealizePalette')
RC_PALETTE = 0x0100


def _tk_module(k32):
    for name in ('tcl9tk90.dll', 'tk86t.dll', 'tk90.dll', 'tk86.dll'):
        handle = k32.GetModuleHandleW(name)
        if handle:
            return handle
    return None


def install():
    """Return how many import entries were redirected (0 = left alone)."""
    if os.name != 'nt' or os.environ.get('SCS_KEEP_TK_PALETTE'):
        return 0
    try:
        return _install()
    except Exception:
        return 0


def _install():
    import ctypes
    import ctypes.wintypes as w
    if ctypes.sizeof(ctypes.c_void_p) != 8:
        return 0  # 32-bit callees pop their own arguments; a stand-in would corrupt the stack
    import platform
    if platform.machine().upper() not in ('AMD64', 'X86_64'):
        return 0
    k32 = ctypes.WinDLL('kernel32')
    user32, gdi32 = ctypes.WinDLL('user32'), ctypes.WinDLL('gdi32')
    user32.GetDC.argtypes, user32.GetDC.restype = [w.HWND], w.HDC
    user32.ReleaseDC.argtypes = [w.HWND, w.HDC]
    gdi32.GetDeviceCaps.argtypes = [w.HDC, ctypes.c_int]
    dc = user32.GetDC(None)
    try:
        if gdi32.GetDeviceCaps(dc, 38) & RC_PALETTE or gdi32.GetDeviceCaps(dc, 12) < 24:
            return 0
    finally:
        user32.ReleaseDC(None, dc)
    k32.GetModuleHandleW.argtypes, k32.GetModuleHandleW.restype = [w.LPCWSTR], ctypes.c_void_p
    k32.GetProcAddress.argtypes, k32.GetProcAddress.restype = [ctypes.c_void_p, ctypes.c_char_p], ctypes.c_void_p
    k32.VirtualProtect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, w.DWORD, ctypes.POINTER(w.DWORD)]
    base = _tk_module(k32)
    # Takes no arguments, touches nothing, returns a non-zero number: the
    # "previous palette" Tk only ever hands back to the same (redirected) call.
    stand_in = k32.GetProcAddress(k32.GetModuleHandleW('kernel32.dll'), b'GetCurrentProcessId')
    if not base or not stand_in:
        return 0
    u32 = lambda address: ctypes.c_uint32.from_address(address).value
    headers = base + u32(base + 0x3C)
    if u32(headers) != 0x4550 or ctypes.c_uint16.from_address(headers + 24).value != 0x20B:
        return 0
    descriptor = base + u32(headers + 24 + 112 + 8)  # import directory (PE32+)
    changed = 0
    while u32(descriptor + 12):
        if ctypes.string_at(base + u32(descriptor + 12)).lower() == b'gdi32.dll' and u32(descriptor):
            names, slots, index = base + u32(descriptor), base + u32(descriptor + 16), 0
            while True:
                entry = ctypes.c_uint64.from_address(names + 8 * index).value
                if not entry:
                    break
                if not entry >> 63 and ctypes.string_at(base + entry + 2) in NAMES:
                    slot, old = slots + 8 * index, w.DWORD()
                    if k32.VirtualProtect(slot, 8, 0x04, ctypes.byref(old)):
                        ctypes.c_uint64.from_address(slot).value = stand_in
                        k32.VirtualProtect(slot, 8, old.value, ctypes.byref(old))
                        changed += 1
                index += 1
        descriptor += 20
    return changed
