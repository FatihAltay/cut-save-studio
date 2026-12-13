"""Transport recovery, partial-file isolation and denial boundaries."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from web.download_recovery import extract_download, TRANSPORT_OPTIONS

URL = 'https://www.youtube.com/watch?v=public'


class RecoveryTests(unittest.TestCase):
    def downloader(self, failures, selector='137/248'):
        ydl = Mock()
        ydl.params = {'format': selector, 'outtmpl': {'default': 'job/download.%(ext)s'}}
        ydl.extract_info.side_effect = failures
        return ydl

    def test_success_never_retries(self):
        ydl = self.downloader([{'format_id': '137'}]); wait = Mock()
        self.assertEqual(extract_download(ydl, URL, Path('job'), sleep=wait), {'format_id': '137'})
        self.assertEqual(ydl.extract_info.call_count, 1); wait.assert_not_called()

    def test_timeout_then_fresh_retry_has_distinct_partial_file(self):
        ydl = self.downloader([RuntimeError('timed out'), {'format_id': '137'}]); wait = Mock()
        result = extract_download(ydl, URL, Path('job'), sleep=wait)
        self.assertEqual(result['format_id'], '137')
        self.assertEqual(Path(ydl.params['outtmpl']['default']).name, 'recovery-1-download.%(ext)s')
        self.assertEqual(ydl.params['format'], '137/248')
        wait.assert_called_once_with(1)

    def test_next_approved_format_after_two_transient_failures(self):
        ydl = self.downloader([RuntimeError('HTTP Error 503'), RuntimeError('connection reset'), {'format_id': '248'}])
        result = extract_download(ydl, URL, Path('job'), sleep=Mock())
        self.assertEqual(result['format_id'], '248')
        self.assertEqual(ydl.params['format'], '248')
        self.assertEqual(Path(ydl.params['outtmpl']['default']).name, 'recovery-2-download.%(ext)s')
        ydl.build_format_selector.assert_called_with('248')

    def test_retry_budget_is_finite(self):
        ydl = self.downloader([RuntimeError('timeout')] * 3)
        with self.assertRaisesRegex(RuntimeError, 'timeout'):
            extract_download(ydl, URL, Path('job'), sleep=Mock())
        self.assertEqual(ydl.extract_info.call_count, 3)

    def test_audio_selector_never_turns_into_video_fallback(self):
        ydl = self.downloader([RuntimeError('timeout')] * 2, 'bestaudio[protocol=https]/best[protocol=https]')
        with self.assertRaises(RuntimeError):extract_download(ydl, URL, Path('job'), sleep=Mock())
        self.assertEqual(ydl.extract_info.call_count, 2)
        self.assertEqual(ydl.params['format'], 'bestaudio[protocol=https]/best[protocol=https]')

    def test_denials_and_permanent_errors_stop_immediately(self):
        for message in ('HTTP Error 403: timeout', 'HTTP Error 401: timeout', 'HTTP Error 429', 'Sign in to confirm you\'re not a bot',
                        'Private video', 'Video unavailable', 'Requested format is not available',
                        'network_peer_denied', 'output_limit_exceeded', 'fragment 7 not found'):
            with self.subTest(message=message):
                ydl = self.downloader([RuntimeError(message)]); wait = Mock()
                with self.assertRaises(RuntimeError):extract_download(ydl, URL, Path('job'), sleep=wait)
                self.assertEqual(ydl.extract_info.call_count, 1); wait.assert_not_called()

    def test_fragment_loss_cannot_be_silently_accepted(self):
        import io
        from yt_dlp import YoutubeDL
        from yt_dlp.downloader.fragment import FragmentFD
        with YoutubeDL({'quiet': True}) as ydl:
            fd = FragmentFD(ydl, dict(TRANSPORT_OPTIONS))
            ctx = {'dest_stream': io.BytesIO()}
            fragments = [{'frag_index': 2, 'url': 'https://example.org/missing.ts'}]
            with patch.object(fd, '_download_fragment', return_value=False), \
                 patch.object(fd, '_read_fragment', return_value=None), \
                 patch.object(fd, '_finish_frag_download') as finish, \
                 patch.object(fd, 'report_skip_fragment') as skip, \
                 patch.object(fd, 'report_error', side_effect=RuntimeError('fragment missing')):
                with self.assertRaisesRegex(RuntimeError, 'fragment missing'):
                    fd.download_and_append_fragments(ctx, fragments, {})
                finish.assert_not_called(); skip.assert_not_called()
                self.assertTrue(ctx['dest_stream'].closed)

    def test_diagnostics_never_include_raw_url_or_credentials(self):
        from web.download_errors import cause
        for message, expected in [('HTTP Error 403: https://media/?token=secret', 'http_403'),
                                  ('Sign in to confirm you are not a bot', 'bot_challenge'),
                                  ('HTTP Error 503: secret', 'http_503'),
                                  ('arbitrary secret', 'unknown')]:
            self.assertEqual(cause(message), expected)

    def test_parent_logs_only_allowlisted_cause(self):
        import json, tempfile, threading
        from types import SimpleNamespace
        from web.download_api import action
        process = Mock(returncode=1, pid=123); process.poll.return_value = 1
        owner = SimpleNamespace(cancelled=threading.Event(), _start=Mock(return_value=process))
        for detail in ('http_403', 'https://secret/?token=private', ['invalid']):
            with tempfile.TemporaryDirectory() as root:
                folder = Path(root)
                (folder/'download-error.json').write_text(json.dumps(
                    {'category': 'youtube_public_access_blocked', 'cause': detail}))
                with patch('web.download_api.os.killpg', create=True), \
                     self.assertLogs('web.download_api', level='WARNING') as logs, \
                     self.assertRaisesRegex(ValueError, 'youtube_public_access_blocked'):
                    action({'folder': folder}, owner, URL, 'download', '137')
                output = ' '.join(logs.output)
                self.assertIn('cause=' + ('http_403' if detail == 'http_403' else 'unknown'), output)
                self.assertNotIn('secret', output); self.assertNotIn('private', output)


if __name__ == '__main__':unittest.main()
