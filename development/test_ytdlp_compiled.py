"""yt-dlp update zip is imported from a byte-compiled copy, not recompiled per worker.

Measured 18 Dec 2026 with the owner's active update (2026.12.12): inspect
worker 5.3-7.0 s from the zip, 4.2-4.5 s from the compiled copy (import 0.34 s),
2.7-2.9 s with the bundled 2026.08.19 (the newer release solves YouTube's JS
challenge with Deno, about 0.9 s, by design).
"""
import hashlib, os, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))


def make_zip(folder, body="VALUE = 42\n", extra=None):
    path = folder / 'yt-dlp-9999.01.01.zip'
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('yt_dlp/__init__.py', body)
        z.writestr('yt_dlp/version.py', "__version__ = '9999.01.01'\n")
        for name, data in (extra or {}).items():
            z.writestr(name, data)
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


class Compiled(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='scs-comp-'))
        os.environ['SCS_COMPONENT_DIR'] = str(self.root)
        (self.root / 'yt-dlp').mkdir()
        import ytdlp_component
        self.c = ytdlp_component

    def test_prepared_once_with_bytecode(self):
        zip_path, sha = make_zip(self.root / 'yt-dlp')
        first = self.c.prepared(zip_path, sha)
        self.assertIsNotNone(first)
        self.assertEqual((first / '.source-sha256').read_text(), sha)
        self.assertTrue(list((first / 'yt_dlp' / '__pycache__').glob('__init__*.pyc')))
        stamp = (first / '.source-sha256').stat().st_mtime_ns
        self.assertEqual(self.c.prepared(zip_path, sha), first)          # reused, not rebuilt
        self.assertEqual((first / '.source-sha256').stat().st_mtime_ns, stamp)

    def test_other_sha_never_reuses_copy(self):
        zip_path, sha = make_zip(self.root / 'yt-dlp')
        first = self.c.prepared(zip_path, sha)
        other = self.c.prepared(zip_path, 'f' * 64)
        self.assertNotEqual(first, other)

    def test_unsafe_member_falls_back_to_zip(self):
        zip_path, sha = make_zip(self.root / 'yt-dlp', extra={'../evil.py': 'x = 1\n'})
        self.assertIsNone(self.c.prepared(zip_path, sha))
        self.assertFalse((self.root / 'evil.py').exists())
        self.assertFalse(list((self.root / 'yt-dlp').glob('.compiled-*')))

    def test_worker_imports_from_copy(self):
        import json
        zip_path, sha = make_zip(self.root / 'yt-dlp')
        (self.root / 'yt-dlp' / 'active.json').write_text(json.dumps(
            {'enabled': True, 'version': '9999.01.01', 'file': zip_path.name, 'sha256': sha}), encoding='utf-8')
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import ytdlp_component as c; c.required_solver=lambda p: None;"
                "v = c.apply(); import yt_dlp; print(v, yt_dlp.VALUE, yt_dlp.__file__)")
        out = subprocess.run([sys.executable, '-c', code, str(R)], capture_output=True, text=True,
                             env={**os.environ, 'SCS_COMPONENT_DIR': str(self.root)}, check=True).stdout.split()
        self.assertEqual(out[:2], ['9999.01.01', '42'])
        self.assertIn('compiled-' + sha[:16], out[2])


if __name__ == '__main__':
    unittest.main(verbosity=2)
