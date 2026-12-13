"""Live CC BY Internet Archive source; no synthetic thumbnail replacement."""
import sys,json,hashlib
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from desktop_url_session import WorkspaceSession
from native_download_queue import DownloadQueue
from PIL import Image
import desktop_url_download
out=ROOT/'development/test-outputs/remote-thumbnail';out.mkdir(parents=True,exist_ok=True)
url='https://archive.org/details/BigBuckBunny_328'
s=WorkspaceSession(url);queue=DownloadQueue(out/'queue')
try:
 with patch('desktop_url_download.action',wraps=desktop_url_download.action) as action:
  s.start('inspect');assert s.done.wait(100),'inspection_timeout';assert s.state=='completed',s.error
  operations=[call.args[3] for call in action.call_args_list];assert operations==['inspect'],operations
 m=s.metadata;print('INSPECT',m.get('title'),m.get('duration'),m.get('extractor'),flush=True)
 assert m.get('title') and m.get('duration') and m.get('_thumbnail'),{k:v for k,v in m.items() if k in ('title','duration','thumbnail_unavailable','extractor')}
 cover=Path(m['_thumbnail']);info=json.loads(Path(m['_extractor_info']).read_text(encoding='utf-8'))
 with Image.open(cover) as im:original_size=im.size;original_pixels=im.convert('RGB').tobytes()
 values=dict(resolution=next(r['value'] for r in m['quality']['resolutions'] if not r['locked']),container='Auto',video_codec='Auto',audio_codec='Auto',fps=None,outputs=[dict(format='PNG')])
 with patch('native_download_queue.DownloadQueue',return_value=queue),patch.object(s,'prepare',wraps=s.prepare) as prepare,patch.object(queue,'add',wraps=queue.add) as add:
  s.start('export',values,[dict(name='unused',time_cuts=[])],out);assert s.done.wait(30);assert s.state=='completed',s.error
  assert prepare.call_count==0 and add.call_count==1
 target=Path(s.result[0]['path'])
 with Image.open(target) as im:
  assert im.format=='PNG' and im.size==original_size and im.convert('RGB').tobytes()==original_pixels
 from web.channel_media import best
 thumbnail_url=(best(info.get('thumbnails') or []) or {}).get('url') or info.get('thumbnail')
 result=dict(status='PASS',source=url,license='https://creativecommons.org/licenses/by/3.0/us/',synthetic=False,title=m['title'],duration=m['duration'],extractor=m['extractor'],thumbnail_url=thumbnail_url,dimensions=original_size,inspection_operations=operations,source_inspections=len(operations),video_prepare_calls=0,queue_entries=1,output=target.name,bytes=target.stat().st_size,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),visual_note='Provider thumbnail is nearly black; retrieval correctness is not poster quality acceptance.')
 (out/'results.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
finally:s.close()
