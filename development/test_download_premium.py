"""Free edition quality: every resolution is selectable; real 8K is validated, never gated."""
import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web.download_quality import catalog
from web.download_api import selection,DownloadSpec
from desktop_url_download import DesktopRenderer
from web.download_finish import finish
from edit_engine import EditRenderer,capture
from runtime_paths import media_engine

def metadata():
 return {'duration':1,'has_audio':False,'formats':[dict(id=str(h),width=w,height=h,fps=1,vcodec='h264',acodec='none',bytes=10000,extension='mp4') for w,h in [(3840,2160),(7680,4320)]]}
class FreeQuality(unittest.TestCase):
 def test_every_resolution_unlocked(self):
  m=metadata();self.assertFalse(any(r['locked'] for r in catalog(m)['resolutions']))
  self.assertEqual(selection(m,resolution=2160)[1],['2160'])
  for values in ({'resolution':4320},{'format_id':'4320'}):self.assertEqual(selection(m,**values)[1],['4320'])
  with self.assertRaises(Exception):DownloadSpec(inspect_job='a'*32,premium=True)
 def test_desktop_always_full_quality(self):
  self.assertTrue(DesktopRenderer().download_premium)
 def test_real_8k_finish_and_cut(self):
  with tempfile.TemporaryDirectory() as temp:
   root=Path(temp)
   for size in ('7680x4320','4320x7680'):
    source=root/(size+'.mp4');owner=EditRenderer()
    result=capture([media_engine('ffmpeg'),'-v','error','-nostdin','-f','lavfi','-i',f'color=size={size}:rate=1','-frames:v','1','-c:v','libx264','-preset','ultrafast','-threads','1',str(source)],owner);self.assertEqual(result.returncode,0)
    job={'folder':root};finish(job,owner,source,DownloadSpec(inspect_job='a'*32));self.assertEqual(job['result']['items'][0]['resolution'],4320);self.assertEqual(job['result']['decode_exit'],0)
    if size=='7680x4320':
     encoded=root/'encoded';encoded.mkdir();cut=DownloadSpec(inspect_job='a'*32,resolution=4320,container='MP4',video_codec='H.264',time_cuts=[{'start_seconds':0,'end_seconds':1}])
     job={'folder':encoded};finish(job,owner,source,cut);self.assertEqual(job['result']['method'],'encode');self.assertEqual(job['result']['items'][0]['frames'],1)
if __name__=='__main__':unittest.main(verbosity=2)
