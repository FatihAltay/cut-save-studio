import sys,tempfile,subprocess,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import edit_engine
from edit_models import EditSource,EditClip,EditPlan,EditOutput
from media_validation import decode_media
from download_output_plan import source_preference

class SharedValidation(unittest.TestCase):
    def test_renderer_uses_bounded_strict_recovery_and_never_publishes_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source.mp4'
            subprocess.run([edit_engine.media_engine('ffmpeg'),'-v','error','-f','lavfi','-i',
                'testsrc2=s=64x64:r=10:d=1','-c:v','libx264',str(source)],check=True,capture_output=True)
            model=EditSource('s',str(source),tuple(n/10 for n in range(10)),1,64,64,False)
            plan=EditPlan((model,),(EditClip('s',0,10),),EditOutput(include_audio=False))
            original=edit_engine.capture
            for recovery in (True,False):
                calls=[];folder=root/str(recovery)
                def capture(command,*args,**kwargs):
                    if '-xerror' in command:
                        calls.append(command)
                        if len(calls)==1 or not recovery:
                            return subprocess.CompletedProcess(command,1,b'',b'corrupt frame')
                    return original(command,*args,**kwargs)
                with patch('edit_engine.capture',side_effect=capture):
                    if recovery:
                        result=edit_engine.EditRenderer().render(plan,folder)
                        self.assertEqual(result['decode_exit'],0)
                        self.assertTrue(Path(result['path']).is_file())
                    else:
                        with self.assertRaisesRegex(RuntimeError,'Output full decode failed'):
                            edit_engine.EditRenderer().render(plan,folder)
                        self.assertFalse(list(folder.glob('*.mp4')))
                self.assertEqual(len(calls),2)
                for cmd in calls:
                    self.assertIn('-xerror',cmd);self.assertIn('file,pipe',cmd)
                    self.assertIn('0:v?',cmd);self.assertIn('0:a?',cmd)

    def test_cancel_does_not_start_recovery(self):
        owner=edit_engine.EditRenderer();owner.cancel()
        with patch('edit_engine.capture',return_value=subprocess.CompletedProcess([],1,b'',b'')) as capture:
            self.assertEqual(decode_media('unused.mp4',owner).returncode,1)
            self.assertEqual(capture.call_count,1)

    def test_source_audio_preference_and_cache_invalidation(self):
        values={'resolution':1080,'container':'Auto','fps':None}
        chosen=source_preference(values,[{'format':'MP4'},{'format':'PNG'}])
        self.assertEqual(chosen['container'],'MP4');self.assertEqual(values['container'],'Auto')
        self.assertEqual(source_preference(values,[{'format':'MP4'},{'format':'WebM'}]),values)
        from desktop_url_session import WorkspaceSession
        with tempfile.TemporaryDirectory() as temp:
            session=WorkspaceSession('https://example.invalid/video',temp)
            session.metadata={};session.owner=edit_engine.EditRenderer()
            def action(job,owner,url,operation,formats,**kwargs):
                path=job['folder']/'source.mkv';path.write_bytes(b'fixture')
                job.update(result_path=path,metadata={'selected_format_id':'137'})
            try:
                # prepare() reaches the worker through transient_retry, which
                # calls web.download_api.action; patch that, not the old import.
                with patch.object(session,'key',return_value=('137',)),patch('web.download_api.action',side_effect=action) as run:
                    session.prepare(values);session.prepare(chosen);session.prepare(chosen)
                    self.assertEqual(run.call_count,2)
                    self.assertEqual(run.call_args.kwargs['preferred_container'],'MP4')
            finally:session.temp.cleanup()

if __name__=='__main__':unittest.main()
