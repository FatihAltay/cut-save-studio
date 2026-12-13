"""A private Windows job: only explicitly assigned processes die when owner closes."""
import ctypes as c
from ctypes import wintypes as w
import uuid
k=c.WinDLL('kernel32',use_last_error=True)
class Basic(c.Structure):
 _fields_=[('process_time',c.c_int64),('job_time',c.c_int64),('flags',w.DWORD),('min_ws',c.c_size_t),('max_ws',c.c_size_t),('active',w.DWORD),('affinity',c.c_size_t),('priority',w.DWORD),('scheduling',w.DWORD)]
class IO(c.Structure):
 _fields_=[(n,c.c_uint64) for n in ('ro','wo','oo','rb','wb','ob')]
class Extended(c.Structure):
 _fields_=[('basic',Basic),('io',IO),('process_mem',c.c_size_t),('job_mem',c.c_size_t),('peak_process',c.c_size_t),('peak_job',c.c_size_t)]
k.CreateJobObjectW.argtypes=[c.c_void_p,w.LPCWSTR];k.CreateJobObjectW.restype=w.HANDLE
k.SetInformationJobObject.argtypes=[w.HANDLE,c.c_int,c.c_void_p,w.DWORD];k.SetInformationJobObject.restype=w.BOOL
k.CloseHandle.argtypes=[w.HANDLE];k.CloseHandle.restype=w.BOOL
k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE];k.AssignProcessToJobObject.restype=w.BOOL
class PrivateJob:
 def __init__(self):
  self.name='Local\\MediaStudioPro-'+uuid.uuid4().hex
  self.handle=k.CreateJobObjectW(None,self.name)
  if not self.handle:raise c.WinError(c.get_last_error())
  info=Extended();info.basic.flags=0x2000
  if not k.SetInformationJobObject(self.handle,9,c.byref(info),c.sizeof(info)):
   error=c.WinError(c.get_last_error());self.close();raise error
 def assign(self,process_handle):
  if not k.AssignProcessToJobObject(self.handle,process_handle):raise c.WinError(c.get_last_error())
 def close(self):
  if self.handle:k.CloseHandle(self.handle);self.handle=None
 def __enter__(self):return self
 def __exit__(self,*args):self.close()
