"""Fresh YouTube selection and safe denial propagation; no external requests."""
import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web.url_worker import download_info
from web.download_errors import category,youtube_source

class DownloadRefreshTests(unittest.TestCase):
    def test_youtube_discards_resolved_inspection_selection(self):
        with tempfile.TemporaryDirectory() as root:
            folder=Path(root)
            (folder/'source-info.json').write_text(json.dumps({'format_id':'401+251','url':'stale-media'}))
            for url in ('https://youtu.be/rz1B4B2yBZY','https://www.youtube.com/watch?v=rz1B4B2yBZY'):
                ydl=Mock();ydl.params={'format':'313','outtmpl':{'default':str(folder/'download.%(ext)s')}};ydl.extract_info.return_value={'format_id':'313'}
                self.assertEqual(download_info(ydl,{'url':url,'reuse_info':True},folder),{'format_id':'313'})
                ydl.extract_info.assert_called_once_with(url,download=True)
                ydl.process_ie_result.assert_not_called()

    def test_generic_reuse_preserved(self):
        with tempfile.TemporaryDirectory() as root:
            folder=Path(root);info={'format_id':'direct'}
            (folder/'source-info.json').write_text(json.dumps(info))
            ydl=Mock();download_info(ydl,{'url':'https://example.com/video','reuse_info':True},folder)
            ydl.process_ie_result.assert_called_once_with(info,download=True)
            ydl.extract_info.assert_not_called()

    def test_access_denial_is_not_retried(self):
        ydl=Mock();ydl.params={'format':'313','outtmpl':{'default':'download.%(ext)s'}};ydl.extract_info.side_effect=RuntimeError('HTTP Error 403: Forbidden')
        with self.assertRaisesRegex(RuntimeError,'403'):
            download_info(ydl,{'url':'https://youtu.be/rz1B4B2yBZY','reuse_info':True},Path('unused'))
        self.assertEqual(ydl.extract_info.call_count,1)
        ydl.process_ie_result.assert_not_called()

    def test_contextual_http_error_without_youtube_in_message(self):
        for code in (403,429):
            self.assertEqual(category(f'HTTP Error {code}: Forbidden','https://youtu.be/rz1B4B2yBZY'),'youtube_public_access_blocked')
        for url in ('https://youtube.com.example.org/a','https://example.org/youtube.com',None):
            self.assertFalse(youtube_source(url))
            self.assertEqual(category('HTTP Error 403: Forbidden',url),'source_access_blocked')
        self.assertEqual(category('timeout','https://youtu.be/x'),'network_timeout')
        self.assertEqual(category('output_limit_exceeded','https://youtu.be/x'),'output_limit_exceeded')

    def test_worker_serializes_safe_source_aware_category(self):
        import web.url_worker as worker
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'request.json';path.write_text(json.dumps({'url':'https://youtu.be/rz1B4B2yBZY'}))
            with patch.object(sys,'argv',['worker',str(path)]),patch.object(worker,'main',side_effect=RuntimeError('HTTP Error 403: Forbidden')),patch('builtins.print'):
                with self.assertRaises(SystemExit) as raised:worker.run()
            self.assertEqual(raised.exception.code,1)
            self.assertEqual(json.loads((path.parent/'download-error.json').read_text()),{'category':'youtube_public_access_blocked','cause':'http_403'})

if __name__=='__main__':unittest.main()
