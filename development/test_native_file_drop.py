"""Own Tk widgets and synthetic files only; no Explorer/OS gesture is simulated."""
import os,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import tkinter as tk
from native_drop import FileDrop,drop_paths,single_path,conversion_extensions

class NativeDrops(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'development')
        self.root=tk.Tk();self.root.withdraw()
        self.photo=Path(self.temp.name)/'two words.png';self.photo.write_bytes(b'fixture')
    def tearDown(self):
        self.root.destroy();self.temp.cleanup()
    def test_paths(self):
        data=self.root.tk.call('list',str(self.photo),str(self.photo.with_name('Türkçe 空白.png')))
        self.assertEqual(drop_paths(self.root.tk,data),list(data))
        self.assertEqual(drop_paths(self.root.tk,tk._join(data)),list(data))
        self.assertEqual(Path(drop_paths(self.root.tk,(self.photo.as_uri(),))[0]),self.photo)
    def test_admission(self):
        for category,suffix in [('Video Dönüştür','.mp4'),('Videoyu Sese Dönüştür','.mkv'),('Video → Fotoğraf','.mov'),('Ses Dönüştür','.wav'),('Belge Dönüştür (yerel Word)','.docx')]:
            fixture=self.photo.with_suffix(suffix);fixture.write_bytes(b'fixture')
            self.assertEqual(single_path([fixture],conversion_extensions(category)),str(fixture.resolve()))
        for category in ['Görsel Formatı Değiştir','Belge / Görsel -> PDF']:
            self.assertEqual(single_path([self.photo],conversion_extensions(category)),str(self.photo.resolve()))
        for category in ['Video Dönüştür','Videoyu Sese Dönüştür','Ses Dönüştür','Video → Fotoğraf','Belge Dönüştür (yerel Word)']:
            with self.assertRaises(ValueError):single_path([self.photo],conversion_extensions(category))
        for paths in [[],[self.photo,self.photo],[Path(self.temp.name)],[self.photo.with_name('missing.png')]]:
            with self.assertRaises(ValueError):single_path(paths)
        self.photo.write_bytes(b'')
        with self.assertRaises(ValueError):single_path([self.photo])
    def test_real_tk_registration_and_callback(self):
        frame=tk.Frame(self.root);button=tk.Button(frame);seen=[]
        drop=FileDrop(frame,seen.append)
        self.assertTrue(button.dnd_bind('<<Drop>>'))
        drop.drop(SimpleNamespace(data=self.root.tk.call('list',str(self.photo))))
        self.assertEqual(seen,[[str(self.photo)]])
        child=tk.Label(frame);drop.register(child);self.assertTrue(child.dnd_bind('<<Drop>>'))
        drop.register(child) # idempotent: does not duplicate callbacks
        self.assertEqual(len(drop.registered),3)
        drop.highlight(True);drop.highlight(False)

if __name__=='__main__':unittest.main()
