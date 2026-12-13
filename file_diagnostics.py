"""Read-only Windows Restart Manager diagnostics; never shutdown/unlock processes."""
import os


def locking_processes(paths):
    if os.name != 'nt':
        return {'status': 'NOT_AVAILABLE', 'reason': 'Windows Restart Manager only'}
    import ctypes as c
    from ctypes import wintypes as w
    class UniqueProcess(c.Structure):
        _fields_ = [('pid', w.DWORD), ('started', w.FILETIME)]
    class ProcessInfo(c.Structure):
        _fields_ = [('process', UniqueProcess), ('name', w.WCHAR * 256),
                    ('service', w.WCHAR * 64), ('type', c.c_int),
                    ('status', w.ULONG), ('session', w.DWORD), ('restartable', w.BOOL)]
    api = c.WinDLL('rstrtmgr')
    handle = w.DWORD()
    key = c.create_unicode_buffer(33)
    start = api.RmStartSession(c.byref(handle), 0, key)
    if start:
        return {'status': 'ERROR', 'operation': 'RmStartSession', 'code': start}
    try:
        files = (w.LPCWSTR * len(paths))(*(str(p) for p in paths))
        code = api.RmRegisterResources(handle, len(paths), files, 0, None, 0, None)
        if code:
            return {'status': 'ERROR', 'operation': 'RmRegisterResources', 'code': code}
        needed, count, reasons = w.UINT(), w.UINT(), w.DWORD()
        code = api.RmGetList(handle, c.byref(needed), c.byref(count), None, c.byref(reasons))
        if code not in (0, 234):
            return {'status': 'ERROR', 'operation': 'RmGetList', 'code': code}
        count.value = needed.value
        rows = (ProcessInfo * count.value)()
        code = api.RmGetList(handle, c.byref(needed), c.byref(count), rows, c.byref(reasons))
        return {'status': 'OK' if code == 0 else 'ERROR', 'code': code,
                'processes': [{'pid': p.process.pid, 'name': p.name, 'service': p.service}
                              for p in list(rows)[:count.value]] if code == 0 else [],
                'note': 'Empty list does not exclude a transient lock or filter driver.'}
    finally:
        api.RmEndSession(handle)
