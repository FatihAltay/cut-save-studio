"""Measured dBFS/dBTP evidence including encode retry, silence and short segments."""
import unittest,tempfile,json,sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web.download_api import DownloadSpec
from web.download_audio import finish_audio
from web.download_finish import finish
from web.compression import WebRenderer
from edit_engine import capture
from runtime_paths import media_engine
from pydantic import ValidationError

class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name);cls.source=cls.root/'source.mp4';cls.silent=cls.root/'silent.wav'
  for p,audio,video in [(cls.source,'aevalsrc=0.8*sin(2*PI*997*t):s=48000:d=2',True),(cls.silent,'anullsrc=r=48000:cl=stereo:d=1',False)]:
   cmd=[media_engine('ffmpeg'),'-v','error']
   if video:cmd+=['-f','lavfi','-i','color=blue:s=160x90:r=25:d=2']
   cmd+=['-f','lavfi','-i',audio]
   cmd+=['-c:v','libx264','-c:a','aac'] if video else ['-c:a','pcm_s16le']
   result=capture(cmd+[str(p)]);assert result.returncode==0,result.stderr
 @classmethod
 def tearDownClass(cls):cls.temp.cleanup()
 def job(self,name):
  path=self.root/name;path.mkdir();return {'folder':path}
 def test_selected_dbtp_on_video_and_audio(self):
  for kind in ('video','audio'):
   job=self.job('peak-'+kind)
   spec=DownloadSpec(inspect_job='a'*32,media_kind=kind,audio_format='AAC',time_cuts=[{'start_seconds':0,'end_seconds':1,'audio':{'enabled':True,'mode':'peak','ceiling_db':-3}},{'start_seconds':1,'end_seconds':2,'audio':{'enabled':True,'mode':'peak','ceiling_db':-18}}],cut_output='joined')
   (finish_audio if kind=='audio' else finish)(job,WebRenderer(),self.source,spec)
   rows=job['result']['audio_analysis'][0]
   for row,ceiling in zip(rows,(-3,-18)):
    self.assertTrue(row['ceiling_verified']);self.assertLessEqual(row['output']['true_peak_dbtp'],ceiling);self.assertLessEqual(row['output']['peak_dbfs'],ceiling)
    self.assertIsNotNone(row['source']['peak_dbfs']);self.assertIsNotNone(row['source']['true_peak_dbtp'])
   print(kind,json.dumps(rows))
 def test_whole_audio_and_deep_ceiling(self):
  job=self.job('whole-deep');spec=DownloadSpec(inspect_job='a'*32,media_kind='audio',audio_format='FLAC',whole_audio={'enabled':True,'mode':'peak','ceiling_db':-30})
  finish_audio(job,WebRenderer(),self.source,spec)
  self.assertLessEqual(job['result']['audio_analysis'][0][0]['output']['true_peak_dbtp'],-30)
 def test_silence_and_short_cut(self):
  for name,path,end in [('silence',self.silent,1),('short',self.source,.05)]:
   job=self.job(name);spec=DownloadSpec(inspect_job='a'*32,media_kind='audio',audio_format='WAV',time_cuts=[{'start_seconds':0,'end_seconds':end,'audio':{'enabled':True,'mode':'peak','ceiling_db':-9}}])
   finish_audio(job,WebRenderer(),path,spec);row=job['result']['audio_analysis'][0][0]
   self.assertEqual(row['silent'],name=='silence');self.assertTrue(row['ceiling_verified'])
   if name=='silence':self.assertEqual(row['applied_gain_db'],0)
 def test_post_codec_failure_retry_and_no_publish(self):
  spec=DownloadSpec(inspect_job='a'*32,media_kind='audio',audio_format='AAC',whole_audio={'enabled':True,'mode':'peak','ceiling_db':-6})
  with patch('web.download_audio_analysis.verify_segments',side_effect=[([{'retry':True}],.5),([{'ceiling_verified':True,'output':{'peak_dbfs':-7,'true_peak_dbtp':-7}}],0)]) as verify:
   job=self.job('retry');finish_audio(job,WebRenderer(),self.source,spec);self.assertEqual(verify.call_count,2)
   self.assertIn('attempt-1',job['result_path'].name)
  with patch('web.download_audio_analysis.verify_segments',return_value=([{}],.5)) as verify:
   job=self.job('reject')
   with self.assertRaisesRegex(ValueError,'audio_peak_limit_exceeded'):finish_audio(job,WebRenderer(),self.source,spec)
   self.assertEqual(verify.call_count,3);self.assertNotIn('result_path',job)
 def test_ceiling_schema(self):
  for n in (-31,1,float('nan'),float('inf')):
   with self.assertRaises(ValidationError):DownloadSpec(inspect_job='a'*32,whole_audio={'enabled':True,'ceiling_db':n})

if __name__=='__main__':unittest.main(verbosity=2)
