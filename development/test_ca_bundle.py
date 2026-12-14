"""ca_bundle: curl needs an ASCII CA path (offline; no network)."""
import os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
import ca_bundle


class CA(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {}, clear=False); self.env.start()
        os.environ.pop('SSL_CERT_FILE', None)

    def tearDown(self):
        self.env.stop()

    def test_ascii_source_untouched(self):
        with mock.patch('certifi.where', return_value='C:\\Program Files\\x\\cacert.pem'):
            self.assertIsNone(ca_bundle.ensure_ascii_ca())
        self.assertNotIn('SSL_CERT_FILE', os.environ)

    def test_existing_setting_respected(self):
        os.environ['SSL_CERT_FILE'] = 'C:\\mine.pem'
        self.assertIsNone(ca_bundle.ensure_ascii_ca())
        self.assertEqual(os.environ['SSL_CERT_FILE'], 'C:\\mine.pem')

    @unittest.skipUnless(os.name == 'nt', 'Windows only')
    def test_short_path_used(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / 'Kullanıcı Gökhan'; folder.mkdir()
            source = folder / 'cacert.pem'; source.write_text('CERT', encoding='ascii')
            with mock.patch('certifi.where', return_value=str(source)):
                used = ca_bundle.ensure_ascii_ca()
            if used is None:
                self.skipTest('8.3 names disabled on this volume')
            used.encode('ascii')
            self.assertEqual(Path(used).read_text(encoding='ascii'), 'CERT')
            self.assertEqual(os.environ['SSL_CERT_FILE'], used)

    @unittest.skipUnless(os.name == 'nt', 'Windows only')
    def test_copy_when_no_short_name(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as base:
            source = Path(d) / 'Dosyaları' / 'cacert.pem'; source.parent.mkdir(); source.write_text('CERT2', encoding='ascii')
            base_ascii = base if ca_bundle._ascii(base) else 'C:\\ProgramData'
            with mock.patch('certifi.where', return_value=str(source)), mock.patch.object(ca_bundle, '_short_path', return_value=None):
                used = ca_bundle.ensure_ascii_ca(base_ascii)
            self.assertIsNotNone(used); used.encode('ascii')
            self.assertEqual(Path(used).read_text(encoding='ascii'), 'CERT2')


if __name__ == '__main__':
    result = unittest.main(exit=False, verbosity=2).result
    print('CA_BUNDLE_PASS' if result.wasSuccessful() else 'CA_BUNDLE_FAIL', result.testsRun)
    sys.exit(0 if result.wasSuccessful() else 1)
