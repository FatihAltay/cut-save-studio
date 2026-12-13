"""History backup: one readable text file that keeps every archive record."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R))

import history_backup as hb


def record(n, link=True):
    return {'title': f'Video {n}', 'path': f'C:\\out\\video{n}.mp4', 'eylem': 'İndirildi', 'detaylar': 'İşlem\ntamamlandı',
            'tarih': f'{n % 28 + 1:02d}.11.2026', 'saat': f'10:{n % 60:02d}:00',
            'ayarlar': {'link': f'https://www.youtube.com/watch?v=id{n}', 'cuts': [{'start': 1, 'end': 2}]} if link else {}}


class HistoryBackup(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.history = self.dir / 'history.json'
        self.backup = self.dir / hb.BACKUP_NAME

    def write_history(self, records):
        self.history.write_text(json.dumps(records, ensure_ascii=False), encoding='utf-8')

    def test_sync_appends_only_new_records_and_never_shortens(self):
        self.write_history([record(2), record(1)])
        self.assertEqual(hb.sync(self.history, self.backup), 2)
        self.assertEqual(hb.sync(self.history, self.backup), 0)
        text = self.backup.read_text(encoding='utf-8')
        self.assertIn('Link: https://www.youtube.com/watch?v=id1', text)
        self.assertIn('Başlık / Title: Video 2', text)
        self.assertLess(text.index('Video 1'), text.index('Video 2'))  # oldest first, like a log
        # The app trims history.json to 60; the backup keeps the dropped record.
        self.write_history([record(3)])
        self.assertEqual(hb.sync(self.history, self.backup), 1)
        self.assertEqual([r['title'] for r in hb.read_backup(self.backup)], ['Video 1', 'Video 2', 'Video 3'])

    def test_restore_from_text_merges_without_duplicates(self):
        self.write_history([record(n) for n in range(1, 4)])
        hb.sync(self.history, self.backup)
        self.history.unlink()  # new version, empty archive
        added, found = hb.restore(self.history, self.backup)
        self.assertEqual((added, found), (3, 3))
        restored = json.loads(self.history.read_text(encoding='utf-8'))
        self.assertEqual(restored, sorted([record(n) for n in range(1, 4)], key=hb._moment, reverse=True))
        self.assertEqual(hb.restore(self.history, self.backup), (0, 3))

    def test_restore_accepts_old_history_json_and_keeps_newest_limit(self):
        old = self.dir / 'old_history.json'
        old.write_text(json.dumps([record(n) for n in range(1, 81)], ensure_ascii=False), encoding='utf-8')
        added, found = hb.restore(self.history, old)
        self.assertEqual((added, found), (80, 80))
        self.assertEqual(len(json.loads(self.history.read_text(encoding='utf-8'))), hb.HISTORY_LIMIT)

    def test_edited_backup_still_parses(self):
        self.write_history([record(1, link=False), record(2)])
        hb.sync(self.history, self.backup)
        text = self.backup.read_text(encoding='utf-8') + '\nnot a record\nkayit: {broken\n'
        self.backup.write_text(text, encoding='utf-8')
        self.assertEqual(len(hb.read_backup(self.backup)), 2)

    def test_isolated_profile_keeps_backup_beside_history(self):
        self.assertEqual(hb.backup_path(self.history, self.dir / 'other.json'), self.backup)
        real = hb.backup_path(self.history, self.history)
        self.assertEqual(real.parent.name, 'Cut Save Studio')
        self.assertEqual(real.name, hb.BACKUP_NAME)


if __name__ == '__main__':
    unittest.main()
