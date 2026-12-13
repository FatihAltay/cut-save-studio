"""Synthetic audio/color transition measurements; not a speaker-listening test."""
import os,sys,time,json,subprocess,array,math
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R))
out=R.parent/'audit-evidence'/('av-transitions-'+str(time.time_ns()));out.mkdir()
os.environ.update(SCS_DATA_DIR=str(out/'data'),SCS_DEV_STATE_DIR=str(out/'state'),LOCALAPPDATA=str(out/'local'))
from native_test_service import install
install(out)
from runtime_paths import media_engine
from frame_extract import prepare_source
from edit_engine import source_from_index,EditRenderer
from edit_models import EditPlan,EditOutput,EditClip
ff=media_engine('ffmpeg');fp=media_engine('ffprobe')
def run(args):
 p=subprocess.run(args,capture_output=True,timeout=45)
 assert p.returncode==0,p.stderr.decode(errors='replace')
 return p.stdout
sources=[]
for n,(color,freq) in enumerate([('red',440),('blue',880),('green',660)]):
 path=out/f'marker-{n}.mkv'
 run([ff,'-v','error','-f','lavfi','-i',f'color={color}:s=160x90:r=24:d=2','-f','lavfi','-i',f'sine=f={freq}:r=48000:d=2','-c:v','libx264','-threads','2','-c:a','pcm_s16le',str(path)])
 job=prepare_source(path,ff,fp,out/f'index-{n}');assert job['ready'].wait(30) and not job['error']
 index=job['source'];assert index.index_done.wait(30) and not index.index_error
 sources.append(source_from_index(index,str(n)))
plan=EditPlan(tuple(sources),tuple(EditClip(str(n),0,48) for n in range(3)),EditOutput(video_bitrate=1200))
result=EditRenderer().render(plan,out,'transitions');path=result['path']
run([ff,'-v','error','-xerror','-i',str(path),'-f','null','-'])
meta=json.loads(run([fp,'-v','error','-count_frames','-show_streams','-of','json',str(path)]));vs=next(s for s in meta['streams'] if s['codec_type']=='video');assert int(vs['nb_read_frames'])==144
pixels=run([ff,'-v','error','-i',str(path),'-vf','scale=1:1','-pix_fmt','rgb24','-f','rawvideo','-']);colors=[max(range(3),key=lambda c:pixels[i+c]) for i in range(0,len(pixels),3)]
assert colors==[0]*48+[2]*48+[1]*48
raw=array.array('f');raw.frombytes(run([ff,'-v','error','-i',str(path),'-vn','-ar','48000','-ac','1','-f','f32le','-']))
def strongest(t):
 part=raw[round(t*48000):round((t+.02)*48000)]
 amps=[abs(sum(x*complex(math.cos(2*math.pi*f*i/48000),math.sin(2*math.pi*f*i/48000)) for i,x in enumerate(part))) for f in (440,880,660)]
 return max(range(3),key=lambda i:amps[i]),math.sqrt(sum(x*x for x in part)/len(part))
rows=[]
for boundary,old,new in [(2,0,1),(4,1,2)]:
 samples=[(round(boundary-.1+i*.005,4),*strongest(boundary-.1+i*.005)) for i in range(41)]
 first=next(t for t,f,rms in samples if f==new)
 assert abs((first+.01)-boundary)<=1/24,(boundary,first)
 assert all(rms>.02 for t,f,rms in samples),(boundary,samples)
 rows.append({'boundary_seconds':boundary,'first_new_tone_window_start':first,'window_seconds':.02,'step_seconds':.005,'minimum_rms':min(x[2] for x in samples),'av_offset_estimate_seconds':round(first+.01-boundary,4)})
(out/'results.json').write_text(json.dumps({'status':'PASS','frames':144,'video_transitions':[48,96],'audio_transitions':rows,'decode_exit':0,'scope':'decoded output; physical speaker/device latency NOT TESTED','path':str(path)},indent=2),encoding='utf8');print(out)
