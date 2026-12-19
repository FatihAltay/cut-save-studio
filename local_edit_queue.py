"""Native edit checkpoints. A cancelled/crashed encode restarts, never appends bytes."""
from dataclasses import asdict, replace
from pathlib import Path
import hashlib,json,os,threading,time,uuid
from audio_processing import AudioSettings
from edit_models import EditSource,EditClip,EditOutput,EditPlan
from edit_engine import RenderCancelled

class LocalEditQueue:
    def __init__(self,root):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.lock=threading.Lock();self.active=set()
    @staticmethod
    def digest(path):
        with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
    def save(self,record):
        path=self.root/(record['id']+'.json');tmp=path.with_suffix('.tmp')
        with tmp.open('w',encoding='utf-8') as f:
            json.dump(record,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
        # Windows readers can briefly deny rename even after the new data is fsynced.
        # Keep the old file intact; persistent permission errors still propagate.
        for attempt in range(6):
            try:
                os.replace(tmp,path);break
            except PermissionError as exc:
                if os.name!='nt' or getattr(exc,'winerror',None) not in (5,32,33) or attempt==5:raise
                time.sleep(.01*(2**attempt))
    def add(self,plan,folder):
        # Queue only sources used by clips. Unused library sources can contain a
        # very large PTS index and must not inflate every export checkpoint.
        # Preserve the original implicit canvas before removing its first source.
        if len({s.id for s in plan.sources}) != len(plan.sources):
            raise ValueError('Duplicate source identity')
        used={clip.source_id for clip in plan.clips}
        sources=tuple(source for source in plan.sources if source.id in used)
        output=plan.output
        if plan.sources and sources and plan.sources[0] is not sources[0]:
            first=plan.sources[0]
            output=replace(output, width=output.width or first.width+(first.width%2),
                           height=output.height or first.height+(first.height%2))
        plan=replace(plan,sources=sources,output=output)
        plan.validate(layer_duration_limit=None)
        if len(self.pending())>=64:raise ValueError('native_queue_limit_64')
        row={'id':uuid.uuid4().hex,'state':'queued','plan':asdict(plan),'folder':str(Path(folder).resolve()),'updated':time.time(),
             'hashes':{s.id:self.digest(s.path) for s in plan.sources}}
        if plan.layers:
            row['layer_hashes']={key:self.digest(item.path) for key,item in plan.layers.items()}
        if len(json.dumps(row))>16*1024**2:raise ValueError('native_queue_metadata_limit')
        with self.lock:self.save(row)
        return row['id']
    def pending(self):
        rows=[]
        for path in self.root.glob('*.json'):
            try:
                if path.stat().st_size>16*1024**2:continue
                row=json.loads(path.read_text(encoding='utf-8'))
                if row['state'] in ('queued','running','interrupted','failed','cancelled'):rows.append(row)
            except (OSError,ValueError,KeyError):continue
        return rows
    def run(self,jid,renderer,progress):
        if len(jid)!=32 or any(c not in '0123456789abcdef' for c in jid):raise ValueError('invalid_queue_identity')
        handle=(self.root/(jid+'.lock')).open('a+b')
        try:
            if os.name=='nt':
                import msvcrt
                handle.seek(0);handle.write(b'0');handle.flush();handle.seek(0)
                try:msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
                except OSError:raise ValueError('queue_job_busy')
            else:
                import fcntl
                try:fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except OSError:raise ValueError('queue_job_busy')
            return self._run_locked(jid,renderer,progress)
        finally:handle.close()
    def _run_locked(self,jid,renderer,progress):
        if len(jid)!=32 or any(c not in '0123456789abcdef' for c in jid):raise ValueError('invalid_queue_identity')
        with self.lock:
            if jid in self.active:raise ValueError('queue_job_busy')
            row=json.loads((self.root/(jid+'.json')).read_text(encoding='utf-8'))
            if row['state']=='completed':raise ValueError('queue_job_completed')
            self.active.add(jid)
        try:
            raw=row['plan'];output=dict(raw['output']);output['audio_settings']=AudioSettings(**output['audio_settings'])
            layers=None
            if raw.get('layers'):
                from edit_layers import Layers,VisualLayer,MusicLayer
                data=raw['layers'];layers=Layers(VisualLayer(**data['visual']) if data.get('visual') else None,MusicLayer(**data['music']) if data.get('music') else None,data.get('source_gain_db',0),tuple(MusicLayer(**m) for m in data.get('audio_tracks',[])))
                for key,item in layers.items():
                    if item and self.digest(item.path)!=row.get('layer_hashes',{}).get(key):raise ValueError('queue_layer_source_changed')
            plan=EditPlan(tuple(EditSource(**s) for s in raw['sources']),tuple(EditClip(**{**c,'audio_settings':AudioSettings(**c['audio_settings']) if c.get('audio_settings') else None}) for c in raw['clips']),EditOutput(**output),layers)
            plan.validate(layer_duration_limit=None)
            for source in plan.sources:
                if renderer.cancelled.is_set():raise RenderCancelled()
                if self.digest(source.path)!=row['hashes'][source.id]:raise ValueError('queue_source_changed')
            if not Path(row['folder']).is_dir():raise ValueError('queue_output_folder_missing')
            from desktop_quota import accept_source
            for source in plan.sources:accept_source(source.path)
            if plan.layers:
                for key,layer in plan.layers.items():
                    if layer:accept_source(layer.path)
            row.update(state='running',updated=time.time());self.save(row)
            result=renderer.render(plan,row['folder'],'recovered-edit',progress)
            row.update(state='completed',result=str(result['path']),updated=time.time());self.save(row)
            return result
        except RenderCancelled:
            row.update(state='interrupted',updated=time.time());self.save(row);raise
        except Exception:
            row.update(state='failed',updated=time.time());self.save(row);raise
        finally:
            with self.lock:self.active.discard(jid)
