"""Bounded retry and durable state preservation, including a real Windows read handle."""
import os,sys,json,time,threading,ctypes,unittest
from pathlib import Path
from unittest.mock import patch
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R))
from local_edit_queue import LocalEditQueue
OUT=R/'development/test-outputs'/('queue-atomic-'+str(time.time_ns()));OUT.mkdir(parents=True)
class Tests(unittest.TestCase):
 def setUp(self):
  self.queue=LocalEditQueue(OUT/self._testMethodName);self.row={'id':'a'*32,'state':'running'};self.queue.save(self.row)
 def test_non_permission_error_preserves_previous_state(self):
  with patch('local_edit_queue.os.replace',side_effect=OSError('disk failure')) as replace:
   with self.assertRaises(OSError):self.queue.save({**self.row,'state':'completed'})
   self.assertEqual(replace.call_count,1)
  self.assertEqual(json.loads((self.queue.root/(self.row['id']+'.json')).read_text())['state'],'running')
 @unittest.skipUnless(os.name=='nt','Windows rename semantics')
 def test_persistent_access_denial_is_bounded(self):
  error=PermissionError('denied');error.winerror=5
  with patch('local_edit_queue.os.replace',side_effect=error) as replace:
   with self.assertRaises(PermissionError):self.queue.save({**self.row,'state':'completed'})
   self.assertEqual(replace.call_count,6)
  self.assertEqual(json.loads((self.queue.root/(self.row['id']+'.json')).read_text())['state'],'running')
 @unittest.skipUnless(os.name=='nt','Windows file sharing')
 def test_real_reader_releases_without_losing_completed_state(self):
  from ctypes import wintypes as wt
  kernel=ctypes.WinDLL('kernel32',use_last_error=True)
  kernel.CreateFileW.argtypes=[wt.LPCWSTR,wt.DWORD,wt.DWORD,ctypes.c_void_p,wt.DWORD,wt.DWORD,wt.HANDLE];kernel.CreateFileW.restype=wt.HANDLE
  kernel.CloseHandle.argtypes=[wt.HANDLE]
  target=self.queue.root/(self.row['id']+'.json')
  handle=kernel.CreateFileW(str(target),0x80000000,3,None,3,0,None)
  self.assertNotEqual(handle,ctypes.c_void_p(-1).value)
  released=threading.Event()
  def release():time.sleep(.08);kernel.CloseHandle(handle);released.set()
  worker=threading.Thread(target=release);worker.start()
  real=os.replace;attempts=[]
  def observed(a,b):
   try:return real(a,b)
   except PermissionError as exc:attempts.append(exc.winerror);raise
  try:
   with patch('local_edit_queue.os.replace',side_effect=observed):self.queue.save({**self.row,'state':'completed'})
  finally:worker.join()
  self.assertTrue(released.is_set());self.assertTrue(attempts)
  self.assertEqual(json.loads(target.read_text())['state'],'completed')
  self.assertFalse(target.with_suffix('.tmp').exists())
if __name__=='__main__':
 result=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
 (OUT/'results.json').write_text(json.dumps({'status':'PASS' if result.wasSuccessful() else 'FAIL','tests':result.testsRun,'skipped':len(result.skipped),'real_windows_handle':os.name=='nt'},indent=2));print(OUT);sys.exit(not result.wasSuccessful())
