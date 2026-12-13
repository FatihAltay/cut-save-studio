"""Native local conversion/download checkpoint tests; never fetch a URL."""
import os,sys,time,json,threading,subprocess,unittest,hashlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R));OUT=R/'development/test-outputs'/('native-durable-'+str(time.time_ns()));OUT.mkdir(parents=True)
os.environ['LOCALAPPDATA']=str(OUT/'localappdata')
from runtime_paths import media_engine
from edit_engine import EditRenderer
from native_conversion_queue import ConversionQueue
from native_download_queue import DownloadQueue
from web.download_api import DownloadSpec
import StudioPro as studio

class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.source=OUT/'source.mkv'
  subprocess.run([media_engine('ffmpeg'),'-v','error','-f','lavfi','-i','color=red:s=320x180:r=30:d=1','-c:v','ffv1',str(cls.source)],capture_output=True,check=True)
 def adapter(self):
  records=[];noop=SimpleNamespace(configure=lambda **kw:None,set=lambda x:None)
  app=SimpleNamespace(get_source_duration=lambda path:1,after=lambda delay,fn:fn(),c_prog_bar=noop,lbl_c_durum=noop,lbl_c_metrik=noop,btn_donustur_baslat=noop,btn_donustur_iptal=noop,gecmise_ekle=lambda **kw:records.append(kw),_convert_cancel_event=threading.Event(),_convert_process=None)
  return app,records
 def test_conversion_recovery_and_cancellation(self):
  app,records=self.adapter();queue=ConversionQueue(OUT/'convert-queue');folder=OUT/'convert';folder.mkdir()
  args=(str(self.source),'Video Dönüştür','MP4 (Evrensel)',False,'',str(folder),None)
  jid=queue.add(args);reopened=ConversionQueue(queue.root)
  with patch.object(studio.messagebox,'showerror',side_effect=AssertionError):
   result=reopened.run(jid,lambda *a:studio.ModernDownloaderStudio.donustur_worker(app,*a),None)
  self.assertEqual(result['state'],'completed');self.assertTrue(Path(result['path']).is_file());self.assertIn('320x180_1.000s_h264',Path(result['path']).name)
  app._convert_cancel_event.set();jid=queue.add(args)
  result=queue.run(jid,lambda *a:studio.ModernDownloaderStudio.donustur_worker(app,*a),None)
  self.assertEqual(result['state'],'interrupted');self.assertEqual(len(list(folder.glob('CSS_*.mp4'))),1)
 def test_conversion_encoder_failure_is_not_success(self):
  app,records=self.adapter();folder=OUT/'failed';folder.mkdir();real=studio.subprocess.Popen
  def fail(cmd,*args,**kwargs):
   if '-c:v' in cmd:cmd=list(cmd);cmd[cmd.index('-c:v')+1]='missing_test_encoder'
   return real(cmd,*args,**kwargs)
  with patch.object(studio.subprocess,'Popen',side_effect=fail),patch.object(studio.messagebox,'showerror') as shown:
   result=studio.ModernDownloaderStudio.donustur_worker(app,str(self.source),'Video Dönüştür','MP4 (Evrensel)',False,'',str(folder))
  self.assertEqual(result['state'],'failed');self.assertFalse(list(folder.glob('CSS_*.mp4')))
  # The person sees what to do, not a raw FFmpeg stderr tail.
  detail=str(shown.call_args.args[1].values[0]);self.assertIn('Seçilen codec',detail);self.assertNotIn('missing_test_encoder',detail)
 def test_conversion_refuses_full_disk_before_encoding(self):
  app,records=self.adapter();folder=OUT/'full';folder.mkdir();started=[]
  real=studio.subprocess.Popen
  def spy(cmd,*a,**k):
   if '-c:v' in cmd:started.append(cmd)
   return real(cmd,*a,**k)
  tiny=SimpleNamespace(total=1<<30,used=(1<<30)-1024,free=1024)
  with patch('media_failure.shutil.disk_usage',return_value=tiny),patch.object(studio.subprocess,'Popen',side_effect=spy),patch.object(studio.messagebox,'showerror') as shown:
   result=studio.ModernDownloaderStudio.donustur_worker(app,str(self.source),'Video Dönüştür','MP4 (Evrensel)',False,'',str(folder))
  self.assertEqual(result['state'],'failed');self.assertEqual(started,[]);self.assertFalse(list(folder.iterdir()))
  self.assertIn('yeterli boş alan yok',str(shown.call_args.args[1].values[0]))
 def test_prepared_download_group_checkpoint_no_replay(self):
  folder=OUT/'downloads';folder.mkdir();queue=DownloadQueue(OUT/'download-queue')
  specs=[{'name':str(i),'spec':DownloadSpec(inspect_job='0'*32,container='MP4',video_codec='H.264',time_cuts=[{'start_seconds':i*.5,'end_seconds':(i+1)*.5}],cut_output='joined').model_dump()} for i in range(2)]
  jid=queue.add(self.source,specs,folder);owner=EditRenderer();calls=[]
  def progress(job):
   calls.append(job)
   if len(calls)==2:owner.cancel()
  with self.assertRaises(Exception):queue.run(jid,owner,progress)
  checkpoint=json.loads((queue.root/(jid+'.json')).read_text(encoding='utf-8'));self.assertEqual(len(checkpoint['completed']),1)
  first=checkpoint['completed'][0];before=Path(first['path']).read_bytes()
  result=DownloadQueue(queue.root).run(jid,EditRenderer(),lambda p:None)
  self.assertEqual(len(result),2);self.assertEqual(Path(first['path']).read_bytes(),before);self.assertEqual(len(list(folder.glob('*.mp4'))),2)
  self.assertTrue(all(x['decode_exit']==0 for x in result));self.assertTrue(self.source.exists())
  with self.assertRaisesRegex(ValueError,'completed'):queue.run(jid,EditRenderer(),lambda p:None)

if __name__=='__main__':
 result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests));(OUT/'results.json').write_text(json.dumps({'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors)},indent=2));print(OUT);sys.exit(not result.wasSuccessful())
