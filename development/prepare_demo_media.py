"""Create original, deterministic demo inputs; no personal media."""
from pathlib import Path
import random
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from runtime_paths import media_engine
from PIL import Image
out=ROOT.parent/'audit-evidence'/'demo-media';out.mkdir(exist_ok=True)
video=out/'Demo video 6 seconds.mp4'
if not video.exists():
    subprocess.run([media_engine('ffmpeg'),'-v','error','-f','lavfi','-i','testsrc2=s=640x360:r=24:d=6',
                    '-f','lavfi','-i','sine=f=440:r=48000:d=6','-c:v','libx264','-crf','10',
                    '-threads','2','-c:a','aac',str(video)],check=True,timeout=30)
photo=out/'Demo photo target 1 MB.png'
if not photo.exists():
    rng=random.Random(32)
    Image.frombytes('L',(1400,1400),rng.randbytes(1400*1400)).convert('RGB').save(photo)
audio=out/'Demo audio 6 seconds.wav'
if not audio.exists():
    subprocess.run([media_engine('ffmpeg'),'-v','error','-i',str(video),'-vn','-c:a','pcm_s16le',str(audio)],check=True,timeout=20)
for path in (video,photo,audio):print(path.name,path.stat().st_size)
