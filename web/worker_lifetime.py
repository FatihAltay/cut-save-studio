"""Keep newly permitted solver children inside their dedicated worker lifetime."""
import os
_job=None

def contain_windows_children():
    if os.name!='nt':return
    import ctypes as c
    from ctypes import wintypes as w
    class Basic(c.Structure):
        _fields_=[('process_time',c.c_int64),('job_time',c.c_int64),('flags',w.DWORD),('min_working',c.c_size_t),('max_working',c.c_size_t),('active',w.DWORD),('affinity',c.c_size_t),('priority',w.DWORD),('scheduling',w.DWORD)]
    class IO(c.Structure):
        _fields_=[(name,c.c_uint64) for name in ('read','write','other','read_bytes','write_bytes','other_bytes')]
    class Extended(c.Structure):
        _fields_=[('basic',Basic),('io',IO),('process_memory',c.c_size_t),('job_memory',c.c_size_t),('peak_process',c.c_size_t),('peak_job',c.c_size_t)]
    k=c.WinDLL('kernel32',use_last_error=True)
    k.CreateJobObjectW.argtypes=[c.c_void_p,w.LPCWSTR];k.CreateJobObjectW.restype=w.HANDLE
    k.SetInformationJobObject.argtypes=[w.HANDLE,c.c_int,c.c_void_p,w.DWORD]
    k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
    k.GetCurrentProcess.restype=w.HANDLE
    k.CloseHandle.argtypes=[w.HANDLE]
    handle=k.CreateJobObjectW(None,None);limits=Extended();limits.basic.flags=0x2000 # KILL_ON_JOB_CLOSE
    if not handle or not k.SetInformationJobObject(handle,9,c.byref(limits),c.sizeof(limits)) or not k.AssignProcessToJobObject(handle,k.GetCurrentProcess()):
        if handle:k.CloseHandle(handle)
        raise RuntimeError('worker_child_containment_unavailable')
    global _job
    _job=handle # OS closes this non-inherited handle when worker exits or is killed.
