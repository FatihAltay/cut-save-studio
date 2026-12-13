"""HLS MPEG-TS repair and rounding-SAR acceptance, with tiny synthetic media only.

Regression for 2026-12-11: Dailymotion/Kick (HLS-only) downloads were saved as
MPEG-TS named .mp4 and rejected as "Unsupported or invalid video"; PeerTube
426x240 (SAR 640:639) was rejected as anamorphic.
"""
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from runtime_paths import media_engine
from media_validation import plain_geometry
from web.transport_stream import is_transport_stream, repair


class Owner:
    def __init__(self):
        self.cancelled = threading.Event()


def make(path, *args):
    subprocess.run([media_engine('ffmpeg'), '-v', 'error', '-nostdin', '-y', *args, str(path)],
                   check=True, capture_output=True)
    return path


class TransportRepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='transport-repair-')
        cls.root = Path(cls.temp.name)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def source(self, name, *codec, audio=True):
        inputs = ['-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=10:d=1']
        if audio:
            inputs += ['-f', 'lavfi', '-i', 'sine=r=48000:d=1']
        return make(self.root / name, *inputs, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', *codec, '-f', 'mpegts')

    def test_ts_named_mp4_becomes_valid_mp4(self):
        from web.media import inspect
        ts = self.source('download.mp4', '-c:a', 'aac')
        self.assertTrue(is_transport_stream(ts))
        with self.assertRaises(ValueError):
            inspect(ts, Owner(), enforce_upload_size=False)  # unchanged strict whitelist
        fixed = repair(ts, Owner())
        self.assertEqual(fixed.name, 'download-remux.mp4')
        self.assertFalse(ts.exists())
        meta = inspect(fixed, Owner(), enforce_upload_size=False)
        self.assertEqual((meta['video_codec'], meta['audio_codec']), ('h264', 'aac'))
        self.assertAlmostEqual(meta['duration'], 1.0, delta=0.2)

    def test_mpeg_audio_ts_is_repaired(self):
        # MP4 is tried first; Matroska is the fallback for codecs MP4 rejects.
        ts = self.source('mp2.mp4', '-c:a', 'mp2')
        fixed = repair(ts, Owner())
        self.assertIn(fixed.suffix, ('.mp4', '.mkv'))
        self.assertTrue(fixed.is_file())

    def test_audio_ts_becomes_m4a(self):
        ts = make(self.root / 'audio.m4a', '-f', 'lavfi', '-i', 'sine=r=48000:d=1', '-c:a', 'aac', '-f', 'mpegts')
        fixed = repair(ts, Owner(), kind='audio')
        self.assertEqual(fixed.suffix, '.m4a')
        probe = subprocess.run([media_engine('ffprobe'), '-v', 'error', '-show_entries', 'format=format_name',
                                '-of', 'csv=p=0', str(fixed)], capture_output=True, text=True)
        self.assertIn('mp4', probe.stdout)

    def test_real_container_is_untouched(self):
        mp4 = make(self.root / 'real.mp4', '-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=10:d=1',
                   '-c:v', 'libx264', '-pix_fmt', 'yuv420p')
        self.assertFalse(is_transport_stream(mp4))
        self.assertEqual(repair(mp4, Owner()), mp4)

    def test_existing_output_is_never_overwritten(self):
        ts = self.source('busy.mp4', '-c:a', 'aac')
        (self.root / 'busy-remux.mp4').write_bytes(b'user data')
        with self.assertRaises(ValueError):
            repair(ts, Owner())
        self.assertEqual((self.root / 'busy-remux.mp4').read_bytes(), b'user data')

    def test_short_or_missing_files_are_not_transport_streams(self):
        (self.root / 'tiny.mp4').write_bytes(b'\x47' * 10)
        self.assertFalse(is_transport_stream(self.root / 'tiny.mp4'))
        self.assertFalse(is_transport_stream(self.root / 'missing.mp4'))


class GeometryTests(unittest.TestCase):
    def test_rounding_sar_is_square(self):
        for sar in ('1:1', '0:1', 'N/A', '640:639', '639:640', '201:200'):
            self.assertTrue(plain_geometry({'sample_aspect_ratio': sar}), sar)
        self.assertTrue(plain_geometry({}))

    def test_real_anamorphic_and_rotation_stay_rejected(self):
        for sar in ('81:80', '4:3', '32:27', '8:9', '3:2', 'x:y', '0:0', '-1:1'):
            self.assertFalse(plain_geometry({'sample_aspect_ratio': sar}), sar)
        self.assertFalse(plain_geometry({'sample_aspect_ratio': '1:1', 'side_data_list': [{'rotation': 90}]}))
        self.assertFalse(plain_geometry({'sample_aspect_ratio': '640:639', 'side_data_list': [{'rotation': -90}]}))

    def test_rounding_sar_video_passes_strict_inspect(self):
        from web.media import inspect
        with tempfile.TemporaryDirectory() as folder:
            path = make(Path(folder) / 'sar.mp4', '-f', 'lavfi', '-i', 'testsrc2=s=426x240:r=10:d=1',
                        '-vf', 'setsar=640/639', '-c:v', 'libx264', '-pix_fmt', 'yuv420p')
            self.assertEqual(inspect(path, Owner(), enforce_upload_size=False)['width'], 426)
            wide = make(Path(folder) / 'wide.mp4', '-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=10:d=1',
                        '-vf', 'setsar=4/3', '-c:v', 'libx264', '-pix_fmt', 'yuv420p')
            with self.assertRaisesRegex(ValueError, 'anamorphic'):
                inspect(wide, Owner(), enforce_upload_size=False)


if __name__ == '__main__':
    unittest.main(verbosity=2)
