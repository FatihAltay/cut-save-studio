"""Bounded web URL admission; no external network."""
import sys,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.testclient import TestClient
from web.download_api import install
class Tests(unittest.TestCase):
 def setUp(self):
  self.state=SimpleNamespace(sessions={'guest':{}},jobs={},gate=threading.RLock(),session=lambda *a:'guest',launch_media_job=Mock(return_value={'id':'a'*32}),own=Mock())
  app=FastAPI();install(app,self.state,full_video_only=True);self.client=TestClient(app);self.addCleanup(self.client.close)
 def test_provider_denial_is_not_generic_failure(self):
  from web.download_errors import category
  self.assertEqual(category('HTTP Error 403 caused by Cloudflare anti-bot challenge'),'source_access_blocked')
  self.assertEqual(category('HTTP Error 403','https://youtube.com/watch?v=example'),'youtube_public_access_blocked')
 def test_private_url_rejected_before_launch(self):
  r=self.client.post('/api/download/inspect',json={'url':'http://127.0.0.1/test.mp4'})
  self.assertEqual(r.status_code,422);self.state.launch_media_job.assert_not_called()
 def test_rate_and_workspace_bound(self):
  with patch('web.network_guard.validate_url'):
   for _ in range(12):self.assertEqual(self.client.post('/api/download/inspect',json={'url':'https://example.com/video.mp4'}).status_code,202)
   self.assertEqual(self.client.post('/api/download/inspect',json={'url':'https://example.com/video.mp4'}).status_code,429)
  self.assertEqual(self.state.launch_media_job.call_args.kwargs['processing_budget_bytes'],32_000_000)
 def test_busy_session_rejected(self):
  self.state.jobs['x']={'session':'guest','state':'running'}
  with patch('web.network_guard.validate_url'):
   self.assertEqual(self.client.post('/api/download/inspect',json={'url':'https://example.com/a.mp4'}).status_code,409)
  self.state.launch_media_job.assert_not_called()
 def test_segments_and_long_source_rejected(self):
  self.state.own.return_value={'state':'completed','source_url':'https://example.com/a.mp4','metadata':{'duration':601}}
  body={'inspect_job':'a'*32}
  self.assertEqual(self.client.post('/api/download/start',json=body).json()['detail'],'download_duration_limit')
  body['time_cuts']=[{'start_seconds':0,'end_seconds':1}]
  self.assertEqual(self.client.post('/api/download/start',json=body).json()['detail'],'full_video_only')
  self.state.launch_media_job.assert_not_called()
if __name__=='__main__':unittest.main()
