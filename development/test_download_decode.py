"""Strict serial decode still rejects damaged media; no provider requests."""
import sys,tempfile,subprocess,unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from edit_engine import EditRenderer
from runtime_paths import media_engine
from web.media import decode_download

class DecodeTests(unittest.TestCase):
    def test_complete_file_passes_and_truncation_fails(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'source.mp4'
            subprocess.run([media_engine('ffmpeg'),'-v','error','-nostdin','-n',
                            '-f','lavfi','-i','testsrc2=size=128x72:rate=30:duration=1',
                            '-c:v','libx264','-threads','1',str(path)],check=True,capture_output=True)
            self.assertEqual(decode_download(path,EditRenderer()).returncode,0)
            damaged=Path(root)/'damaged.mp4';data=path.read_bytes()
            damaged.write_bytes(data[:len(data)//2])
            self.assertNotEqual(decode_download(damaged,EditRenderer()).returncode,0)

    def test_portable_retry_requires_full_success_and_preserves_strict_flags(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'file.mp4'
            for final_code in (0,1):
                with patch('edit_engine.capture',side_effect=[subprocess.CompletedProcess([],1,b'',b'corrupt frame'),
                                                          subprocess.CompletedProcess([],final_code,b'',b'')]) as run:
                    self.assertEqual(decode_download(path,EditRenderer()).returncode,final_code)
                    self.assertEqual(run.call_count,2)
                    command=run.call_args.args[0]
                    self.assertIn('-xerror',command)
                    self.assertEqual(command[command.index('-cpuflags')+1],'0')
                    self.assertEqual(command[command.index('-protocol_whitelist')+1],'file,pipe')

if __name__=='__main__':unittest.main()
