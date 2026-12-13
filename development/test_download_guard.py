import sys,json,subprocess,threading
from pathlib import Path
from datetime import datetime
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R));from web.download_finish import finish
from web.download_api import DownloadSpec
from edit_engine import EditRenderer,RenderCancelled
from runtime_paths import media_engine
out=R/'development/test-outputs'/('download-guard-'+datetime.now().strftime('%Y%m%d-%H%M%S'));out.mkdir(parents=True);rows=[]
for size in ['7680x4320','4320x7680']:
 source=out/(size+'.mp4');p=subprocess.run([media_engine('ffmpeg'),'-v','error','-f','lavfi','-i',f'color=size={size}:rate=1','-frames:v','1','-c:v','libx264','-preset','ultrafast','-threads','1',str(source)],capture_output=True);assert p.returncode==0
 job={'folder':out}
 # Free edition: real 8K sources are accepted and fully validated, no Premium gate.
 finish(job,EditRenderer(),source,DownloadSpec(inspect_job='a'*32));assert job['result']['items'][0]['resolution']==4320 and job['result']['decode_exit']==0
 rows.append({'case':'actual_'+size,'status':'PASS','accepted':True})
source=out/'cancel.mp4';p=subprocess.run([media_engine('ffmpeg'),'-v','error','-f','lavfi','-i','testsrc2=size=640x360:rate=60:duration=2','-c:v','libx264','-preset','ultrafast',str(source)],capture_output=True);assert p.returncode==0
class CancelRender(EditRenderer):
 def _start(self,command,**kw):
  p=super()._start(command,**kw)
  if '-progress' in command:threading.Timer(.02,self.cancel).start()
  return p
owner=CancelRender();job={'folder':out}
try:finish(job,owner,source,DownloadSpec(inspect_job='a'*32,container='MP4',video_codec='AV1'));raise AssertionError('cancel ignored')
except RenderCancelled:assert 'result_path' not in job;assert owner.process.poll() is not None
rows.append({'case':'cancel_active_encoder','status':'PASS'});(out/'results.json').write_text(json.dumps(rows,indent=2));print(out)
