"""Tiny real media: long/silent cuts, corrupt/missing sources and cancellation."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from runtime_paths import media_engine
from edit_models import EditPlan,EditClip,EditOutput
from edit_engine import RenderCancelled
from native_project_render import PortableRenderer,index_source,validate_photo_source
from PIL import Image


class Tests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        self.source=self.root/'silent-long.mkv'
        subprocess.run([media_engine('ffmpeg'),'-v','error','-f','lavfi','-i',
                        'color=black:s=128x72:r=1/10:d=620','-c:v','ffv1',str(self.source)],
                       check=True,capture_output=True,timeout=20)
        self.before=hashlib.sha256(self.source.read_bytes()).hexdigest()

    def tearDown(self):
        if self.source.exists():self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(),self.before)

    def plan(self,owner):
        source=index_source(self.source,owner,self.root)
        self.assertEqual(len(source.pts),62)
        self.assertFalse(source.has_audio)
        self.assertGreaterEqual(source.end_pts,620)
        return EditPlan((source,),(EditClip(source.id,60,62),),EditOutput(width=128,height=72,include_audio=False))

    def test_last_exact_frames_of_long_silent_source_decode(self):
        owner=PortableRenderer();plan=self.plan(owner)
        result=owner.render(plan,self.root/'result','last-frames')
        self.assertEqual(result['decode_exit'],0)
        self.assertEqual(int(next(x for x in result['probe']['streams'] if x['codec_type']=='video')['nb_read_frames']),2)
        self.assertFalse(any(x['codec_type']=='audio' for x in result['probe']['streams']))

    def test_corrupt_and_missing_sources_fail_without_output(self):
        bad=self.root/'corrupt.mp4';bad.write_bytes(b'not a video\x00\x01')
        with self.assertRaises(ValueError):index_source(bad,PortableRenderer(),self.root)
        self.assertEqual(bad.read_bytes(),b'not a video\x00\x01')
        with self.assertRaises((FileNotFoundError,ValueError)):
            index_source(self.root/'missing.mp4',PortableRenderer(),self.root)

    def test_cancel_before_render_keeps_original_and_no_published_output(self):
        owner=PortableRenderer();plan=self.plan(owner);owner.cancel()
        with self.assertRaises(RenderCancelled):owner.render(plan,self.root/'cancelled')
        self.assertFalse(list((self.root/'cancelled').glob('*.mp4')))
        self.assertFalse(list((self.root/'cancelled').glob('*.partial')))

    def test_compressed_image_bytes_do_not_override_pixel_limit(self):
        image=self.root/'large-dimensions.png';Image.new('L',(4096,4096),0).save(image)
        self.assertLess(image.stat().st_size,100_000)
        with self.assertRaisesRegex(ValueError,'dimensions'):
            validate_photo_source(image)


if __name__=='__main__':unittest.main(verbosity=2)
