"""Metadata-only archives preserve explicit per-file choices and reject IDs."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web.conversion_project import metadata


def project():
    return {'schema':2,'operation':'convert','id':'a'*32,'name':'test',
            'created':'2026-10-11T19:00:00Z','updated':'2026-10-11T19:00:00Z','revision':0,
            'files':[{'name':'one.mp4','size':42,'sha256':'b'*64}],
            'settings':{'kind':'video','format':'MP4','video_codec':'H.264','audio_codec':'AAC','bitrate_kbps':4000}}


class Tests(unittest.TestCase):
    def test_old_archive_remains_valid_without_per_file_settings(self):
        saved=metadata(project())
        self.assertNotIn('settings',saved['files'][0])
        self.assertEqual(saved['settings']['bitrate_kbps'],4000)

    def test_per_file_choices_survive_roundtrip_without_changing_shared_defaults(self):
        body=project()
        body['files'][0]['settings']={**body['settings'],'bitrate_kbps':700,'compression':'bitrate'}
        saved=metadata(body)
        self.assertEqual(saved['files'][0]['settings']['bitrate_kbps'],700)
        self.assertEqual(saved['settings']['bitrate_kbps'],4000)
        self.assertEqual(metadata(saved),saved)

    def test_identifier_and_unknown_settings_are_rejected(self):
        for changes in ({'upload_id':'c'*32},{'operation':'convert'},{'source_path':'/private/file'}, {'bitrate_kbps':0}):
            body=project();body['files'][0]['settings']={**body['settings'],**changes}
            with self.assertRaises(ValueError):metadata(body)


if __name__=='__main__':unittest.main(verbosity=2)
