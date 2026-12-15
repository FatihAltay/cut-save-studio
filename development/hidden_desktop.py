"""Run a command on a separate Windows desktop that is never displayed.

GUI tests and screenshots (via PrintWindow inside the child) then run without
any window appearing on the user's monitors and without touching mouse or
keyboard. Usage:

    python development/hidden_desktop.py [--timeout SECONDS] -- program arg ...

The child inherits the current environment and working directory. The exit
code of the child is returned; on timeout the child is terminated (exit 124).
"""
import ctypes
import ctypes.wintypes as w
import subprocess
import sys

GENERIC_ALL = 0x10000000
CREATE_NO_WINDOW = 0x08000000


class STARTUPINFO(ctypes.Structure):
    _fields_ = [('cb', w.DWORD), ('lpReserved', w.LPWSTR), ('lpDesktop', w.LPWSTR), ('lpTitle', w.LPWSTR),
                ('dwX', w.DWORD), ('dwY', w.DWORD), ('dwXSize', w.DWORD), ('dwYSize', w.DWORD),
                ('dwXCountChars', w.DWORD), ('dwYCountChars', w.DWORD), ('dwFillAttribute', w.DWORD),
                ('dwFlags', w.DWORD), ('wShowWindow', w.WORD), ('cbReserved2', w.WORD),
                ('lpReserved2', ctypes.c_void_p), ('hStdInput', w.HANDLE), ('hStdOutput', w.HANDLE),
                ('hStdError', w.HANDLE)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [('hProcess', w.HANDLE), ('hThread', w.HANDLE), ('dwProcessId', w.DWORD), ('dwThreadId', w.DWORD)]


def run(argv, timeout=300, name='scs_hidden_check'):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    user = ctypes.WinDLL('user32', use_last_error=True)
    user.CreateDesktopW.restype = w.HANDLE
    user.CreateDesktopW.argtypes = [w.LPCWSTR, w.LPCWSTR, ctypes.c_void_p, w.DWORD, w.DWORD, ctypes.c_void_p]
    desktop = user.CreateDesktopW(name, None, None, 0, GENERIC_ALL, None)
    if not desktop:
        raise OSError(ctypes.get_last_error(), 'CreateDesktop failed')
    try:
        info = STARTUPINFO(); info.cb = ctypes.sizeof(STARTUPINFO); info.lpDesktop = 'WinSta0\\' + name
        process = PROCESS_INFORMATION()
        command = ctypes.create_unicode_buffer(subprocess.list2cmdline(argv))
        if not kernel.CreateProcessW(None, command, None, None, False, CREATE_NO_WINDOW, None, None,
                                     ctypes.byref(info), ctypes.byref(process)):
            raise OSError(ctypes.get_last_error(), 'CreateProcess failed')
        try:
            if kernel.WaitForSingleObject(process.hProcess, int(timeout * 1000)) != 0:
                kernel.TerminateProcess(process.hProcess, 124)
                kernel.WaitForSingleObject(process.hProcess, 5000)
                return 124
            code = w.DWORD()
            kernel.GetExitCodeProcess(process.hProcess, ctypes.byref(code))
            return code.value
        finally:
            kernel.CloseHandle(process.hProcess); kernel.CloseHandle(process.hThread)
    finally:
        user.CloseDesktop(desktop)


def main(args):
    timeout = 300
    if args[:1] == ['--timeout']:
        timeout = float(args[1]); args = args[2:]
    if args[:1] == ['--']:
        args = args[1:]
    if not args:
        raise SystemExit(__doc__)
    return run(args, timeout)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
