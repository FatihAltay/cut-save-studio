"""Modern independent audio lanes, stable identities and shared render model."""
import copy,uuid
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog

class AudioTracks:
    def audio_entries(self):
        config=self.layer_config or {}
        return ([dict(config['music'],id='legacy-music')] if config.get('music') else [])+list(config.get('audio_tracks',[]))

    def audio_lane_rows(self):
        lanes=[];rows=[]
        for item in self.audio_entries():
            lane=item.get('lane_id',item['id'])
            if lane not in lanes:lanes.append(lane)
            rows.append((lanes.index(lane),item))
        return rows

    def audio_config(self):
        config=copy.deepcopy(self.layer_config or {'source_gain_db':0,'canvas':'İlk kaynak'})
        config.setdefault('canvas','İlk kaynak')
        config['audio_tracks']=copy.deepcopy(self.audio_entries());config.pop('music',None)
        return config

    def audio_snapshot(self):
        return copy.deepcopy(self.layer_config),self.native_layers,self.layer_canvas,dict(getattr(self,'audio_durations',{}))

    def restore_audio(self,state):
        self.layer_config,self.native_layers,self.layer_canvas,self.audio_durations=state
        self.final_timeline.selected_audio=None
        self.proxy_key=None

    def add_audio(self,paths=None):
        if self.busy or self.proxy_busy or not self.clips:return
        if paths is None:paths=filedialog.askopenfilenames(parent=self,title='Ses dosyaları',filetypes=[('Ses','*.wav *.flac *.mp3 *.m4a *.aac *.ogg *.opus')])
        if not paths:return
        from runtime_paths import media_engine
        from edit_engine import capture
        import json,math
        config=self.audio_config()
        if len(config['audio_tracks'])+len(paths)>32:self.status.configure(text='En fazla 32 ses klibi eklenebilir.');return
        self.busy=True
        from edit_engine import EditRenderer
        self.renderer=EditRenderer();owner=self.renderer;duration=self.plan().duration()
        self.cancel_button.configure(state='normal')
        def work():
            for path in paths:
                result=capture([media_engine('ffprobe'),'-v','error','-protocol_whitelist','file,pipe','-show_format','-of','json',str(path)],owner)
                if result.returncode:raise ValueError('Ses dosyası okunamadı.')
                length=float(json.loads(result.stdout)['format']['duration'])
                if not math.isfinite(length) or length<.04:raise ValueError('Ses süresi geçersiz.')
                config['audio_tracks'].append(dict(id=uuid.uuid4().hex,path=str(Path(path).resolve()),start=0.,source_start=0.,duration=min(length,duration),gain_db=0.,fade_in=0.,fade_out=0.))
            return config
        self._run('audio_add',None,work)

    def detach_audio(self):
        if self.busy or self.proxy_busy:return
        index=self.final_timeline.selected
        if index is None:return
        clip=self.clips[index];source=self.edits.sources[clip.source_id]
        if not source.has_audio or clip.audio_muted:return
        _,start,end=self.final_timeline.spans()[index]
        config=self.audio_config()
        config['audio_tracks'].append(dict(id=uuid.uuid4().hex,path=source.path,start=start,duration=end-start,source_start=source.boundary(clip.start_frame),gain_db=0.,fade_in=0.,fade_out=0.))
        self.pending_audio_clips=tuple(replace(c,audio_muted=True) if i==index else c for i,c in enumerate(self.clips))
        self.apply_layers(config,None)

    def update_audio(self,value):
        config=self.audio_config();config['audio_tracks']=[dict(value) if t['id']==value['id'] else t for t in config['audio_tracks']]
        self.apply_layers(config,None)

    def split_audio(self):
        item=self.final_timeline.audio_track();position=self.final_timeline.position
        if not item or not item['start']+.04<=position<=item['start']+item['duration']-.04:return
        config=self.audio_config();offset=position-item['start'];tracks=[]
        for t in config['audio_tracks']:
            if t['id']!=item['id']:tracks.append(t);continue
            t=dict(t,lane_id=t.get('lane_id',t['id']))
            tracks.extend([dict(t,duration=offset,fade_out=0.,fade_in=min(t['fade_in'],offset)),dict(t,id=uuid.uuid4().hex,start=position,source_start=t['source_start']+offset,duration=t['duration']-offset,fade_in=0.,fade_out=min(t['fade_out'],t['duration']-offset))])
        config['audio_tracks']=tracks;self.apply_layers(config,None)

    def delete_audio(self):
        config=self.audio_config();config['audio_tracks']=[t for t in config['audio_tracks'] if t['id']!=self.final_timeline.selected_audio];self.apply_layers(config,None)

    def audio_gain(self):
        item=self.final_timeline.audio_track()
        if not item or self.busy:return
        self.final_timeline.show_gain_editor()
