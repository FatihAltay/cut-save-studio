"""Synthetic frame extraction: all four targets, boundaries and collisions."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from runtime_paths import media_engine
from frame_extract import FrameSource
from PIL import Image

with tempfile.TemporaryDirectory() as directory:
    root=Path(directory);source=root/'synthetic.mp4'
    ff=media_engine('ffmpeg');fp=media_engine('ffprobe')
    subprocess.run([ff,'-v','error','-f','lavfi','-i','testsrc2=s=160x90:r=10:d=0.6','-c:v','libx264',str(source)],check=True,capture_output=True,timeout=20)
    before=hashlib.sha256(source.read_bytes()).hexdigest()
    frames=FrameSource(source,ff,fp,root/'logs')
    assert len(frames.timestamps)==6
    count=0
    for fmt in ('PNG','JPEG','WEBP','TIFF'):
        for index in (0,2,5):
            for size in (None,(80,45)):
                row=frames.export(index,root/'outputs',fmt,quality=40 if index==0 else 95,size=size)
                with Image.open(row['path']) as image:
                    image.load();assert image.format==fmt and image.size==(size or (160,90))
                count+=1
    row=frames.export(0,root/'outputs','PNG');original=Path(row['path']).read_bytes()
    duplicate=frames.export(0,root/'outputs','PNG')
    assert row['path']!=duplicate['path'] and Path(row['path']).read_bytes()==original
    for index in (-1,6):
        try:frames.export(index,root/'outputs')
        except ValueError:pass
        else:raise AssertionError('invalid frame accepted')
    assert hashlib.sha256(source.read_bytes()).hexdigest()==before
    frames.cancel()
    print('PASS',count,'frame format/position/size combinations; invalid indices; no overwrite; original unchanged')
