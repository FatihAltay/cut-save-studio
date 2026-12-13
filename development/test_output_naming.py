import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from output_naming import output_name
from audio_processing import AudioSettings
class Tests(unittest.TestCase):
 def test_metadata_safety_and_uniqueness(self):
  args=dict(width=1920,height=1080,duration=2.5,codec='H.264',audio=AudioSettings(enabled=True,mode='LUFS').snapshot())
  name=output_name('../../CON:<bad>',**args)
  self.assertIn('1920x1080_2.500s',name);self.assertIn('H.264',name)
  self.assertIn('-14LUFS',name);self.assertIn('dBTP',name)
  signed=output_name('audio',audio={'normalization_enabled':True,'audio_mode':'lufs','lufs':-14,'db':-1.5})
  self.assertIn('-14LUFS_-1.5dBTP',signed)
  self.assertIn('-3dB',output_name('audio',audio={'normalization_enabled':True,'audio_mode':'gain','gain_db':-3}))
  self.assertFalse(any(c in name for c in '<>:/\\'))
  self.assertNotEqual(name,output_name('../../CON:<bad>',**args))
if __name__=='__main__':unittest.main(verbosity=2)
