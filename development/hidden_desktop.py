"""Run a command on a separate Windows desktop that is never displayed.

GUI tests and screenshots (via PrintWindow inside the child) then run without
any window appearing on the user's monitors and without touching mouse or
keyboard. Usage:

    python development/hidden_desktop.py [--timeout SECONDS] -- program arg ...

The child inherits the current environment and working directory. The exit
code of the child is returned; on timeout the child is terminated (exit 124).
"""
import ctypes
import os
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


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ulonglong) for n in ('ReadOperationCount', 'WriteOperationCount', 'OtherOperationCount',
                                                  'ReadTransferCount', 'WriteTransferCount', 'OtherTransferCount')]


class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [('PerProcessUserTimeLimit', ctypes.c_longlong), ('PerJobUserTimeLimit', ctypes.c_longlong),
                ('LimitFlags', w.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', w.DWORD),
                ('Affinity', ctypes.c_size_t), ('PriorityClass', w.DWORD), ('SchedulingClass', w.DWORD)]


class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [('BasicLimitInformation', JOBOBJECT_BASIC_LIMIT_INFORMATION), ('IoInfo', IO_COUNTERS),
                ('ProcessMemoryLimit', ctypes.c_size_t), ('JobMemoryLimit', ctypes.c_size_t),
                ('PeakProcessMemoryUsed', ctypes.c_size_t), ('PeakJobMemoryUsed', ctypes.c_size_t)]


CREATE_SUSPENDED = 0x00000004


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
        # A job that kills every process in it when closed: a venv python.exe is a launcher
        # that starts the real interpreter as a child, and on a timeout that child kept
        # running (and kept loading the machine) after the launcher was terminated.
        kernel.CreateJobObjectW.restype = w.HANDLE
        job = kernel.CreateJobObjectW(None, None)
        if job:
            limits = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
            limits.BasicLimitInformation.LimitFlags = 0x2000          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            kernel.SetInformationJobObject(w.HANDLE(job), 9, ctypes.byref(limits), ctypes.sizeof(limits))
        if not kernel.CreateProcessW(None, command, None, None, False, CREATE_NO_WINDOW | CREATE_SUSPENDED, None, None,
                                     ctypes.byref(info), ctypes.byref(process)):
            if job:
                kernel.CloseHandle(w.HANDLE(job))
            raise OSError(ctypes.get_last_error(), 'CreateProcess failed')
        if job:
            kernel.AssignProcessToJobObject(w.HANDLE(job), process.hProcess)
        kernel.ResumeThread(process.hThread)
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
            if job:
                kernel.CloseHandle(w.HANDLE(job))              # ends whatever is still running
    finally:
        user.CloseDesktop(desktop)


def main(args):
    timeout = 300; name = os.environ.get('SCS_HIDDEN_DESKTOP') or 'scs_hidden_check'
    while args[:1] in (['--timeout'], ['--name']):
        if args[0] == '--timeout':
            timeout = float(args[1])
        else:
            name = args[1]                 # a desktop of its own: parallel sessions do not share one
        args = args[2:]
    if args[:1] == ['--']:
        args = args[1:]
    if not args:
        raise SystemExit(__doc__)
    # Two sessions filming windows at the same time on one hidden desktop slowed each
    # other down ~3x and hung mainloop-based tests: each gets its own desktop, named by
    # --name or SCS_HIDDEN_DESKTOP.
    return run(args, timeout, name)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
