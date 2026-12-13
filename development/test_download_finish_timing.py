import sys,time,json,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R))
from desktop_url_download import DesktopRenderer
from web.download_api import selection
from web.download_quality import catalog
import web.download_finish as f
from runtime_paths import media_engine
E=R/'development/test-outputs'/('finish-timing-'+(sys.argv[1] if len(sys.argv)>1 else 'local')+'-'+time.strftime('%Y%m%d-%H%M%S'));E.mkdir(parents=True)
rows=[]
for duration in (4,120):
 source=R/'development/test-outputs'/f'timing-source-{duration}.mp4'
 if not source.exists():
  p=subprocess.run([media_engine('ffmpeg'),'-v','error','-f','lavfi','-i',f'testsrc2=size=320x180:rate=30000/1001:duration={duration}','-c:v','libx264','-preset','ultrafast',str(source)],capture_output=True);assert p.returncode==0
 owner=DesktopRenderer();metrics={}
 for name in ('inspect','exact_source','probe','capture'):
  original=getattr(f,name)
  def timed(*a,_fn=original,_name=name,**kw):
   t=time.perf_counter()
   try:return _fn(*a,**kw)
   finally:metrics.setdefault(_name,[]).append(time.perf_counter()-t)
  setattr(f,name,timed)
 render=owner.render
 def rendered(*a,**kw):
  t=time.perf_counter()
  try:return render(*a,**kw)
  finally:metrics.setdefault('render',[]).append(time.perf_counter()-t)
 owner.render=rendered
 from types import SimpleNamespace
 for n,ranges in enumerate([[(1,2),(0,.5)],[(duration-1,duration-.1)]]):
  folder=E/f'{duration}-{n}';folder.mkdir()
  spec=SimpleNamespace(resolution=180,container='MP4',video_codec='H.264',audio_codec='AAC',cut_output='joined',time_cuts=[SimpleNamespace(start_seconds=a,end_seconds=b) for a,b in ranges])
  job={'folder':folder};start=time.perf_counter();f.finish(job,owner,source,spec)
  rows.append(dict(duration=duration,group=n,total=time.perf_counter()-start,metrics={k:list(v) for k,v in metrics.items()},result=job['result']))
 # restore wrapped functions before next source
 import importlib;importlib.reload(f)
(E/'results.json').write_text(json.dumps(rows,indent=2));print(E)
