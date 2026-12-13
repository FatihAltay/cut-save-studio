"""Failure reporting must never replace caller-owned diagnostic evidence."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('diagnostic_entry', ROOT / 'desktop_entry.py')
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

class DiagnosticFailureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def invoke(self, target, action=None, flag='--scs-source-check'):
        if action is None:
            def action():
                raise RuntimeError('synthetic diagnostic failure')
        with patch.object(sys, 'argv', ['application', flag, str(target)]), patch.object(entry, 'main', action):
            with self.assertRaises(SystemExit) as caught:
                entry.launch()
        self.assertEqual(caught.exception.code, 1)

    def test_fresh_failure_is_recorded(self):
        target = self.root / 'fresh'
        self.invoke(target)
        data = json.loads((target / 'failure.json').read_text())
        self.assertEqual(data['error_type'], 'RuntimeError')
        self.assertEqual(data['status'], 'FAIL')

    def test_scroll_assertion_exits_with_failure_evidence(self):
        target = self.root / 'scroll'
        def fail():
            raise AssertionError('synthetic scroll regression')
        self.invoke(target, fail, flag='--scs-scroll-check')
        data = json.loads((target / 'failure.json').read_text())
        self.assertEqual(data['status'], 'FAIL')
        self.assertEqual(data['error_type'], 'AssertionError')
        self.assertEqual(data['diagnostic'], '--scs-scroll-check')

    def test_existing_directory_is_unchanged(self):
        target = self.root / 'existing'
        target.mkdir()
        marker = target / 'failure.json'
        marker.write_bytes(b'caller owned evidence')
        self.invoke(target)
        self.assertEqual(marker.read_bytes(), b'caller owned evidence')
        self.assertEqual(list(target.iterdir()), [marker])

    def test_existing_empty_directory_is_unchanged(self):
        target = self.root / 'existing'
        target.mkdir()
        self.invoke(target)
        self.assertEqual(list(target.iterdir()), [])

    def test_failure_collision_is_never_replaced(self):
        target = self.root / 'created-during-diagnostic'
        def action():
            target.mkdir()
            (target / 'failure.json').write_bytes(b'first evidence')
            raise RuntimeError('later failure')
        self.invoke(target, action)
        self.assertEqual((target / 'failure.json').read_bytes(), b'first evidence')

    def test_concurrent_destination_rejection_is_unchanged(self):
        target = self.root / 'concurrent'
        def action():
            target.mkdir()
            raise FileExistsError('destination now exists')
        self.invoke(target, action)
        self.assertEqual(list(target.iterdir()), [])

    def test_runtime_sibling_is_never_replaced(self):
        target = self.root / 'runtime.json'
        sibling = target.with_suffix('.error.json')
        sibling.write_bytes(b'caller owned runtime evidence')
        self.invoke(target, flag='--scs-runtime-check')
        self.assertEqual(sibling.read_bytes(), b'caller owned runtime evidence')
        self.assertFalse(target.exists())

    def test_existing_runtime_output_is_unchanged_on_failure(self):
        target = self.root / 'runtime.json'
        target.write_bytes(b'previous runtime output')
        self.invoke(target, flag='--scs-runtime-check')
        self.assertEqual(target.read_bytes(), b'previous runtime output')
        self.assertFalse(target.with_suffix('.error.json').exists())

    def test_ordinary_ui_exception_is_unchanged(self):
        with patch.object(sys, 'argv', ['application']), patch.object(entry, 'main', side_effect=RuntimeError('UI')):
            with self.assertRaisesRegex(RuntimeError, 'UI'):
                entry.launch()

if __name__ == '__main__':
    unittest.main()
