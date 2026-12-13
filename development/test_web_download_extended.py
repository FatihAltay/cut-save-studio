"""Grouped video/audio and bounded collection discovery, offline synthetic evidence."""
import sys,tempfile,unittest,zipfile,json,threading
from pathlib import Path
from unittest.mock import Mock,patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web.download_api import DownloadSpec,install,selection
from web.download_audio import finish_audio,local_probe
from web.download_finish import finish
from web.download_output import download_quote
from web.compression import WebRenderer
from web.channel_media import discover
from edit_engine import capture,RenderCancelled
from runtime_paths import media_engine
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

CUTS=[{'start_seconds':0,'end_seconds':4,'audio':{'enabled':True}}, {'start_seconds':4,'end_seconds':8,'audio':{'enabled':True}}]
class Model(unittest.TestCase):
 def test_groups_must_partition_cuts_once(self):
  for ids in ([0,0],[0],[0,2],[True,1],[0.1,1]):
   with self.subTest(ids=ids),self.assertRaises(ValidationError):DownloadSpec(inspect_job='a'*32,time_cuts=CUTS,output_groups=[{'name':'G','cut_indices':ids}])
  s=DownloadSpec(inspect_job='a'*32,time_cuts=CUTS,output_groups=[{'name':'Bölüm','cut_indices':[1,0]}]);self.assertEqual(s.output_groups[0].cut_indices,[1,0])
 def test_audio_quote_and_silent_rejection(self):
  spec=DownloadSpec(inspect_job='a'*32,media_kind='audio',audio_format='WAV',audio_sample_rate=96000,audio_pcm='pcm_f32le')
  q=download_quote({'duration':600},spec);self.assertEqual(q['output_limit_bytes'],100_000_000);self.assertEqual(q['output_fit'],'may_exceed')
  with self.assertRaisesRegex(ValueError,'source_has_no_audio'):selection({'has_audio':False},media_kind='audio')
  with self.assertRaises(ValidationError):DownloadSpec(inspect_job='a'*32,media_kind='audio',audio_sample_rate=96000)
 def test_hosted_collection_no_preview_fetch(self):
  ydl=Mock();ydl.params={};ydl.extract_info.return_value={'_type':'playlist','title':'Test','entries':[{'id':str(i),'url':f'https://example.com/{i}.mp4','title':f'Video {i}','thumbnails':[{'url':'https://example.com/x.jpg','width':100}]} for i in range(21)]}
  with tempfile.TemporaryDirectory() as t,patch('web.channel_media.image',side_effect=AssertionError('Unexpected image transfer')):
   data=discover(ydl,{'url':'https://example.com/list','page':2,'hosted':True},Path(t))
  self.assertEqual(len(data['items']),20);self.assertTrue(data['has_more']);self.assertEqual(data['previews'],{});self.assertEqual(data['assets'],{})
  self.assertEqual(ydl.params['playliststart'],21);self.assertEqual(ydl.params['playlistend'],41)
 def test_collection_admission_bounds(self):
  state=SimpleNamespace(sessions={'s':{}},jobs={},gate=threading.RLock(),session=lambda *a:'s',launch_media_job=Mock(return_value={'id':'a'*32}))
  app=FastAPI();install(app,state,full_video_only=True,allow_cuts=True)
  with TestClient(app) as c:
   self.assertEqual(c.post('/api/download/collection',json={'url':'http://127.0.0.1/a'}).status_code,422)
   self.assertEqual(c.post('/api/download/collection',json={'url':'https://example.com/list','page':51}).status_code,422)
   state.launch_media_job.assert_not_called()
   with patch('web.network_guard.validate_url'):
    self.assertEqual(c.post('/api/download/collection',json={'url':'https://example.com/list'}).status_code,202)
   self.assertEqual(state.launch_media_job.call_args.kwargs['processing_budget_bytes'],32_000_000)

class Media(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  from development.test_web_time_cuts import Render
  Render.setUpClass();cls.fixture=Render;cls.root=Render.root;cls.source=Render.source
 @classmethod
 def tearDownClass(cls):cls.fixture.tearDownClass()
 def test_custom_video_groups_order_and_safe_names(self):
  folder=self.root/'custom-video';folder.mkdir();job={'folder':folder}
  spec=DownloadSpec(inspect_job='a'*32,time_cuts=[*CUTS,{'start_seconds':0,'end_seconds':1}],output_groups=[{'name':'../CON','cut_indices':[1,0]},{'name':'../CON','cut_indices':[2]}])
  finish(job,WebRenderer(),self.source,spec)
  with zipfile.ZipFile(job['result_path']) as z:
   self.assertEqual(len(z.namelist()),2);self.assertEqual(len(set(z.namelist())),2)
   self.assertTrue(all('/' not in n and '\\' not in n for n in z.namelist()))
  self.assertEqual([c['start_seconds'] for c in job['result']['items'][0]['cuts']],[4,0])
  self.assertEqual(job['result']['items'][0]['frames'],200)
 def test_audio_formats_and_independent_normalization(self):
  for fmt in ('MP3','WAV','FLAC','AAC'):
   with self.subTest(format=fmt):
    folder=self.root/('audio-'+fmt);folder.mkdir();job={'folder':folder}
    spec=DownloadSpec(inspect_job='a'*32,media_kind='audio',audio_format=fmt,time_cuts=CUTS,output_groups=[{'name':'Bölüm','cut_indices':[1,0]}])
    finish_audio(job,WebRenderer(),self.source,spec)
    data=local_probe(job['result_path'],WebRenderer());self.assertEqual([s['codec_type'] for s in data['streams']],['audio'])
    self.assertAlmostEqual(float(data['format']['duration']),8,delta=.15)
    self.assertEqual(job['source_name'],'Bölüm')
    values=[self.fixture.loudness(self,job['result_path'],t) for t in (.5,4.5)]
    for n in values:self.assertAlmostEqual(n,-14,delta=1)
    print(fmt,'segment LUFS',values)
 def test_audio_archive_size_and_cancel(self):
  folder=self.root/'audio-zip';folder.mkdir();job={'folder':folder}
  spec=DownloadSpec(inspect_job='a'*32,media_kind='audio',audio_format='FLAC',time_cuts=CUTS)
  finish_audio(job,WebRenderer(),self.source,spec)
  with zipfile.ZipFile(job['result_path']) as z:self.assertEqual(len(z.namelist()),2)
  for name,cancel in [('audio-bound',False),('audio-cancel',True)]:
   folder=self.root/name;folder.mkdir();job={'folder':folder};owner=WebRenderer()
   if cancel:owner.cancel()
   else:owner.output_limit_bytes=100
   with self.assertRaises((ValueError,RenderCancelled)):finish_audio(job,owner,self.source,spec)
   self.assertNotIn('result_path',job)

if __name__=='__main__':unittest.main(verbosity=2)
