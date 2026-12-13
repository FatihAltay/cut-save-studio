"""Real public HTTPS input -> joined audio cuts -> duration/codec evidence."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from desktop_media_download import AssetJob
from edit_engine import probe
out=ROOT/'development/test-outputs/audio-scope-remote';out.mkdir(parents=True,exist_ok=True)
groups=[dict(name='HTTPS audio cuts',time_cuts=[dict(start_seconds=.5,end_seconds=1.5),dict(start_seconds=3,end_seconds=4)])]
url='https://raw.githubusercontent.com/mdn/shared-assets/main/videos/flower.mp4'
job=AssetJob(url,'audio','WAV',out,groups=groups).start()
assert job.done.wait(120),'timeout'
assert job.state=='completed',job.error
data=probe(job.result[0]);duration=float(data['format']['duration'])
assert abs(duration-2)<.05,duration
assert [s['codec_type'] for s in data['streams']]==['audio']
assert data['streams'][0]['codec_name']=='pcm_s16le'
(out/'results.json').write_text(json.dumps(dict(status='PASS',source=url,cuts=groups,duration=duration,codec='pcm_s16le',video_streams=0),indent=2))
print('REMOTE_AUDIO_CUTS_PASS',duration,flush=True)
