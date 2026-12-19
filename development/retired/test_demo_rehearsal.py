"""End-to-end rehearsal using the retained original demo media."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import prepare_demo_media as media

state=tempfile.TemporaryDirectory(prefix='scs-demo-rehearsal-')
os.environ.update(SCS_ENV='local',SCS_WEB_DATA=str(Path(state.name)/'web'),SCS_DATA_DIR=str(Path(state.name)/'data'))
from fastapi.testclient import TestClient
from web import server
from PIL import Image
rows=[]
with TestClient(server.app) as client:
    client.headers['x-scs-csrf']=client.post('/api/session').json()['csrf']
    uploads={kind:client.post('/api/uploads',content=path.read_bytes()).json()['upload_id'] for kind,path in [('video',media.video),('photo',media.photo),('audio',media.audio)]}
    cases=[('Converted video.mov','video','/api/convert',dict(kind='video',format='MOV'),6),
           ('Compressed video 200 KB.mp4','video','/api/convert',dict(kind='video',format='MP4',compression='target',target_mb=.2,audio_bitrate=96),6),
           ('Joined two cuts.mp4','video','/api/jobs',dict(operation='cuts',time_cuts=[dict(start_seconds=1,end_seconds=2),dict(start_seconds=4,end_seconds=5)]),2),
           ('Photo below 1 MB.jpg','photo','/api/convert',dict(kind='photo',format='JPEG',compression='target',target_mb=1,quality=95,lossless=False),None),
           ('Converted audio.mp3','audio','/api/convert',dict(kind='audio',format='MP3'),6)]
    for name,kind,route,options,duration in cases:
        response=client.post(route,json=dict(upload_id=uploads[kind],**options));assert response.status_code==202,response.text
        jid=response.json()['id'];end=time.monotonic()+45
        while time.monotonic()<end:
            job=client.get('/api/jobs/'+jid).json()
            if job['state'] not in ('queued','running'):break
            time.sleep(.03)
        assert job['state']=='completed',job
        result=client.get('/api/jobs/'+jid+'/result');assert result.status_code==200
        output=media.out/name;output.write_bytes(result.content)
        row=dict(name=name,bytes=len(result.content),status='PASS')
        if duration is not None:
            decoded=subprocess.run([media.media_engine('ffmpeg'),'-v','error','-xerror','-i',str(output),'-f','null','-'],capture_output=True,timeout=30)
            assert decoded.returncode==0,decoded.stderr
            meta=json.loads(subprocess.check_output([media.media_engine('ffprobe'),'-v','error','-show_format','-of','json',str(output)]))
            row['duration']=float(meta['format']['duration']);assert abs(row['duration']-duration)<.15
        else:
            with Image.open(output) as image:image.load();assert image.size==(1400,1400)
            assert len(result.content)<=1_000_000
        if 'Compressed' in name:assert len(result.content)<media.video.stat().st_size
        rows.append(row)
(media.out/'verified-results.json').write_text(json.dumps(rows,indent=2))
print(json.dumps(rows),flush=True)
