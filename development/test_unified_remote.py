"""Real public network fixture; never a user's URL or cookie profile."""
import os,sys,json,time,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/test-outputs/unified-acceptance/remote';out.mkdir(parents=True,exist_ok=True)
os.environ.update(LOCALAPPDATA=str(out/'local'),APPDATA=str(out/'roaming'),SCS_DEV_STATE_DIR=str(out/'state'))
from desktop_url_session import WorkspaceSession
from desktop_media_download import AssetJob
from edit_engine import probe
url='https://raw.githubusercontent.com/mdn/shared-assets/main/videos/flower.mp4'
rows=[]
def wait(session):
 if not session.done.wait(80):session.cancel();raise TimeoutError('public fixture exceeded 80 seconds')
 if session.state!='completed':raise RuntimeError(session.error)
try:
 s=WorkspaceSession(url).start('inspect');wait(s)
 rows.append({'case':'remote_metadata','status':'PASS','metadata':s.metadata})
 r=next(x['value'] for x in s.metadata['quality']['resolutions'] if not x['locked'])
 values=dict(resolution=r,container='Auto',fps=None,video_codec='Auto',audio_codec='Auto')
 for name,cuts in [('full',[]),('cut',[{'start_seconds':0,'end_seconds':1}])]:
  s.start('export',values,[{'name':name,'time_cuts':cuts}],out);wait(s)
  result=Path(s.result[0]['path']);meta=probe(result)
  rows.append({'case':'remote_'+name,'status':'PASS','bytes':result.stat().st_size,'sha256':hashlib.sha256(result.read_bytes()).hexdigest(),'probe':meta})
 a=AssetJob(url,'audio','MP3',out).start();wait(a)
 rows.append({'case':'remote_audio','status':'PASS','probe':probe(a.result)})
 image='https://raw.githubusercontent.com/mdn/shared-assets/main/images/examples/balloon-small.jpg'
 a=AssetJob(image,'artwork','PNG',out).start();wait(a)
 rows.append({'case':'remote_direct_image','status':'PASS','bytes':a.result.stat().st_size})
except Exception as exc:
 rows.append({'case':'failure','type':type(exc).__name__,'error':str(exc),'status':'FAIL'})
finally:
 if 's' in globals():s.close()
 (out/'results.json').write_text(json.dumps({'source':url,'license':'https://github.com/mdn/shared-assets/blob/main/LICENSE.md','scope':'Real public HTTPS, no cookies, no mocked transport','rows':rows},indent=2))
 print(json.dumps([{'case':r['case'],'status':r['status'],'error':r.get('error')} for r in rows]),flush=True)
 if any(x['status']=='FAIL' for x in rows):raise SystemExit(1)
