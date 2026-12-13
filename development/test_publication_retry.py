import sys,os,json,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from datetime import datetime
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R))
from media_publication import publish_reserved
OUT=R/'development/test-outputs'/('publication-'+datetime.now().strftime('%Y%m%d-%H%M%S'));OUT.mkdir()
class Tests(unittest.TestCase):
 def paths(self):
  p=OUT/(self._testMethodName+'.partial');p.write_bytes(b'verified');t=p.with_suffix('.mp4');t.touch();return p,t
 def denial(self):
  e=PermissionError('injected transient lock');e.winerror=5;return e
 def test_transient_bounded_success(self):
  p,t=self.paths();real=os.replace;count=0;report={}
  def replace(a,b):
   nonlocal count
   count+=1
   if count<3:raise self.denial()
   return real(a,b)
  with patch('media_publication.os.replace',side_effect=replace):publish_reserved(p,t,threading.Event(),report)
  self.assertEqual(t.read_bytes(),b'verified');self.assertEqual(len(report['publication_attempts']),3)
 def test_persistent_denied_no_fake_success(self):
  p,t=self.paths();report={}
  with patch('media_publication.os.replace',side_effect=self.denial()):
   with self.assertRaises(PermissionError):publish_reserved(p,t,threading.Event(),report)
  self.assertEqual(len(report['publication_attempts']),4);self.assertEqual(t.stat().st_size,0);self.assertTrue(p.exists())
 def test_changed_reservation_not_overwritten(self):
  p,t=self.paths();report={};real=os.replace
  def deny(a,b):t.write_bytes(b'other data');raise self.denial()
  with patch('media_publication.os.replace',side_effect=deny):
   with self.assertRaises(RuntimeError):publish_reserved(p,t,threading.Event(),report)
  self.assertEqual(t.read_bytes(),b'other data')
 def test_cancel_stops_wait(self):
  from edit_engine import RenderCancelled
  p,t=self.paths();cancel=threading.Event()
  def deny(a,b):cancel.set();raise self.denial()
  with patch('media_publication.os.replace',side_effect=deny):
   with self.assertRaises(RenderCancelled):publish_reserved(p,t,cancel,{})
suite=unittest.defaultTestLoader.loadTestsFromTestCase(Tests);result=unittest.TextTestRunner(verbosity=2).run(suite)
(OUT/'results.json').write_text(json.dumps({'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'status':'PASS' if result.wasSuccessful() else 'FAIL'}))
print(OUT);sys.exit(not result.wasSuccessful())
