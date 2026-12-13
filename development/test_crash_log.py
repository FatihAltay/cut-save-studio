"""D5: local crash records. Offline; temporary folders; nothing is uploaded."""
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import crash_log


class CrashLogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name) / 'crash'
        saved = (sys.excepthook, threading.excepthook)
        def restore():
            sys.excepthook, threading.excepthook = saved
            if crash_log._state['fatal']:
                import faulthandler
                faulthandler.disable()
                crash_log._state['fatal'].close()
            crash_log._state.update(folder=None, fatal=None, dialog_shown=False)
            import logging
            for handler in list(logging.getLogger().handlers):
                if getattr(handler, 'baseFilename', '').startswith(self.temp.name):
                    logging.getLogger().removeHandler(handler)
                    handler.close()
            self.temp.cleanup()
        self.addCleanup(restore)
        self.assertEqual(crash_log.install('test', self.folder), self.folder)

    def reports(self):
        return sorted(self.folder.glob('crash-*.txt'))

    def test_worker_thread_exception_is_recorded(self):
        quiet = threading.excepthook
        def boom():
            raise RuntimeError('worker exploded')
        with patch('sys.stderr', new=open(os.devnull, 'w')):
            thread = threading.Thread(target=boom)
            thread.start()
            thread.join()
        self.assertIs(threading.excepthook, quiet)
        [report] = self.reports()
        text = report.read_text(encoding='utf-8')
        self.assertIn('where: thread', text)
        self.assertIn('RuntimeError: worker exploded', text)
        self.assertIn('stays on this computer', text)

    def test_main_and_tk_callback_errors_are_recorded_without_dialog(self):
        try:
            raise ValueError('main failure')
        except ValueError:
            with patch('sys.stderr', new=open(os.devnull, 'w')):
                sys.excepthook(*sys.exc_info())
        root = SimpleNamespace()
        with patch.object(crash_log, '_ask_to_open') as ask:
            crash_log.attach_tk(root, dialog=False)
            try:
                raise KeyError('callback failure')
            except KeyError:
                root.report_callback_exception(*sys.exc_info())
            ask.assert_not_called()
        texts = [p.read_text(encoding='utf-8') for p in self.reports()]
        self.assertTrue(any('where: main' in t and 'main failure' in t for t in texts))
        self.assertTrue(any('where: ui' in t and 'callback failure' in t for t in texts))

    def test_dialog_is_offered_once_per_session(self):
        root = SimpleNamespace()
        with patch.dict(os.environ, {'SCS_CRASH_DIALOG': '1'}), \
             patch.object(crash_log, '_ask_to_open', wraps=crash_log._ask_to_open) as ask, \
             patch('tkinter.messagebox.askyesno', return_value=False) as question:
            crash_log.attach_tk(root, dialog=True)
            for _ in range(3):
                try:
                    raise OSError('again')
                except OSError:
                    root.report_callback_exception(*sys.exc_info())
        self.assertEqual(ask.call_count, 3)
        self.assertEqual(question.call_count, 1)

    def test_old_reports_are_pruned(self):
        for index in range(crash_log.KEEP_REPORTS + 5):
            path = self.folder / f'crash-2000010{index:02d}-1-old.txt'
            path.write_text('x', encoding='utf-8')
            os.utime(path, (1000 + index, 1000 + index))
        try:
            raise RuntimeError('newest')
        except RuntimeError:
            crash_log.write_report('main', *sys.exc_info())
        reports = self.reports()
        self.assertEqual(len(reports), crash_log.KEEP_REPORTS)
        self.assertTrue(any('newest' in p.read_text(encoding='utf-8') for p in reports))

    def test_hard_crash_is_written_by_faulthandler(self):
        folder = Path(self.temp.name) / 'hard'
        code = ('import sys;sys.path.insert(0,sys.argv[1]);import crash_log,faulthandler;'
                'crash_log.install("hard",sys.argv[2]);faulthandler._sigsegv()')
        result = subprocess.run([sys.executable, '-c', code, str(ROOT), str(folder)],
                                capture_output=True, timeout=60)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Fatal Python error', (folder / 'fatal.log').read_text(encoding='utf-8', errors='replace'))


if __name__ == '__main__':
    unittest.main()
