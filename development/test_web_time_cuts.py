"""Offline admission + real FFmpeg tests; no provider credentials or user state."""
import json,sys,tempfile,threading,unittest,zipfile,re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI,HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from web.download_api import DownloadSpec,install
from web.download_finish import finish
from web.compression import WebRenderer
from edit_engine import capture,RenderCancelled
from runtime_paths import media_engine

def metadata(duration=8):
 return {'duration':duration,'has_audio':True,'formats':[{'id':'a','width':160,'height':90,'fps':25,'extension':'mp4','vcodec':'h264','acodec':'aac','bytes':10000}]}

class Admission(unittest.TestCase):
 def setUp(self):
  self.state=SimpleNamespace(sessions={'guest':{}},jobs={},gate=threading.RLock(),session=lambda *a:'guest',launch_media_job=Mock(return_value={'id':'b'*32}),own=Mock(return_value={'state':'completed','source_url':'https://example.com/video','metadata':metadata()}))
  app=FastAPI();install(app,self.state,full_video_only=True,allow_cuts=True)
  self.client=TestClient(app);self.addCleanup(self.client.close)
  self.body={'inspect_job':'a'*32,'resolution':90,'time_cuts':[{'start_seconds':4,'end_seconds':8},{'start_seconds':0,'end_seconds':4}],'cut_output':'joined'}
 def test_cut_admission_and_budget(self):
  self.assertEqual(self.client.post('/api/download/start?admission_only=true',json=self.body).status_code,202)
  self.state.launch_media_job.assert_not_called()
  self.assertEqual(self.client.post('/api/download/start',json=self.body).status_code,202)
  self.assertEqual(self.state.launch_media_job.call_args.kwargs['processing_budget_bytes'],3_000_000_000)
 def test_source_and_repetition_limits(self):
  self.state.own.return_value['metadata']=metadata(601)
  self.assertEqual(self.client.post('/api/download/start',json=self.body).json()['detail'],'download_duration_limit')
  self.state.own.return_value['metadata']=metadata(600)
  self.body['time_cuts']=[{'start_seconds':0,'end_seconds':400}]*2
  self.assertEqual(self.client.post('/api/download/start',json=self.body).json()['detail'],'cut_duration_limit')
  self.state.launch_media_job.assert_not_called()
 def test_invalid_and_audio_schema(self):
  for cut in ({'start_seconds':3,'end_seconds':2},{'start_seconds':0,'end_seconds':9},{'start_seconds':0,'end_seconds':1,'audio':{'gain_db':13}},{'start_seconds':0,'end_seconds':1,'audio':{'lufs':-71}},{'start_seconds':0,'end_seconds':1,'audio':{'mode':'shell'}},{'start_seconds':0,'end_seconds':1,'audio':{'true_peak':1}}):
   with self.subTest(cut=cut):
    self.assertEqual(self.client.post('/api/download/start',json={**self.body,'time_cuts':[cut]}).status_code,422)
  for number in (float('nan'),float('inf')):
   with self.assertRaises(ValidationError):DownloadSpec(inspect_job='a'*32,time_cuts=[{'start_seconds':0,'end_seconds':1,'audio':{'gain_db':number}}])
  self.assertEqual(self.client.post('/api/download/start',json={**self.body,'time_cuts':self.body['time_cuts']*11}).status_code,422)
  self.state.launch_media_job.assert_not_called()
 def test_ownership_and_inspection_required(self):
  self.state.own.side_effect=HTTPException(404,'not_found')
  self.assertEqual(self.client.post('/api/download/start',json=self.body).status_code,404)
  self.state.own.side_effect=None;self.state.own.return_value['state']='running'
  self.assertEqual(self.client.post('/api/download/start',json=self.body).status_code,409)
  self.state.launch_media_job.assert_not_called()

