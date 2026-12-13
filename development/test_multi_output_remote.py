"""One real inspection/prepared source and one durable queue for four formats."""
import os,sys,json
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/test-outputs/multi-output-remote';out.mkdir(parents=True,exist_ok=True)
from desktop_url_session import WorkspaceSession
from native_download_queue import DownloadQueue
from edit_engine import probe
queue=DownloadQueue(out/'queue')
session=WorkspaceSession('https://raw.githubusercontent.com/mdn/shared-assets/main/videos/flower.mp4')
try:
 session.start('inspect');assert session.done.wait(90);assert session.state=='completed',session.error
 metadata=session.metadata;res=next(r['value'] for r in metadata['quality']['resolutions'] if not r['locked'])
 values=dict(resolution=res,container='Auto',video_codec='Auto',audio_codec='Auto',fps=None,outputs=[dict(format=x) for x in ('MP3','WAV','MP4','MOV')])
 groups=[dict(name='HTTPS selection',time_cuts=[dict(start_seconds=.5,end_seconds=1.5),dict(start_seconds=3,end_seconds=4)])]
 with patch('native_download_queue.DownloadQueue',return_value=queue),patch.object(session,'prepare',wraps=session.prepare) as prepare,patch.object(queue,'add',wraps=queue.add) as add:
  session.start('export',values,groups,out);assert session.done.wait(90);assert session.state=='completed',session.error
  assert prepare.call_count==1 and add.call_count==1
 evidence=[]
 for item in session.result:
  data=probe(item['path']);duration=float(data['format']['duration']);assert abs(duration-2)<.2
  evidence.append(dict(name=Path(item['path']).name,duration=duration,codecs=[s['codec_name'] for s in data['streams']]))
 assert len(evidence)==4
 (out/'results.json').write_text(json.dumps(dict(status='PASS',source_inspections=1,source_preparations=1,queue_entries=1,outputs=evidence),indent=2))
 print('MULTI_OUTPUT_HTTPS_PASS',len(evidence),flush=True)
finally:session.close()
