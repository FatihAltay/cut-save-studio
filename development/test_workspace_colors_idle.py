"""The periodic workspace color pass must not redraw unchanged library cards."""
import os, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class IdleColorPass(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from desktop_app import create_app
        from library_panel import LibraryRecord
        cls.app = create_app()
        cls.app.update()
        ws = cls.app.design_workspace
        cls.colors = ws.colors
        fmt = lambda *a, **k: ''
        record = {'path': str(ROOT / 'missing-test-item.mp4'), 'title': 'Test', 'eylem': 'İndirildi', 'detaylar': 'Detay yok'}
        cls.card = LibraryRecord(cls.app.gecmis_listesi, cls.app, record, fmt, fmt, fmt)
        cls.app.library_records = [*getattr(cls.app, 'library_records', []), cls.card]
        cls.app.update()

    @classmethod
    def tearDownClass(cls):
        cls.app.destroy()

    def count_draws(self):
        count = [0]
        original = self.card._draw
        def draw(*a, **k):
            count[0] += 1
            return original(*a, **k)
        self.card._draw = draw
        try:
            self.colors.apply()
        finally:
            del self.card._draw
        return count[0]

    def test_second_pass_does_not_redraw_card(self):
        self.colors.apply()
        self.assertEqual(self.count_draws(), 0)

    def test_selection_border_still_follows_state(self):
        self.colors.apply()
        self.card.selection.set(True)
        self.card.light.paint(None)
        self.assertEqual(self.card.cget('border_width'), 1)
        self.card.selection.set(False)
        self.card.light.paint(None)
        self.assertEqual(self.card.cget('border_width'), 0)
        self.assertEqual(self.count_draws(), 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
