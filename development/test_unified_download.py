"""No network, browser profile or real cookies: synthetic policy and media checks."""
import json,sys,tempfile,threading,unittest,wave
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from download_preferences import cookie_options
from desktop_media_download import export_asset,AssetJob
from desktop_url_download import DesktopRenderer
from PIL import Image

class DownloadTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
 def test_stale_optional_cookie_does_not_block_public_download(self):
  for path in ('',str(self.root/'missing.txt'),str(self.root)):
   self.assertEqual(cookie_options(True,path),{})
   with self.assertRaises(ValueError):cookie_options(True,path,required=True)
 def test_explicit_cookie_and_disabled_mode(self):
  source=self.root/'synthetic.txt';source.write_text('synthetic')
  self.assertEqual(cookie_options(True,str(source)),{'cookiefile':str(source)})
  self.assertEqual(cookie_options(False,str(source)),{})
  self.assertEqual(source.read_text(),'synthetic')
 def audio(self):
  source=self.root/'tone.wav'
  with wave.open(str(source),'wb') as w:w.setparams((1,2,8000,0,'NONE','not compressed'));w.writeframes(b'\0\0'*8000)
  return source
 def test_audio_outputs_decode_and_do_not_overwrite_source(self):
  source=self.audio();original=source.read_bytes()
  for fmt in ('MP3','WAV','FLAC','AAC'):
   result=export_asset(source,self.root,'audio',fmt,DesktopRenderer());self.assertGreater(result.stat().st_size,100)
   from edit_engine import probe
   metadata=probe(result);self.assertTrue(any(s.get('codec_type')=='audio' for s in metadata['streams']))
  self.assertEqual(source.read_bytes(),original)
 def test_existing_outputs_are_preserved(self):
  existing=self.root/'Audio.mp3';existing.write_bytes(b'personal-existing')
  result=export_asset(self.audio(),self.root,'audio','MP3',DesktopRenderer())
  self.assertNotEqual(result,existing);self.assertEqual(existing.read_bytes(),b'personal-existing')
 def test_artwork_png_keeps_dimensions(self):
  source=self.root/'synthetic.jpg';Image.new('RGB',(20,12),'red').save(source)
  result=export_asset(source,self.root,'artwork','PNG',DesktopRenderer())
  with Image.open(result) as im:self.assertEqual(im.size,(20,12));self.assertEqual(im.format,'PNG')
 def test_public_asset_job_uses_snapshot_and_owned_output(self):
  def action(job,owner,url,operation):
   self.assertEqual(url,'https://example.invalid/public');self.assertEqual(operation,'artwork')
   Image.new('RGB',(12,10)).save(job['folder']/'source.png')
   (job['folder']/'download-result.json').write_text(json.dumps({'file':'source.png'}))
  with patch('desktop_media_download.action',action):
   job=AssetJob('https://example.invalid/public','artwork','PNG',self.root).start();self.assertTrue(job.done.wait(10));self.assertEqual(job.state,'completed')
 def test_cancel_does_not_publish(self):
  owner=DesktopRenderer();owner.cancel()
  with self.assertRaises(Exception):export_asset(self.audio(),self.root,'audio','MP3',owner)
  self.assertFalse(list(self.root.glob('Audio*')))
 def test_no_browser_credentials_in_worker(self):
  source=(Path(__file__).resolve().parents[1]/'web/url_worker.py').read_text()
  self.assertIn("'cookiefile':None,'cookiesfrombrowser':None",source)
  # Only caption downloads may use the impersonating transport; everything else stays on audited Urllib.
  self.assertIn("allowed={'Urllib','CurlCFFI'} if spec['operation']=='subtitles' else {'Urllib'}",source)
  self.assertIn("if key not in allowed:director.handlers.pop(key).close()",source)
  self.assertIn("raise RuntimeError('audited_transport_unavailable')",source)
 def test_cancel_active_job_preserves_existing_files(self):
  entered=threading.Event()
  existing=self.root/'Image.png';existing.write_bytes(b'existing')
  def action(job,owner,url,operation):
   entered.set();self.assertTrue(owner.cancelled.wait(5));raise ValueError('cancelled')
  with patch('desktop_media_download.action',action):
   job=AssetJob('https://example.invalid/public','artwork','PNG',self.root).start()
   self.assertTrue(entered.wait(5));job.cancel();self.assertTrue(job.done.wait(5))
   self.assertEqual(job.state,'cancelled');self.assertIsNone(job.result)
  self.assertEqual(existing.read_bytes(),b'existing')
 def test_denied_source_does_not_publish_or_fallback(self):
  with patch('desktop_media_download.action',side_effect=ValueError('source_access_denied')) as action:
   job=AssetJob('https://example.invalid/public','audio','MP3',self.root).start()
   self.assertTrue(job.done.wait(5));self.assertEqual(job.state,'failed');self.assertEqual(action.call_count,1)
  self.assertFalse(list(self.root.iterdir()))
 def test_invalid_format_does_not_publish(self):
  with self.assertRaises(KeyError):export_asset(self.audio(),self.root,'audio','BAD',DesktopRenderer())
  self.assertFalse(list(self.root.glob('Audio*')))
 def test_worker_output_cannot_escape_owned_directory(self):
  outside=self.root/'outside.png';Image.new('RGB',(12,10)).save(outside)
  def action(job,owner,url,operation):
   (job['folder']/'download-result.json').write_text(json.dumps({'file':str(outside)}))
  with patch('desktop_media_download.action',action):
   job=AssetJob('https://example.invalid/public','artwork','PNG',self.root).start()
   self.assertTrue(job.done.wait(5));self.assertEqual(job.state,'failed');self.assertEqual(job.error,'invalid_download_path')
  self.assertEqual(list(self.root.iterdir()),[outside])
 def test_cover_selection_and_gallery_rejection_synthetic(self):
  from web.url_worker import artwork_url
  ydl=Mock();ydl.extract_info.return_value={'thumbnail':'https://example.invalid/cover.jpg'}
  self.assertEqual(artwork_url(ydl,'https://example.invalid/video'),'https://example.invalid/cover.jpg')
  ydl.extract_info.assert_called_once_with('https://example.invalid/video',download=False)
  ydl.reset_mock();self.assertEqual(artwork_url(ydl,'https://example.invalid/image.PNG?x=1'),'https://example.invalid/image.PNG?x=1')
  ydl.extract_info.assert_not_called()
  for info in ({'entries':[],'thumbnail':'https://example.invalid/cover.jpg'},{}):
   ydl.extract_info.return_value=info
   with self.assertRaises(ValueError):artwork_url(ydl,'https://example.invalid/page')
if __name__=='__main__':unittest.main()
