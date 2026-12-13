"""Real audio trims: timestamps, joined/separate groups, codec and cancellation."""
import sys,unittest,tempfile,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from desktop_media_download import export_audio_groups
from desktop_url_download import DesktopRenderer
from download_workspace_model import CutGroups
from runtime_paths import media_engine
from edit_engine import capture,probe

class AudioScope(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  self.source=self.root/'source.mkv';self.owner=DesktopRenderer()
  result=capture([media_engine('ffmpeg'),'-v','error','-nostdin','-f','lavfi','-i','color=c=black:s=64x64:r=10','-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','12','-c:v','libx264','-c:a','pcm_s16le',str(self.source)],self.owner)
  self.assertEqual(result.returncode,0,result.stderr)
  self.original=hashlib.sha256(self.source.read_bytes()).hexdigest()
 def verify(self,path,duration,codec):
  data=probe(path);self.assertAlmostEqual(float(data['format']['duration']),duration,delta=.15)
  self.assertEqual([s['codec_type'] for s in data['streams']],['audio'])
  self.assertEqual(data['streams'][0]['codec_name'],codec)
 def test_ranges_joined_and_separate_all_codecs(self):
  model=CutGroups(12);model.add(2.25,4.75);model.add(8,9.5)
  for fmt,codec in [('MP3','mp3'),('WAV','pcm_s16le'),('FLAC','flac'),('AAC','aac')]:
   model.preset(False);outputs=export_audio_groups(self.source,self.root,fmt,model.snapshot(),self.owner)
   self.assertEqual(len(outputs),1);self.verify(outputs[0],4,codec)
   model.preset(True);outputs=export_audio_groups(self.source,self.root,fmt,model.snapshot(),self.owner)
   self.assertEqual(len(outputs),2)
   for output,duration in zip(outputs,(2.5,1.5)):self.verify(output,duration,codec)
  self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(),self.original)
 def test_whole_audio(self):
  result=export_audio_groups(self.source,self.root,'WAV',[dict(name='Whole',time_cuts=[])],self.owner)
  self.verify(result[0],12,'pcm_s16le')
 def test_three_hour_source_late_interval(self):
  import struct,math,wave,array
  source=self.root/'three-hours.wav';rate=8000;size=10800*rate*2
  # Generated silent PCM with a tone only around the requested second hour.
  # Seek/truncate is confined to this test's own new temporary file.
  tone=array.array('h',(int(12000*math.sin(2*math.pi*440*n/rate)) for n in range(6*rate)))
  with source.open('xb') as stream:
   stream.write(struct.pack('<4sI4s4sIHHIIHH4sI',b'RIFF',size+36,b'WAVE',b'fmt ',16,1,1,rate,rate*2,2,16,b'data',size))
   stream.seek(44+7200*rate*2);stream.write(tone.tobytes());stream.truncate(size+44)
  outputs=export_audio_groups(source,self.root,'WAV',[dict(name='Late interval',time_cuts=[dict(start_seconds=7200.25,end_seconds=7203.75)])],self.owner)
  self.verify(outputs[0],3.5,'pcm_s16le')
  with wave.open(str(outputs[0]),'rb') as stream:
   samples=array.array('h',stream.readframes(stream.getnframes()))
  self.assertGreater(sum(abs(n) for n in samples)/len(samples),1000)
 def test_invalid_and_cancelled_do_not_publish(self):
  with self.assertRaises(ValueError):export_audio_groups(self.source,self.root,'MP3',[dict(name='Bad',time_cuts=[dict(start_seconds=11,end_seconds=13)])],self.owner)
  self.owner.cancel()
  with self.assertRaises(Exception):export_audio_groups(self.source,self.root,'MP3',[dict(name='Cancel',time_cuts=[])],self.owner)
  self.assertEqual(list(self.root.glob('*.mp3')),[])

if __name__=='__main__':unittest.main()
