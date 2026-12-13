"""Real explicit project cadence and unchanged auto/source identity acceptance."""
import sys,os,time,json,subprocess
from pathlib import Path
from dataclasses import replace
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R));out=R.parent/'audit-evidence'/('project-fps-'+str(time.time_ns()));out.mkdir()
os.environ.update(SCS_DATA_DIR=str(out/'data'),SCS_DEV_STATE_DIR=str(out/'state'),LOCALAPPDATA=str(out/'local'))
from native_test_service import install
install(out)
from runtime_paths import media_engine
from frame_extract import prepare_source
from edit_engine import source_from_index,EditRenderer
from edit_models import EditPlan,EditOutput,EditClip
from edit_cadence import rate,expected_frames
ff=media_engine('ffmpeg');fp=media_engine('ffprobe')
def run(args):
 p=subprocess.run(args,capture_output=True,timeout=40);assert p.returncode==0,p.stderr.decode(errors='replace');return p.stdout
sources=[]
for name,filtergraph in [('cfr','null'),('vfr','setpts=if(lt(N\\,12)\\,N/(24*TB)\\,(0.5+(N-12)/12)/TB)')]:
 path=out/(name+'.mkv');run([ff,'-v','error','-f','lavfi','-i','testsrc2=size=160x90:rate=24:duration=1','-vf',filtergraph,'-fps_mode','passthrough','-c:v','libx264','-threads','2',str(path)])
 job=prepare_source(path,ff,fp,out/name);assert job['ready'].wait(30) and not job['error'];index=job['source'];assert index.index_done.wait(30) and not index.index_error;sources.append(source_from_index(index,name))
rows=[]
for source in sources:
 plan=EditPlan((source,),(EditClip(source.id,0,len(source.pts)),),EditOutput(include_audio=False))
 for fps in (None,'25','29.97','60','240'):
  p=replace(plan,output=replace(plan.output,frame_rate=fps));old=p.clips
  result=EditRenderer().render(p,out,source.id+'-'+str(fps));assert p.clips==old
  meta=json.loads(run([fp,'-v','error','-count_frames','-show_streams','-of','json',result['path']]))['streams'][0]
  assert int(meta['nb_read_frames'])==expected_frames(p)
  rows.append({'source':source.id,'selected':fps,'frames':int(meta['nb_read_frames']),'rate':meta['avg_frame_rate'],'status':'PASS'})
for value in ('0','241','NaN','-1','1/0'):
 try:rate(value)
 except ValueError:pass
 else:raise AssertionError(value)
(out/'results.json').write_text(json.dumps(rows,indent=2),encoding='utf8');print(out)
