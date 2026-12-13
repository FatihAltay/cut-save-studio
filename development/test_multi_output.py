"""Real multi-format queue, invalid combinations, resume/cancel and collisions."""
import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from desktop_url_download import DesktopRenderer
from edit_engine import capture,probe
from runtime_paths import media_engine
from native_download_queue import DownloadQueue
from download_output_plan import build_plan
from PIL import Image

class MultiOutput(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  self.source=self.root/'source.mp4';self.owner=DesktopRenderer();self.dest=self.root/'outputs';self.dest.mkdir()
  p=capture([media_engine('ffmpeg'),'-v','error','-nostdin','-f','lavfi','-i','color=s=64x64:r=10','-f','lavfi','-i','sine=sample_rate=48000','-t','6','-c:v','libx264','-c:a','aac',str(self.source)],self.owner);self.assertEqual(p.returncode,0)
  self.thumb=self.root/'cover.png';Image.new('RGB',(64,36),'red').save(self.thumb)
  self.metadata={'duration':6,'has_audio':True,'_thumbnail':str(self.thumb),'formats':[dict(id='direct',width=64,height=64,fps=10,vcodec='h264',acodec='aac',bytes=self.source.stat().st_size)]}
  self.values=dict(resolution=64,container='Auto',video_codec='Auto',audio_codec='Auto',fps=None)
  self.groups=[dict(name='Selection',time_cuts=[dict(start_seconds=1,end_seconds=2),dict(start_seconds=4,end_seconds=5)])]
  self.outputs=[dict(format=x) for x in ('MP3','WAV','MP4','MOV','PNG')]
  self.queue=DownloadQueue(self.root/'queue')
 def test_all_formats_one_source_and_collision(self):
  plan=build_plan(self.metadata,self.values,self.groups,self.outputs)
  existing=self.dest/'Thumbnail.png';existing.write_bytes(b'existing-user-file')
  jid=self.queue.add(self.source,plan,self.dest,thumbnail=self.thumb);events=[]
  result=self.queue.run(jid,self.owner,lambda row:events.append(dict(row)))
  self.assertEqual(len(result),5);self.assertEqual(existing.read_bytes(),b'existing-user-file')
  self.assertEqual([x['output_index'] for x in events],list(range(5)))
  for item in result[:4]:
   data=probe(item['path']);self.assertAlmostEqual(float(data['format']['duration']),2,delta=.15)
  self.assertEqual(len(list((self.root/'queue').glob('*.json'))),1)
 def test_invalid_codec_container_before_queue(self):
  for choice in [dict(format='MP4',video_codec='VP9-invalid'),dict(format='WAV',options={'codec':'aac'}),dict(format='MP3',options={'sample_rate':3}),dict(format='PNG-invalid')]:
   with self.assertRaises(Exception):build_plan(self.metadata,self.values,self.groups,[choice])
  self.assertEqual(list(self.dest.iterdir()),[])
 def test_cancel_then_resume_preserves_completed_output(self):
  plan=build_plan(self.metadata,self.values,self.groups,self.outputs)
  jid=self.queue.add(self.source,plan,self.dest,thumbnail=self.thumb)
  def progress(row):
   if row['output_index']==1:self.owner.cancel()
  with self.assertRaises(Exception):self.queue.run(jid,self.owner,progress)
  completed=list(self.dest.iterdir());self.assertEqual(len(completed),1);before=completed[0].read_bytes()
  result=self.queue.run(jid,DesktopRenderer(),lambda row:None)
  self.assertEqual(len(result),5);self.assertEqual(completed[0].read_bytes(),before)
  self.assertEqual(len(list(self.dest.iterdir())),5)

if __name__=='__main__':unittest.main()
