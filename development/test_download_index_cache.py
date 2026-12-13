import sys,time,json,shutil,os,subprocess
from pathlib import Path
from unittest.mock import patch
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R))
from web.download_finish import finish
import web.download_finish as module
from web.download_api import DownloadSpec
from desktop_url_download import DesktopRenderer
E=R/'development/test-outputs'/time.strftime('index-cache-%Y%m%d-%H%M%S');E.mkdir(parents=True)
source=E/'source.mp4'
from runtime_paths import media_engine
subprocess.run([media_engine('ffmpeg'),'-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=30000/1001:duration=4','-c:v','libx264','-preset','ultrafast',str(source)],capture_output=True,check=True)
owner=DesktopRenderer();rows=[]
spec=DownloadSpec(inspect_job='a'*32,time_cuts=[{'start_seconds':0,'end_seconds':.2}])
def run(n,who=owner):
 folder=E/n;folder.mkdir();job={'folder':folder};finish(job,who,source,spec);assert job['result']['decode_exit']==0;return job
first=run('cold');second=run('warm')
assert not first['timings']['index_cache_hit'] and second['timings']['index_cache_hit']
rows.append({'name':'same_owner_reuse','status':'PASS'})
assert not run('other-owner',DesktopRenderer())['timings']['index_cache_hit'];rows.append({'name':'owner_isolation','status':'PASS'})
old=source.stat();data=bytearray(source.read_bytes());pos=data.find(b'Lavf');assert pos>=0
data[pos+3]=ord('F') if data[pos+3]!=ord('F') else ord('f');source.write_bytes(data);os.utime(source,ns=(old.st_atime_ns,old.st_mtime_ns))
assert not run('same-size-same-mtime-changed-content')['timings']['index_cache_hit'];rows.append({'name':'content_invalidation','status':'PASS'})
original=owner.render
def wrong(*args,**kwargs):
 m=original(*args,**kwargs)
 for s in m['probe']['streams']:
  if s['codec_type']=='video':s['nb_read_frames']='999'
 return m
with patch.object(owner,'render',wrong):
 try:run('bad-count')
 except ValueError as e:assert str(e)=='download_frame_mismatch'
 else:raise AssertionError('frame count ignored')
rows.append({'name':'final_count_enforced_on_cache_hit','status':'PASS'})
with patch.object(module,'probe',side_effect=AssertionError('redundant output probe')),patch.object(module,'capture',side_effect=AssertionError('redundant output decode')):
 run('renderer-verification-reused')
rows.append({'name':'no_duplicate_output_probe_or_decode','status':'PASS'})
def failed_decode(*a,**kw):
 result=original(*a,**kw);result['decode_exit']=1;return result
with patch.object(owner,'render',failed_decode):
 try:run('failed-renderer-decode')
 except ValueError as e:assert str(e)=='download_decode_failed'
 else:raise AssertionError('failed decode accepted')
rows.append({'name':'failed_renderer_decode_rejected','status':'PASS'})
(E/'results.json').write_text(json.dumps(rows,indent=2));print(E);print(rows)
