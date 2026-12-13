"""Measured pairwise coverage of four independent conversion settings."""
import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
temp=tempfile.TemporaryDirectory(prefix='scs-pairwise-')
out=Path(temp.name)
os.environ.update(SCS_ENV='local',SCS_WEB_DATA=str(out/'web'),SCS_DATA_DIR=str(out/'data'))
from runtime_paths import media_engine
from fastapi.testclient import TestClient
from web import server

dimensions=[('MP4','MOV','MKV','WebM'),('none','bitrate','target'),('original','down','odd'),('audio','silent')]
candidates=list(itertools.product(*dimensions))
def pairs(row):
    return {(i,row[i],j,row[j]) for i in range(len(row)) for j in range(i+1,len(row))}
uncovered=set().union(*(pairs(row) for row in candidates))
total=len(uncovered);selected=[]
while uncovered:
    best=max(candidates,key=lambda row:len(pairs(row)&uncovered))
    selected.append(best);uncovered-=pairs(best);candidates.remove(best)

def command(args):
    p=subprocess.run(args,capture_output=True,timeout=30)
    assert p.returncode==0,p.stderr.decode(errors='replace')
    return p.stdout
ff=media_engine('ffmpeg');fp=media_engine('ffprobe');sources={}
for kind in dimensions[-1]:
    path=out/(kind+'.avi')
    args=[ff,'-v','error','-f','lavfi','-i','testsrc2=s=160x90:r=10:d=0.6']
    if kind=='audio':args+=['-f','lavfi','-i','sine=r=48000:d=0.6','-c:a','pcm_s16le']
    command(args+['-c:v','rawvideo','-pix_fmt','yuv420p',str(path)])
    sources[kind]=(path,hashlib.sha256(path.read_bytes()).hexdigest())
rows=[]
with TestClient(server.app) as client:
    client.headers['x-scs-csrf']=client.post('/api/session').json()['csrf']
    uploads={kind:client.post('/api/uploads',content=path.read_bytes()).json()['upload_id'] for kind,(path,_) in sources.items()}
    for index,(container,compression,resize,kind) in enumerate(selected):
        body=dict(upload_id=uploads[kind],kind='video',format=container,
                  video_codec='VP9' if container=='WebM' else 'H.264',
                  audio_codec='Opus' if container=='WebM' else 'AAC',
                  compression=compression,bitrate_kbps=300,audio_bitrate=96)
        if compression=='target':body['target_mb']=0.05
        if resize!='original':body['resize']=dict(width=80,height=46) if resize=='down' else dict(width=81,height=47)
        response=client.post('/api/convert',json=body)
        if container=='WebM' and compression=='target':
            assert response.status_code==422,(body,response.text)
            assert response.json()['detail']=='unsupported_conversion'
            rows.append(dict(settings=[container,compression,resize,kind],status='EXPECTED_REJECTION',reason='target compression requires H.264'))
            continue
        assert response.status_code==202,(body,response.text)
        jid=response.json()['id'];end=time.monotonic()+30
        while time.monotonic()<end:
            job=client.get('/api/jobs/'+jid).json()
            if job['state'] not in ('queued','running'):break
            time.sleep(.03)
        assert job['state']=='completed',(body,job)
        result=client.get('/api/jobs/'+jid+'/result');assert result.status_code==200
        path=out/(str(index)+'.'+container.lower());path.write_bytes(result.content)
        meta=json.loads(command([fp,'-v','error','-show_streams','-show_format','-of','json',str(path)]))
        streams=meta['streams'];video=next(s for s in streams if s['codec_type']=='video')
        assert any(s['codec_type']=='audio' for s in streams)==(kind=='audio')
        assert video['codec_name']==('vp9' if container=='WebM' else 'h264')
        from media_resize import resolve_resize
        expected=(160,90) if resize=='original' else resolve_resize(160,90,body['resize'],video=True)
        assert (video['width'],video['height'])==expected
        assert abs(float(meta['format']['duration'])-.6)<.15
        command([ff,'-v','error','-xerror','-i',str(path),'-f','null','-'])
        rows.append(dict(settings=[container,compression,resize,kind],status='PASS',bytes=len(result.content),size=expected,duration=meta['format']['duration']))
        client.delete('/api/jobs/'+jid)
for path,digest in sources.values():assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
report=dict(cartesian_rows=72,valid_cartesian_rows=66,selected_rows=len(selected),possible_pairs=total,covered_pairs=len(set().union(*(pairs(row) for row in selected))),rows=rows)
(ROOT.parent/'audit-evidence'/'pairwise.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report),flush=True)
