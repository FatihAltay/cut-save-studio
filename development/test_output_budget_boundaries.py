"""Offline duration/audio boundaries; no large media or service access."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edit_engine import audio_bitrates
from web.output_policy import video_quote


class BudgetBoundaryTests(unittest.TestCase):
    def quote(self, **changes):
        settings = dict(duration=30000, video_codec='H.264', audio_codec='AAC',
                        bitrate_kbps=4000, audio_bitrate=320, include_audio=True,
                        container='MP4')
        settings.update(changes)
        before = copy.deepcopy(settings)
        result = video_quote(**settings)
        self.assertEqual(settings, before)
        return result

    def test_long_video_can_fit_by_reducing_audio_without_muting(self):
        result = self.quote()
        self.assertTrue(result['recommendation_feasible'])
        proposal = result['recommended_settings']
        self.assertEqual(proposal['audio_bitrate'], 128)
        self.assertEqual(proposal['audio_codec'], 'AAC')
        self.assertEqual(proposal['bitrate_kbps'], 106)
        self.assertEqual(result['recommended_estimated_output_bytes'], 899437500)
        self.assertEqual(result['recommendation_reason'], 'reduce_bitrate')
        self.assertEqual(result['quality_warning'], 'low_bitrate_may_reduce_quality')

    def test_audio_codec_minimum_is_respected(self):
        # AAC at 48 fits; AC3's supported minimum of 96 does not.
        aac = self.quote(duration=42000)
        self.assertTrue(aac['recommendation_feasible'])
        self.assertEqual(aac['recommended_settings']['audio_bitrate'], 48)
        self.assertEqual(aac['recommended_settings']['bitrate_kbps'], 119)
        ac3 = self.quote(duration=35000, container='MKV', audio_codec='AC3')
        self.assertTrue(ac3['recommendation_feasible'])
        self.assertEqual(ac3['recommended_settings']['audio_bitrate'], 96)
        self.assertEqual(ac3['recommended_settings']['bitrate_kbps'], 104)
        result = self.quote(duration=42000, container='MKV', audio_codec='AC3')
        self.assertFalse(result['recommendation_feasible'])
        self.assertIsNone(result['recommended_settings'])

    def test_duration_and_audio_boundary_matrix(self):
        for codec in ('AAC', 'AC3'):
            for audio in audio_bitrates(codec):
                for duration in (0.001, 1, 2000, 20000, 30000, 42000, 200000):
                    with self.subTest(codec=codec, audio=audio, duration=duration):
                        result = self.quote(duration=duration, audio_codec=codec,
                                            audio_bitrate=audio, container='MKV')
                        feasible = duration < 200000 and not (codec == 'AC3' and audio != 0 and duration == 42000)
                        self.assertEqual(result['recommendation_feasible'], feasible)
                        if duration >= 2000 and feasible:
                            self.assertIsNotNone(result['recommended_settings'])
                        proposal = result['recommended_settings']
                        if proposal:
                            self.assertIn(proposal['audio_bitrate'], audio_bitrates(proposal['audio_codec']))
                            self.assertGreater(proposal['audio_bitrate'], 0)
                            self.assertTrue(100 <= proposal['bitrate_kbps'] <= 20000)
                            self.assertLessEqual(result['recommended_estimated_output_bytes'], 900000000)

    def test_existing_audio_preserved_when_video_alone_can_be_reduced(self):
        self.assertEqual(self.quote(duration=4000)['recommended_settings']['audio_bitrate'], 320)

    def test_invalid_duration_has_no_recommendation(self):
        for duration in (0, -1, float('nan'), float('inf'), -float('inf'), None):
            with self.subTest(duration=duration):
                result = self.quote(duration=duration)
                self.assertEqual(result['recommendation_reason'], 'duration_unknown')
                self.assertEqual(result['output_fit'], 'unknown')
                self.assertFalse(result['recommendation_feasible'])
                self.assertIsNone(result['recommended_settings'])
                self.assertIsNone(result['estimated_output_bytes'])

    def test_silent_video_has_zero_effective_audio_without_mutating_settings(self):
        result = self.quote(include_audio=False)
        self.assertEqual(result['effective_audio_kbps'], 0)
        self.assertTrue(result['recommendation_feasible'])
        self.assertEqual(result['recommended_settings']['bitrate_kbps'], 234)
        self.assertEqual(result['recommended_settings']['audio_bitrate'], 320)
        self.assertEqual(result['recommended_estimated_output_bytes'], 899437500)
        self.assertFalse(result['output_size_guaranteed'])

    def test_million_seconds_cannot_fit_even_minimum_rates(self):
        for include_audio in (True, False):
            result = self.quote(duration=1000000, include_audio=include_audio)
            self.assertFalse(result['recommendation_feasible'])
            self.assertIsNone(result['recommended_settings'])
            self.assertIn(result['recommendation_reason'], ('audio_budget_exceeds_limit', 'minimum_bitrate_cannot_fit'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
