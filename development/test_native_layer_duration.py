"""Long-layer policy regression; tiny media, no GUI/server or network."""
import json
import math
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PIL import Image
from pydantic import ValidationError
from edit_engine import EditRenderer, RenderCancelled, render_command
from edit_layers import Layers, MusicLayer
from edit_models import EditClip, EditOutput, EditPlan, EditSource
from local_edit_queue import LocalEditQueue
from native_layer_media import NativeLayerSpec, prepare, video_boundaries
from native_render_capacity import DISK_HEADROOM, check_output_capacity
from runtime_paths import media_engine
from web.editor_layers import LayerSpec, metadata, resolve
from web.compression import WebRenderer


class NativeLayerDurationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='native-layer-duration-')
        cls.root = Path(cls.temp.name)
        cls.ff = media_engine('ffmpeg')
        for name, seconds, color in [('base', 61, 'blue'), ('overlay', 301, 'green')]:
            cls.command([cls.ff, '-v', 'error', '-f', 'lavfi', '-i',
                         f'color={color}:s=128x72:r=1:d={seconds}', '-c:v', 'libx264',
                         '-threads', '1', '-pix_fmt', 'yuv420p', str(cls.root / (name + '.mp4'))])
        cls.command([cls.ff, '-v', 'error', '-f', 'lavfi', '-i',
                     'anullsrc=r=8000:cl=mono', '-t', '601', '-c:a', 'flac', str(cls.root / 'music.flac')])
        Image.new('RGBA', (16, 16), (0, 255, 0, 255)).save(cls.root / 'logo.png')
        cls.source = EditSource('base', str(cls.root / 'base.mp4'), tuple(float(i) for i in range(61)),
                               61., 128, 72, False, 'h264', '1/1')
        cls.plan = EditPlan((cls.source,), (EditClip('base', 0, 61),),
                           EditOutput(video_bitrate=100, audio_bitrate=48))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    @staticmethod
    def command(args):
        return subprocess.run(args, check=True, capture_output=True, timeout=45).stdout

    def folder(self, name):
        folder = self.root / self._testMethodName / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def test_native_and_web_schemas_allow_long_finite_timing(self):
        values = {'upload_id': '0' * 32, 'start': 6000., 'duration': 601., 'source_start': 12000.,
                  'fade_in': 100., 'fade_out': 100.}
        NativeLayerSpec.model_validate({'music': values})
        LayerSpec.model_validate({'music': values})
        for field in ('start', 'duration', 'source_start', 'gain_db', 'fade_in', 'fade_out'):
            for value in (float('inf'), float('nan')):
                for schema in (NativeLayerSpec, LayerSpec):
                    with self.subTest(field=field, value=value, schema=schema), self.assertRaises(ValidationError):
                        schema.model_validate({'music': {**values, field: value}})
        for schema in (NativeLayerSpec, LayerSpec):
            with self.assertRaises(ValidationError):
                schema.model_validate({'music': {**values, 'fade_out': 601.}})
            with self.assertRaises(ValidationError):
                schema.model_validate({'visual': {'upload_id': '0' * 32, 'duration': 61., 'x': .9}})

    def test_long_layer_metadata_round_trip_keeps_strict_shape(self):
        asset = {'name': 'long-track.flac', 'size': 10_000, 'sha256': 'a' * 64,
                 'kind': 'audio', 'duration': 18000.}
        record = {'source_gain_db': 0., 'music': {'asset': asset, 'start': 3600., 'duration': 601.,
                                                'source_start': 12000., 'fade_in': 100., 'fade_out': 100.}}
        self.assertEqual(metadata(record), record)
        with self.assertRaises(ValidationError):
            metadata({**record, 'music': {**record['music'], 'asset': {**asset, 'duration': float('inf')}}})
        with self.assertRaises(ValueError):
            metadata({**record, 'music': {**record['music'], 'upload_id': '0' * 32}})
        with self.assertRaises(ValidationError):
            LayerSpec.model_validate({'source_gain_db': 0., 'duration_limit': None})

    def test_native_audio_over_600_and_video_over_300_seconds(self):
        config = {'source_gain_db': 0.,
                  'visual': {'path': str(self.root / 'overlay.mp4'), 'duration': 61., 'source_start': 240.},
                  'music': {'path': str(self.root / 'music.flac'), 'duration': 61., 'source_start': 540.}}
        layers = prepare(config, 61., EditRenderer(), self.folder('prepared'))
        self.assertEqual(layers.visual.source_start, 240.)
        self.assertEqual(layers.music.source_start, 540.)
        replace(self.plan, layers=layers).validate(layer_duration_limit=None)
        for key, kind, filename, source_start in [('visual', 'video', 'overlay.mp4', 300.),
                                                 ('music', 'audio', 'music.flac', 600.1)]:
            spec = LayerSpec.model_validate({key: {'upload_id': '0' * 32, 'duration': .8, 'source_start': source_start}})
            result = resolve(spec, {key: {'path': self.root / filename, 'kind': kind}},
                             self.folder('web-' + kind), EditRenderer(), 1.)
            self.assertEqual(getattr(result, key).source_start, source_start)
            invalid = LayerSpec.model_validate({key: {'upload_id': '0' * 32, 'duration': 1., 'source_start': source_start + 1.}})
            with self.assertRaisesRegex(ValueError, 'layers_source_too_short|layers_audio_duration'):
                resolve(invalid, {key: {'path': self.root / filename, 'kind': kind}},
                        self.folder('web-invalid-' + kind), EditRenderer(), 1.)

    def test_web_boundaries_and_upload_quotas_are_not_native_policies(self):
        for seconds in (59.999, 60., 60.001, 60.002, 3600., 24 * 3600.):
            Layers().validate(seconds)
        Layers().validate(60.002, duration_limit=None)
        from web.limits import FILE_BYTES, check_size
        config = {'visual': {'path': str(self.root / 'overlay.mp4'), 'duration': 1.},
                  'music': {'path': str(self.root / 'music.flac'), 'duration': 1.}}
        # Scale the quota, not the fixtures: no giant files are needed to prove
        # native read-only references are independent of hosted upload limits.
        with patch.dict(FILE_BYTES, {'video': 1, 'audio': 1}):
            layers = prepare(config, 1., EditRenderer(), self.folder('native'))
            self.assertIsNotNone(layers.visual)
            self.assertIsNotNone(layers.music)
            with self.assertRaisesRegex(ValueError, 'file_too_large_audio'):
                check_size('audio', (self.root / 'music.flac').stat().st_size)
            from web.media import inspect
            with self.assertRaisesRegex(ValueError, 'file_too_large_video'):
                inspect(self.root / 'overlay.mp4', EditRenderer())

    def test_real_61_second_native_layers_queue_export(self):
        config = {'source_gain_db': -3.,
                  'visual': {'path': str(self.root / 'logo.png'), 'duration': 61.},
                  'music': {'path': str(self.root / 'music.flac'), 'duration': 61.}}
        layers = prepare(config, 61., EditRenderer(), self.folder('prepared'))
        # Matroska/FFV1 avoids a known MP4 final-frame duration issue in older
        # FFmpeg builds at 1 FPS; exact decoded-frame validation stays enabled.
        plan = replace(self.plan, layers=layers,
                       output=replace(self.plan.output, container='MKV', video_codec='FFV1', audio_codec='FLAC'))
        plan.validate()
        render_command(plan, self.folder('shared') / 'output.mkv')
        queue = LocalEditQueue(self.folder('queue'))
        job = queue.add(plan, self.folder('output'))
        result = queue.run(job, EditRenderer(), lambda p: None)
        self.assertEqual(result['decode_exit'], 0)
        self.assertEqual(result['ffmpeg_exit'], 0)
        self.assertAlmostEqual(float(result['probe']['format']['duration']), 61., places=1)
        video = next(s for s in result['probe']['streams'] if s['codec_type'] == 'video')
        self.assertEqual(int(video['nb_read_frames']), 61)
        self.assertFalse(queue.pending())
        self.assertLess(result['bytes'], 1_000_000)

    def test_real_61_second_web_layers_export(self):
        spec = LayerSpec.model_validate({'visual': {'upload_id': '0' * 32, 'duration': 61.},
                                        'music': {'upload_id': '1' * 32, 'duration': 61.}})
        owned = {'visual': {'path': self.root / 'logo.png', 'kind': 'photo'},
                 'music': {'path': self.root / 'music.flac', 'kind': 'audio'}}
        layers = resolve(spec, owned, self.folder('resolved'), EditRenderer(), 61.)
        plan = replace(self.plan, layers=layers,
                       output=replace(self.plan.output, container='MKV', video_codec='FFV1', audio_codec='FLAC'))
        result = WebRenderer().render(plan, self.folder('web'))
        self.assertEqual(result['decode_exit'], 0)
        video = next(s for s in result['probe']['streams'] if s['codec_type'] == 'video')
        self.assertEqual(int(video['nb_read_frames']), 61)
        self.assertAlmostEqual(float(result['probe']['format']['duration']), 61., places=1)
        self.assertLess(result['bytes'], 1_000_000)

    def test_invalid_native_plans_stay_rejected(self):
        layers = Layers(music=MusicLayer(str(self.root / 'music.flac'), 0., 61.))
        plan = replace(self.plan, layers=layers)
        plan.validate(layer_duration_limit=None)
        for duration in (0., -1., float('nan'), float('inf')):
            with self.subTest(duration=duration), self.assertRaises(ValueError):
                layers.validate(duration, duration_limit=None)
        for broken in (replace(plan, clips=(EditClip('base', 0, 62),)),
                       replace(plan, output=replace(plan.output, width=1920, height=1082)),
                       replace(plan, output=replace(plan.output, width=127)),
                       replace(plan, layers=replace(layers, source_gain_db=1.)),
                       replace(plan, layers=replace(layers, music=replace(layers.music, duration=62.))),
                       replace(plan, layers=replace(layers, music=replace(layers.music, path=str(self.root / 'missing'))))):
            with self.subTest(plan=broken), self.assertRaises(ValueError):
                broken.validate(layer_duration_limit=None)
        with self.assertRaisesRegex(ValueError, 'Unsupported container/codec'):
            render_command(replace(plan, output=replace(plan.output, video_codec='unknown')),
                           self.folder('format') / 'output.mp4', layer_duration_limit=None)

    def test_native_boundary_probe_cancelled_without_orphan(self):
        owner = EditRenderer()
        owner.cancel()
        with self.assertRaises(RenderCancelled):
            video_boundaries(self.root / 'overlay.mp4', owner, self.folder('probe'))
        self.assertIsNone(owner.process)

    def test_native_capacity_rejects_low_disk_before_and_during_render(self):
        folder = self.folder('capacity')
        with patch('native_render_capacity.shutil.disk_usage', return_value=SimpleNamespace(free=DISK_HEADROOM - 1)):
            owner = EditRenderer()
            with self.assertRaisesRegex(ValueError, 'native_output_disk_capacity'):
                owner.render(self.plan, folder)
            self.assertIsNone(owner.process)
        with patch('native_render_capacity.shutil.disk_usage', side_effect=[SimpleNamespace(free=10**12), SimpleNamespace(free=0)]):
            owner = EditRenderer()
            with self.assertRaisesRegex(ValueError, 'native_output_disk_capacity'):
                owner.render(self.plan, folder)
            self.assertIsNotNone(owner.process.poll())
        self.assertFalse(list(folder.glob('*.mp4')))
        self.assertFalse(list(folder.glob('*.partial')))
        self.assertFalse(list(folder.glob('*.filters')))


if __name__ == '__main__':
    unittest.main(verbosity=2)
