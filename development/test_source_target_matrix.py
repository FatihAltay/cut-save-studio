"""No media, process, network or UI dependency for source compatibility."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conversion_matrix import allowed_targets, targets_for_metadata


class Tests(unittest.TestCase):
    caps = {'video':['MP4','MOV'], 'audio':['MP3','AIFF','ALAC'], 'photo':['PNG']}

    def check(self, video, audio, image):
        return allowed_targets(has_video=video,has_audio=audio,is_image=image,runtime_targets=self.caps)

    def test_stream_matrix(self):
        self.assertEqual(set(self.check(True, True, False)), {'video','audio'})
        self.assertEqual(set(self.check(True, False, False)), {'video'})
        self.assertEqual(set(self.check(False, True, False)), {'audio'})
        self.assertEqual(set(self.check(False, False, True)), {'photo'})
        self.assertEqual(self.check(False, False, False), {})
        self.assertEqual(self.check(True, True, True), {})

    def test_runtime_and_input_ownership(self):
        result=self.check(False, True, False)
        result['audio'].append('unsupported')
        self.assertNotIn('unsupported',self.caps['audio'])
        self.assertEqual(allowed_targets(has_video=True,has_audio=False,is_image=False,runtime_targets={}),{})
        self.assertEqual(self.check('yes',False,False),{})

    def test_probe_kind_beats_names(self):
        m={'kind':'audio','has_audio':True,'filename':'video.mov','video_codec':'mjpeg'}
        self.assertEqual(set(targets_for_metadata(m,self.caps)), {'audio'})
        self.assertEqual(targets_for_metadata({},self.caps),{})


if __name__=='__main__':unittest.main(verbosity=2)
