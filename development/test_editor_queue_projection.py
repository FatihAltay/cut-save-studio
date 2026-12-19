"""Bounded native queue regressions; only synthetic files in an owned temp tree."""
import json
import sys
import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edit_models import EditSource, EditClip, EditOutput, EditPlan
from edit_engine import RenderCancelled
from local_edit_queue import LocalEditQueue


class Tests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='editor-queue-projection-')
        self.root = Path(self.temporary.name)
        self.addCleanup(self.temporary.cleanup)
        for name in ('unused', 'used'):
            (self.root / name).write_bytes(name.encode())
        self.unused = EditSource('unused', str(self.root / 'unused'), (0., .5), 1., 641, 359, False)
        self.used = EditSource('used', str(self.root / 'used'), (0., .25, .5), 1., 320, 180, True)
        self.plan = EditPlan((self.unused, self.used), (EditClip('used', 1, 3, 'caption'),), EditOutput())
        self.queue = LocalEditQueue(self.root / 'queue')

    def saved(self, plan=None):
        jid = self.queue.add(plan or self.plan, self.root)
        return jid, json.loads((self.queue.root / (jid + '.json')).read_text())

    def test_omit_unused_source_and_keep_implicit_even_canvas_and_original_plan(self):
        jid, row = self.saved()
        self.assertEqual([s['id'] for s in row['plan']['sources']], ['used'])
        self.assertEqual(set(row['hashes']), {'used'})
        self.assertEqual((row['plan']['output']['width'], row['plan']['output']['height']), (642, 360))
        self.assertEqual(row['plan']['clips'][0], {
            'source_id': 'used', 'start_frame': 1, 'end_frame': 3,
            'text': 'caption', 'audio_muted': False, 'link_id': '', 'audio_settings': None,
        })
        self.assertEqual(self.plan.sources, (self.unused, self.used))
        self.assertIsNone(self.plan.output.width)
        captured = []
        renderer = type('Renderer', (), {'cancelled': threading.Event(), 'render': lambda _, p, *a: captured.append(p) or {'path': self.root / 'synthetic-result'}})()
        (self.root / 'unused').write_bytes(b'Changed unused library source')
        self.queue.run(jid, renderer, lambda _: None)
        self.assertEqual(captured[0].duration(), self.plan.duration())
        self.assertEqual(captured[0].clips, self.plan.clips)

    def test_clip_audio_settings_survive_the_queue(self):
        from edit_models import AudioSettings
        clip = replace(self.plan.clips[0], audio_settings=AudioSettings())
        jid, row = self.saved(replace(self.plan, clips=(clip,)))
        self.assertIsInstance(row['plan']['clips'][0]['audio_settings'], dict)
        captured = []
        renderer = type('Renderer', (), {'cancelled': threading.Event(), 'render': lambda _, p, *a: captured.append(p) or {'path': self.root / 'synthetic-result'}})()
        self.queue.run(jid, renderer, lambda _: None)
        self.assertEqual(captured[0].clips, (clip,))

    def test_explicit_canvas_and_first_used_source_defaults_are_preserved(self):
        _, row = self.saved(replace(self.plan, output=replace(self.plan.output, width=800, height=600)))
        self.assertEqual((row['plan']['output']['width'], row['plan']['output']['height']), (800, 600))
        _, row = self.saved(replace(self.plan, sources=(self.used, self.unused)))
        self.assertIsNone(row['plan']['output']['width'])
        self.assertIsNone(row['plan']['output']['height'])

    def test_link_and_mute_survive_recovery_and_legacy_clips_keep_defaults(self):
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                clip = replace(self.plan.clips[0], audio_muted=True, link_id='linked-group')
                jid, row = self.saved(replace(self.plan, clips=(clip,)))
                self.assertTrue(row['plan']['clips'][0]['audio_muted'])
                self.assertEqual(row['plan']['clips'][0]['link_id'], 'linked-group')
                if legacy:
                    row['plan']['clips'][0].pop('audio_muted')
                    row['plan']['clips'][0].pop('link_id')
                    self.queue.save(row)
                captured = []
                renderer = type('Renderer', (), {
                    'cancelled': threading.Event(),
                    'render': lambda _, plan, *args: captured.append(plan) or {
                        'path': self.root / 'synthetic-result',
                    },
                })()
                self.queue.run(jid, renderer, lambda _: None)
                expected = self.plan.clips[0] if legacy else clip
                self.assertEqual(captured[0].clips, (expected,))

    def test_large_unused_pts_does_not_enter_checkpoint(self):
        large = replace(self.unused, pts=tuple(i / 60 for i in range(1_200_000)), end_pts=20_000.)
        jid, row = self.saved(replace(self.plan, sources=(large, self.used)))
        self.assertLess((self.queue.root / (jid + '.json')).stat().st_size, 4096)
        self.assertEqual(len(row['plan']['sources'][0]['pts']), 3)

    def test_referenced_source_change_and_cancel_still_stop_recovery(self):
        jid, _ = self.saved()
        (self.root / 'used').write_bytes(b'changed')
        renderer = type('Renderer', (), {'cancelled': threading.Event(), 'render': lambda *_: self.fail('should not render')})()
        with self.assertRaisesRegex(ValueError, 'queue_source_changed'):
            self.queue.run(jid, renderer, lambda _: None)
        jid, _ = self.saved()
        renderer.cancelled.set()
        with self.assertRaises(RenderCancelled):
            self.queue.run(jid, renderer, lambda _: None)
        self.assertEqual(json.loads((self.queue.root / (jid + '.json')).read_text())['state'], 'interrupted')

    def test_duplicate_and_missing_source_are_not_masked(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate source'):
            self.saved(replace(self.plan, sources=(self.unused, self.unused, self.used)))
        with self.assertRaisesRegex(ValueError, 'Unknown source'):
            self.saved(replace(self.plan, sources=(self.unused,)))


if __name__ == '__main__':
    unittest.main()