class Render(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name);cls.source=cls.root/'source.mp4'
  cmd=[media_engine('ffmpeg'),'-v','error','-f','lavfi','-i','color=red:s=160x90:r=25:d=4','-f','lavfi','-i','color=blue:s=160x90:r=25:d=4','-f','lavfi','-i',r"aevalsrc=if(lt(t\,4)\,0.01\,0.2)*sin(2*PI*440*t):s=48000:d=8",'-filter_complex','[0:v][1:v]concat=n=2:v=1:a=0[v]','-map','[v]','-map','2:a','-c:v','libx264','-c:a','aac',str(cls.source)]
  result=capture(cmd);assert result.returncode==0,result.stderr
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def run_cut(self,name,**values):
  folder=self.root/name;folder.mkdir();job={'folder':folder}
  spec=DownloadSpec(inspect_job='a'*32,container='MP4',**values)
  finish(job,WebRenderer(),self.source,spec);return job
 def loudness(self,path,start):
  p=capture([media_engine('ffmpeg'),'-hide_banner','-ss',str(start),'-t','3','-i',str(path),'-vn','-af','ebur128=peak=true','-f','null','-'])
  self.assertEqual(p.returncode,0)
  return float(re.findall(rb'I:\s*([-\d.]+) LUFS',p.stderr)[-1])
 def pixel(self,path,start):
  p=capture([media_engine('ffmpeg'),'-v','error','-ss',str(start),'-i',str(path),'-frames:v','1','-vf','scale=1:1','-pix_fmt','rgb24','-f','rawvideo','-'])
  self.assertEqual(p.returncode,0);return tuple(p.stdout[:3])
 def test_join_order_and_independent_normalization(self):
  cuts=[{'start_seconds':4,'end_seconds':8,'audio':{'enabled':True}}, {'start_seconds':0,'end_seconds':4,'audio':{'enabled':True}}]
  job=self.run_cut('joined',time_cuts=cuts,cut_output='joined');path=job['result_path'];result=job['result']
  self.assertFalse(result['archive']);self.assertEqual(result['items'][0]['frames'],200)
  first,last=self.pixel(path,1),self.pixel(path,5)
  self.assertGreater(first[2],first[0]+150);self.assertGreater(last[0],last[2]+150)
  loud=[self.loudness(path,s) for s in (.5,4.5)]
  for value in loud:self.assertAlmostEqual(value,-14,delta=1)
  self.assertLess(abs(loud[0]-loud[1]),.5)
  print('Joined segment LUFS:',loud)
 def test_separate_zip_and_gain(self):
  job=self.run_cut('separate',time_cuts=[{'start_seconds':0,'end_seconds':4,'audio':{'enabled':True,'mode':'gain','gain_db':6,'limiter':False}},{'start_seconds':4,'end_seconds':8}],cut_output='separate')
  self.assertTrue(job['result']['archive'])
  with zipfile.ZipFile(job['result_path']) as z:
   self.assertEqual(z.namelist(),['cut-01.mp4','cut-02.mp4']);z.extractall(self.root/'unpacked')
  self.assertAlmostEqual(self.loudness(self.root/'unpacked/cut-01.mp4',.5)-self.loudness(self.source,.5),6,delta=.5)
 def test_no_frame_and_cancel_never_publish(self):
  with self.assertRaisesRegex(ValueError,'cut_has_no_frames'):self.run_cut('empty',time_cuts=[{'start_seconds':.001,'end_seconds':.002}])
  folder=self.root/'cancel';folder.mkdir();job={'folder':folder};owner=WebRenderer();owner.cancel()
  with self.assertRaises(RenderCancelled):finish(job,owner,self.source,DownloadSpec(inspect_job='a'*32,time_cuts=[{'start_seconds':0,'end_seconds':1}]))
  self.assertNotIn('result_path',job)
 def test_output_bound_never_publish(self):
  folder=self.root/'bound';folder.mkdir();job={'folder':folder};owner=WebRenderer();owner.output_limit_bytes=100
  with self.assertRaises(ValueError):finish(job,owner,self.source,DownloadSpec(inspect_job='a'*32,time_cuts=[{'start_seconds':0,'end_seconds':1}]))
  self.assertNotIn('result_path',job)
 def test_silent_source_and_short_normalized_cut(self):
  source=self.root/'silent.mp4'
  p=capture([media_engine('ffmpeg'),'-v','error','-i',str(self.source),'-an','-c:v','copy',str(source)])
  self.assertEqual(p.returncode,0)
  folder=self.root/'silent-out';folder.mkdir();job={'folder':folder}
  finish(job,WebRenderer(),source,DownloadSpec(inspect_job='a'*32,time_cuts=[{'start_seconds':0,'end_seconds':1,'audio':{'enabled':True}}]))
  self.assertIsNone(job['result']['items'][0]['audio_codec'])
  short=self.run_cut('short',time_cuts=[{'start_seconds':0,'end_seconds':.2,'audio':{'enabled':True}}])
  self.assertEqual(short['result']['items'][0]['frames'],5)

if __name__=='__main__':unittest.main(verbosity=2)
