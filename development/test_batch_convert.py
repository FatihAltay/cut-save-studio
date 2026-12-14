"""batch_convert plan rules (offline; fake inspected sources, no ffmpeg)."""
import sys, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from desktop_conversion_filter import Source, VIDEO, AUDIO, EXTRACT, IMAGE
from batch_convert import Item, Plan, kind_of, category_for, formats_by_kind

PHOTO_T = {'photo': ['PNG', 'JPG / JPEG', 'GIF (tek kare)']}
VIDEO_T = {'video': ['MP4 (Evrensel)', 'WebM'], 'audio': ['MP3', 'WAV']}
AUDIO_T = {'audio': ['MP3', 'FLAC']}


def item(name, categories, targets):
    i = Item(name, Source(name, categories, (1, 1), targets)); i.kind = kind_of(i.source); return i


class Rules(unittest.TestCase):
    def setUp(self):
        self.p1 = item('a.jpg', (IMAGE,), PHOTO_T); self.p2 = item('b.jpg', (IMAGE,), PHOTO_T)
        self.p3 = item('c.png', (IMAGE,), PHOTO_T)
        self.v = item('v.mp4', (VIDEO, EXTRACT), VIDEO_T); self.a = item('s.wav', (AUDIO,), AUDIO_T)
        self.items = [self.p1, self.p2, self.p3, self.v, self.a]
        self.plan = Plan()

    def jobs(self):
        jobs, unsupported = self.plan.jobs(self.items)
        return [(i.path, c, f) for i, c, f in jobs], [(i.path, f) for i, c, f in unsupported]

    def test_kinds(self):
        self.assertEqual([i.kind for i in self.items], ['photo', 'photo', 'photo', 'video', 'audio'])

    def test_rule_per_kind(self):
        self.plan.set_rule('photo', 'GIF (tek kare)'); self.plan.set_rule('video', 'MP4 (Evrensel)'); self.plan.set_rule('audio', 'MP3')
        jobs, _ = self.jobs()
        self.assertEqual(jobs, [('a.jpg', IMAGE, 'GIF (tek kare)'), ('b.jpg', IMAGE, 'GIF (tek kare)'), ('c.png', IMAGE, 'GIF (tek kare)'),
                                ('v.mp4', VIDEO, 'MP4 (Evrensel)'), ('s.wav', AUDIO, 'MP3')])

    def test_all_photos_gif_except_some(self):
        self.plan.set_rule('photo', 'GIF (tek kare)'); self.plan.override(['b.jpg'], 'skip')
        self.assertEqual([j[0] for j in self.jobs()[0]], ['a.jpg', 'c.png'])

    def test_all_photos_gif_some_also_jpeg(self):
        self.plan.set_rule('photo', 'GIF (tek kare)'); self.plan.override(['c.png'], 'add', ['JPG / JPEG'])
        self.assertIn(('c.png', IMAGE, 'GIF (tek kare)'), self.jobs()[0])
        self.assertIn(('c.png', IMAGE, 'JPG / JPEG'), self.jobs()[0])
        self.assertEqual(len(self.jobs()[0]), 4)

    def test_some_photos_instead_jpeg(self):
        self.plan.set_rule('photo', 'GIF (tek kare)'); self.plan.override(['a.jpg'], 'only', ['JPG / JPEG'])
        self.assertIn(('a.jpg', IMAGE, 'JPG / JPEG'), self.jobs()[0])
        self.assertNotIn(('a.jpg', IMAGE, 'GIF (tek kare)'), self.jobs()[0])

    def test_add_accumulates_and_reset(self):
        self.plan.set_rule('photo', 'PNG')
        self.plan.override(['a.jpg'], 'add', ['JPG / JPEG']); self.plan.override(['a.jpg'], 'add', ['GIF (tek kare)'])
        self.assertEqual(self.plan.formats_for(self.p1), ['PNG', 'JPG / JPEG', 'GIF (tek kare)'])
        self.plan.reset(['a.jpg']); self.assertEqual(self.plan.formats_for(self.p1), ['PNG'])

    def test_video_to_audio_is_extraction(self):
        self.plan.set_rule('video', 'MP3')
        self.assertEqual(self.jobs()[0], [('v.mp4', EXTRACT, 'MP3')])

    def test_unsupported_target_reported(self):
        self.plan.override(['s.wav'], 'only', ['GIF (tek kare)'])
        jobs, unsupported = self.jobs()
        self.assertEqual(jobs, []); self.assertEqual(unsupported, [('s.wav', 'GIF (tek kare)')])

    def test_no_rule_no_jobs_and_uninspected_skipped(self):
        self.items.append(Item('pending.mp4'))
        self.assertEqual(self.jobs(), ([], []))

    def test_offered_formats(self):
        offered = formats_by_kind(self.items)
        self.assertEqual(offered['photo'], PHOTO_T['photo'])
        self.assertEqual(offered['video'], VIDEO_T['video'] + VIDEO_T['audio'])
        self.assertEqual(category_for(self.v.source, 'video', 'WAV'), EXTRACT)

    def test_output_folders(self):
        import os
        base = os.path.join('C:', 'out')
        self.assertEqual(self.plan.folder_for(self.p1, 'PNG', base), base)
        self.plan.set_folder('photo', os.path.join('C:', 'photos'))
        self.assertEqual(self.plan.folder_for(self.p1, 'PNG', base), os.path.join('C:', 'photos'))
        self.assertEqual(self.plan.folder_for(self.v, 'MP4 (Evrensel)', base), base)
        self.plan.set_path_folder(['a.jpg'], os.path.join('C:', 'special'))
        self.assertEqual(self.plan.folder_for(self.p1, 'PNG', base), os.path.join('C:', 'special'))
        self.plan.split_by_format = True
        self.assertEqual(self.plan.folder_for(self.p2, 'JPG / JPEG', base), os.path.join('C:', 'photos', 'JPG'))
        self.assertEqual(self.plan.folder_for(self.v, 'MP4 (Evrensel)', base), os.path.join(base, 'MP4'))
        self.plan.reset(['a.jpg'])
        self.assertEqual(self.plan.folder_for(self.p1, 'PNG', base), os.path.join('C:', 'photos', 'PNG'))
        self.plan.set_folder('photo', None)
        self.assertEqual(self.plan.folder_for(self.p1, 'PNG', base), os.path.join(base, 'PNG'))

    def test_folder_names(self):
        from batch_convert import safe_folder_name
        self.assertEqual([safe_folder_name(f) for f in ('MP4 (Evrensel)', 'JPG / JPEG', 'Apple ProRes 422 HQ', 'MPEG-TS (.ts)', '???')],
                         ['MP4', 'JPG', 'Apple-ProRes-422-HQ', 'MPEG-TS', 'Cikti'])

    def test_invalid_inputs(self):
        for call in (lambda: self.plan.set_rule('doc', 'PNG'), lambda: self.plan.override(['a.jpg'], 'move'),
                     lambda: self.plan.override(['a.jpg'], 'only', [])):
            with self.assertRaises(ValueError):
                call()


if __name__ == '__main__':
    result = unittest.main(exit=False, verbosity=2).result
    print('BATCH_CONVERT_PASS' if result.wasSuccessful() else 'BATCH_CONVERT_FAIL', result.testsRun)
    sys.exit(0 if result.wasSuccessful() else 1)
