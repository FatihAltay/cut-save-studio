"""Portable handoff security, exact round-trip and synthetic native render demo."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PIL import Image
from portable_project import FORMAT, VERSION, digest, dumps, loads, relink, relink_near_selection, source_references, verify_bindings
from native_project_render import PortableRenderer, build_edit_plan, index_source, render_manifest, validate_photo_source
from runtime_paths import media_engine


class PortableProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='portable-project-demo-')
        cls.root = Path(cls.temporary.name).resolve()
        cls.output = cls.root / 'output'
        cls.output.mkdir()
        cls.video = cls.root / 'a' / 'same.mp4'
        cls.other = cls.root / 'b' / 'same.mp4'
        for path, color in [(cls.video, 'blue'), (cls.other, 'red')]:
            path.parent.mkdir()
            subprocess.run([media_engine('ffmpeg'), '-v', 'error', '-f', 'lavfi', '-i', f'color={color}:s=128x72:r=30:d=3', '-c:v', 'libx264', '-threads', '1', '-pix_fmt', 'yuv420p', str(path)], check=True, capture_output=True, timeout=30)
        cls.music = cls.root / 'music.wav'
        subprocess.run([media_engine('ffmpeg'), '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000:duration=4', '-c:a', 'pcm_s16le', str(cls.music)], check=True, capture_output=True, timeout=30)
        cls.photo = cls.root / 'photo.png'
        cls.logo = cls.root / 'logo.png'
        Image.new('RGB', (128, 72), 'green').save(cls.photo)
        Image.new('RGBA', (16, 16), (255, 255, 0, 128)).save(cls.logo)
        cls.source = index_source(cls.video, PortableRenderer(), cls.root)
        cls.second = index_source(cls.other, PortableRenderer(), cls.root)
        cls.sid, cls.other_id, cls.photo_id = 'a' * 32, 'b' * 32, 'c' * 32
        cls.recipe = {'kind': 'video', 'format': 'MP4', 'video_codec': 'H.264', 'audio_codec': 'AAC', 'audio_bitrate': 128, 'bitrate_kbps': 600, 'compression': 'none', 'resize': None, 'quality': 95, 'lossless': True, 'alpha': 'required', 'photo_max_edge': None, 'strip_personal_metadata': False}

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def file_ref(self, path):
        size, sha256 = digest(path)
        return {'name': path.name, 'size': size, 'sha256': sha256}

    def source_ref(self, path, source, sid):
        ref = self.file_ref(path)
        return {**ref, 'id': sid, 'modified': 0, 'fingerprint': ref['sha256'], 'relativePath': '', 'pts': list(source.pts), 'end': source.end_pts}

    def edit(self):
        sources = [self.source_ref(self.video, self.source, self.sid), self.source_ref(self.other, self.second, self.other_id)]
        return {'format': FORMAT, 'version': VERSION, 'operation': 'edit', 'media': 'relink-originals', 'name': 'Exact cut demo', 'source_properties': {self.sid: {'width': 128, 'height': 72, 'has_audio': False}}, 'project': {'schema': 1, 'id': 'd' * 32, 'name': 'Exact cut demo', 'created': '2026-10-11T00:00:00Z', 'updated': '2026-10-11T00:00:00Z', 'revision': 7, 'sources': sources, 'clips': [{'id': 'clip-second', 'source_id': self.other_id, 'start_frame': 30, 'end_frame': 60, 'text': 'First cut'}, {'id': 'clip-first', 'source_id': self.sid, 'start_frame': 0, 'end_frame': 30, 'text': 'Second cut'}], 'settings': {'container': 'MP4', 'video_codec': 'H.264', 'audio_codec': 'AAC', 'audio_bitrate': 128, 'bitrate_kbps': 600, 'compression': 'none', 'width': 128, 'height': 72}}}

    def conversion(self, kind='video'):
        paths = {'video': self.video, 'audio': self.music, 'photo': self.photo}
        recipe = {**self.recipe, 'kind': kind, 'format': {'video': 'MP4', 'audio': 'MP3', 'photo': 'WEBP'}[kind]}
        return {'format': FORMAT, 'version': VERSION, 'operation': 'convert', 'media': 'relink-originals', 'name': 'Conversion', 'settings': recipe, 'items': [{**self.file_ref(paths[kind]), 'id': self.sid, 'source_properties': {}, 'settings': dict(recipe)}]}

    def test_exact_roundtrip_and_duplicate_names(self):
        manifest = self.edit()
        restored = loads(dumps(manifest))
        self.assertEqual(restored, manifest)
        bindings, missing = relink(restored, [self.other, self.video])
        self.assertEqual(missing, [])
        self.assertEqual(Path(bindings['source:' + self.sid]), self.video)
        self.assertEqual(Path(bindings['source:' + self.other_id]), self.other)
        verify_bindings(restored, bindings)

    def test_missing_and_changed_source_requires_relink(self):
        manifest = self.edit()
        bindings, missing = relink(manifest, [self.video])
        self.assertEqual(missing, ['source:' + self.other_id])
        with self.assertRaisesRegex(ValueError, 'relink_required'):
            verify_bindings(manifest, bindings)
        changed = self.root / 'changed.mp4'
        changed.write_bytes(self.video.read_bytes())
        bindings, _ = relink(manifest, [changed, self.other])
        before = changed.stat()
        data = bytearray(changed.read_bytes())
        data[-1] ^= 1
        changed.write_bytes(data)
        os.utime(changed, ns=(before.st_atime_ns, before.st_mtime_ns))
        with self.assertRaisesRegex(ValueError, 'source_changed'):
            verify_bindings(manifest, bindings)

    def test_one_file_resolves_siblings_renamed_files_and_keeps_edits(self):
        manifest = self.edit()
        before = copy.deepcopy(manifest)
        with tempfile.TemporaryDirectory(dir=self.root) as temporary:
            folder = Path(temporary)
            first = folder / 'renamed-first.mp4'
            second = folder / 'renamed-second.mp4'
            first.write_bytes(self.video.read_bytes())
            second.write_bytes(self.other.read_bytes())
            bindings, missing = relink_near_selection(manifest, [first])
            self.assertFalse(missing)
            self.assertEqual(Path(bindings['source:' + self.sid]), first)
            self.assertEqual(Path(bindings['source:' + self.other_id]), second)
            self.assertEqual(manifest, before)

    def test_same_name_wrong_content_and_nested_file_do_not_bind(self):
        manifest = self.edit()
        with tempfile.TemporaryDirectory(dir=self.root) as temporary:
            folder = Path(temporary)
            selected = folder / 'same.mp4'
            selected.write_bytes(self.video.read_bytes())
            wrong = folder / 'other.mp4'
            data = bytearray(self.other.read_bytes())
            data[-1] ^= 1
            wrong.write_bytes(data)
            nested = folder / 'nested'
            nested.mkdir()
            (nested / 'same.mp4').write_bytes(self.other.read_bytes())
            bindings, missing = relink_near_selection(manifest, [selected])
            self.assertEqual(list(bindings), ['source:' + self.sid])
            self.assertEqual(missing, ['source:' + self.other_id])

    def test_folder_relink_preserves_layers_audio_and_per_file_conversion(self):
        manifest = self.edit()
        manifest['project']['layers'] = {'source_gain_db': -8., 'visual': {'asset': {**self.file_ref(self.logo), 'kind': 'photo', 'duration': 0.}, 'start': .5, 'duration': 1., 'source_start': 0., 'x': .5, 'y': .1, 'width': .3, 'height': .3}, 'music': {'asset': {**self.file_ref(self.music), 'kind': 'audio', 'duration': 4.}, 'start': 0., 'duration': 2., 'source_start': .5, 'gain_db': -12., 'fade_in': .2, 'fade_out': .3}}
        conversion = self.conversion()
        conversion['items'].append({**self.file_ref(self.other), 'id': self.other_id, 'source_properties': {}, 'settings': {**self.recipe, 'bitrate_kbps': 1900, 'resize': {'width': 64, 'height': 36, 'mode': 'crop'}}})
        before, recipes = copy.deepcopy(manifest), copy.deepcopy(conversion)
        with tempfile.TemporaryDirectory(dir=self.root) as temporary:
            folder = Path(temporary)
            selected = folder / 'new-first.mp4'
            for source, name in [(self.video, selected.name), (self.other, 'new-second.mp4'), (self.music, 'new-music.wav'), (self.logo, 'new-logo.png')]:
                (folder / name).write_bytes(source.read_bytes())
            bindings, missing = relink_near_selection(manifest, [selected])
            self.assertFalse(missing)
            self.assertEqual(set(bindings), {'source:' + self.sid, 'source:' + self.other_id, 'layer:visual', 'layer:music'})
            converted, missing = relink_near_selection(conversion, [selected])
            self.assertFalse(missing)
            self.assertEqual(len(converted), 2)
        self.assertEqual(manifest, before)
        self.assertEqual(conversion, recipes)

    def test_relink_cancel_preserves_existing_bindings_and_settings(self):
        from edit_engine import RenderCancelled
        manifest = self.edit()
        bindings, _ = relink(manifest, [self.video])
        saved_manifest, saved_bindings = copy.deepcopy(manifest), dict(bindings)
        cancelled = threading.Event()
        cancelled.set()
        with self.assertRaises(RenderCancelled):
            relink_near_selection(manifest, [self.other], cancelled, previous_bindings=bindings)
        self.assertEqual(bindings, saved_bindings)
        self.assertEqual(manifest, saved_manifest)
        combined, missing = relink_near_selection(manifest, [self.other], previous_bindings=bindings)
        self.assertFalse(missing)
        self.assertEqual(len(combined), 2)

    def test_folder_scan_skips_symlinks_and_preserves_missing_name(self):
        manifest = self.edit()
        manifest['project']['sources'][1]['name'] = ''
        self.assertEqual(loads(dumps(manifest))['project']['sources'][1]['name'], '')
        with tempfile.TemporaryDirectory(dir=self.root) as temporary:
            folder = Path(temporary)
            first = folder / 'first.mp4'
            first.write_bytes(self.video.read_bytes())
            link = folder / 'other.mp4'
            try:
                link.symlink_to(self.other)
            except OSError:
                self.skipTest('OS cannot create fixture symlink')
            bindings, missing = relink_near_selection(manifest, [first])
            self.assertEqual(missing, ['source:' + self.other_id])
            with self.assertRaisesRegex(ValueError, 'symlink_selection'):
                relink_near_selection(manifest, [link])

    def test_identical_media_can_back_two_distinct_source_ids(self):
        manifest = self.edit()
        duplicate = copy.deepcopy(manifest['project']['sources'][0])
        duplicate['id'] = self.other_id
        manifest['project']['sources'][1] = duplicate
        bindings, missing = relink_near_selection(manifest, [self.video])
        self.assertFalse(missing)
        self.assertEqual(bindings['source:' + self.sid], bindings['source:' + self.other_id])

    def test_malformed_schema_paths_commands_credentials_rejected(self):
        manifest = self.edit()
        mutations = []
        for key, value in [('version', 2), ('version', True), ('format', 'zip'), ('media', 'https://private.invalid'), ('command', 'rm -rf /'), ('token', 'secret'), ('output_path', '/private')]:
            value_manifest = copy.deepcopy(manifest)
            value_manifest[key] = value
            mutations.append(value_manifest)
        value_manifest = copy.deepcopy(manifest)
        value_manifest['project']['sources'][0]['relativePath'] = '../../private'
        mutations.append(value_manifest)
        value_manifest = copy.deepcopy(manifest)
        value_manifest['project']['sources'][0]['name'] = '../../private'
        mutations.append(value_manifest)
        value_manifest = copy.deepcopy(manifest)
        value_manifest['project']['settings']['command'] = ['ffmpeg', '-i', 'http://private']
        mutations.append(value_manifest)
        value_manifest = self.conversion()
        value_manifest['items'][0]['settings']['upload_id'] = 'a' * 32
        mutations.append(value_manifest)
        for candidate in mutations:
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                loads(json.dumps(candidate))
        with self.assertRaisesRegex(ValueError, 'duplicate_json_key'):
            loads('{"version":1,"version":2}')
        with self.assertRaises(ValueError):
            loads('{"x":NaN}')
        with self.assertRaisesRegex(ValueError, 'metadata_too_large'):
            loads(' ' * (16 * 1024**2 + 1))

    def test_saved_frame_mismatch_is_rejected_without_silent_retiming(self):
        manifest = self.edit()
        manifest['project']['sources'][0]['pts'][1] += .01
        bindings, _ = relink(manifest, [self.video, self.other])
        with tempfile.TemporaryDirectory(dir=self.root) as scratch, self.assertRaisesRegex(ValueError, 'frame_index_mismatch'):
            build_edit_plan(manifest, bindings, PortableRenderer(), scratch)

    def test_web_normalized_pts_relinks_nonzero_start_without_changing_native_timing(self):
        offset = self.root / 'offset-source.mp4'
        subprocess.run([media_engine('ffmpeg'), '-v', 'error', '-i', str(self.video), '-c', 'copy',
                        '-output_ts_offset', '5', str(offset)], check=True, capture_output=True, timeout=30)
        model = index_source(offset, PortableRenderer(), self.root)
        self.assertGreater(model.pts[0], 4.9)
        manifest = self.edit()
        saved = self.source_ref(offset, model, self.sid)
        saved['pts'] = [value - model.pts[0] for value in model.pts]
        saved['end'] = model.end_pts - model.pts[0]
        manifest['project']['sources'][0] = saved
        bindings, missing = relink(manifest, [offset, self.other])
        self.assertFalse(missing)
        with tempfile.TemporaryDirectory(dir=self.root) as scratch:
            plan = build_edit_plan(manifest, bindings, PortableRenderer(), scratch)
        self.assertEqual(plan.source(self.sid).pts, model.pts)
        self.assertEqual(plan.source(self.sid).end_pts, model.end_pts)
        self.assertAlmostEqual(plan.duration(), 2.)

    def test_real_rough_photo_caption_layer_music_render(self):
        from web.photo_sequence import photo_source
        manifest = self.edit()
        manifest['project']['settings'].update(container='MKV', video_codec='FFV1', audio_codec='FLAC')
        with tempfile.TemporaryDirectory(dir=self.root) as scratch:
            photo_source_model, _ = photo_source({'path': self.photo, 'folder': Path(scratch)}, 1., PortableRenderer())
        source = self.source_ref(self.photo, photo_source_model, self.photo_id)
        source['photo_seconds'] = 1.
        manifest['project']['sources'].append(source)
        manifest['project']['clips'].append({'id': 'photo', 'source_id': self.photo_id, 'start_frame': 0, 'end_frame': 30, 'text': 'Photo'})
        manifest['project']['layers'] = {'source_gain_db': -3., 'visual': {'asset': {**self.file_ref(self.logo), 'kind': 'photo', 'duration': 0.}, 'start': .5, 'duration': 2., 'source_start': 0., 'x': .5, 'y': .1, 'width': .3, 'height': .3}, 'music': {'asset': {**self.file_ref(self.music), 'kind': 'audio', 'duration': 4.}, 'start': 0., 'duration': 3., 'source_start': .5, 'gain_db': -12., 'fade_in': .2, 'fade_out': .3}}
        restored = loads(dumps(manifest))
        self.assertEqual(restored, manifest)
        bindings, missing = relink(restored, [self.video, self.other, self.photo, self.logo, self.music])
        self.assertFalse(missing)
        with tempfile.TemporaryDirectory(dir=self.root) as scratch:
            plan = build_edit_plan(restored, bindings, PortableRenderer(), scratch)
            self.assertEqual([clip.text for clip in plan.clips], ['First cut', 'Second cut', 'Photo'])
            self.assertEqual([clip.source_id for clip in plan.clips], [self.other_id, self.sid, self.photo_id])
            self.assertEqual(plan.output.video_bitrate, 600)
            self.assertEqual(plan.layers.music.source_start, .5)
            self.assertEqual(plan.layers.visual.x, .5)
            self.assertAlmostEqual(plan.duration(), 3.)
        reports = render_manifest(restored, bindings, self.output)
        self.assertEqual(reports[0]['decode_exit'], 0)
        self.assertEqual(reports[0]['probe']['streams'][0]['codec_name'], 'ffv1')
        self.assertAlmostEqual(float(reports[0]['probe']['format']['duration']), 3., delta=.15)
        self.assertTrue(Path(reports[0]['path']).is_file())
        self.assertEqual(Path(reports[0]['path']).parent, self.output)

    def test_per_file_settings_roundtrip_and_video_target_render(self):
        manifest = self.conversion()
        manifest['items'][0]['settings'].update(compression='target', target_mb=.12, resize={'width': 64, 'height': 36, 'mode': 'stretch'})
        second = {**self.file_ref(self.other), 'id': self.other_id, 'source_properties': {}, 'settings': {**self.recipe, 'bitrate_kbps': 900}}
        manifest['items'].append(second)
        restored = loads(dumps(manifest))
        self.assertEqual(restored['items'][0]['settings']['target_mb'], .12)
        self.assertEqual(restored['items'][1]['settings']['bitrate_kbps'], 900)
        bindings, missing = relink(restored, [self.video, self.other])
        self.assertFalse(missing)
        reports = render_manifest(restored, bindings, self.output)
        self.assertEqual(len(reports), 2)
        self.assertEqual(reports[0]['probe']['streams'][0]['width'], 64)
        self.assertEqual(reports[0]['probe']['streams'][0]['height'], 36)
        self.assertEqual(reports[1]['plan']['output']['video_bitrate'], 900)
        self.assertTrue(all(report['decode_exit'] == 0 for report in reports))

    def test_real_audio_conversion_keeps_requested_bitrate(self):
        manifest = self.conversion('audio')
        manifest['items'][0]['settings']['audio_bitrate'] = 96
        bindings, missing = relink(manifest, [self.music])
        self.assertFalse(missing)
        reports = render_manifest(manifest, bindings, self.output)
        data = json.loads(subprocess.run([media_engine('ffprobe'), '-v', 'error', '-show_streams', '-of', 'json', reports[0]['path']], check=True, capture_output=True).stdout)
        self.assertEqual(data['streams'][0]['codec_name'], 'mp3')
        self.assertEqual(int(data['streams'][0]['bit_rate']), 96000)

    def test_real_photo_conversion_keeps_resize_lossless_alpha(self):
        manifest = self.conversion('photo')
        manifest['items'][0]['settings'].update(resize={'width': 64, 'height': 36, 'mode': 'stretch'}, strip_personal_metadata=True, lossless=True)
        bindings, _ = relink(manifest, [self.photo])
        reports = render_manifest(manifest, bindings, self.output)
        with Image.open(reports[0]['path']) as image:
            self.assertEqual(image.size, (64, 36))
            self.assertEqual(image.format, 'WEBP')

    def test_photo_import_rejects_oversized_decoded_image(self):
        path = self.root / 'oversized.png'
        Image.new('RGB', (2800, 3000), 'white').save(path)
        with self.assertRaisesRegex(ValueError, 'photo_dimensions_or_animation'):
            validate_photo_source(path)

    def test_photo_import_rejects_animation(self):
        path = self.root / 'animated.png'
        Image.new('RGB', (16, 16), 'red').save(path, save_all=True,
                                             append_images=[Image.new('RGB', (16, 16), 'blue')], duration=100, loop=0)
        with self.assertRaisesRegex(ValueError, 'photo_dimensions_or_animation'):
            validate_photo_source(path)

    def test_photo_import_rejects_malformed_bytes(self):
        path = self.root / 'malformed.png'
        path.write_bytes(b'not a valid image')
        with self.assertRaises(OSError):
            validate_photo_source(path)

    def test_output_requires_explicit_existing_directory(self):
        manifest = self.edit()
        bindings, _ = relink(manifest, [self.video, self.other])
        with self.assertRaisesRegex(ValueError, 'output_folder_required'):
            render_manifest(manifest, bindings, '')
        with self.assertRaises(FileNotFoundError):
            render_manifest(manifest, bindings, self.root / 'not-selected')
        with self.assertRaisesRegex(ValueError, 'output_folder_required'):
            render_manifest(manifest, bindings, self.video)
        self.assertTrue(self.video.is_file())


if __name__ == '__main__':
    unittest.main(verbosity=2)
