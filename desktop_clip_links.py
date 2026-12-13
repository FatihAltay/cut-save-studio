"""Linked selection over the existing contiguous video sequence and audio clips."""
from dataclasses import replace
import uuid
from edit_layers import Layers

class ClipLinks:
    def link_members(self,link):
        if not link:return set()
        return {('video',i) for i,c in enumerate(self.clips) if c.link_id==link}|{('audio',a['id']) for a in self.audio_entries() if a.get('link_id')==link}

    def member_link(self,ref):
        kind,key=ref
        if kind=='video':return self.clips[key].link_id if 0<=key<len(self.clips) else ''
        return next((a.get('link_id','') for a in self.audio_entries() if a['id']==key),'')

    def commit_link_state(self,clips,tracks):
        """Metadata/timing only: reuse validated media, never probe or decode on drag."""
        if self.busy or self.proxy_busy:return False
        config=self.audio_config();config['audio_tracks']=tracks
        existing={a.id or 'legacy-music':a for _,a in self.native_layers.audio_items()} if self.native_layers else {}
        audio=tuple(replace(existing[a['id']],start=a['start'],link_id=a.get('link_id','')) for a in tracks)
        layers=replace(self.native_layers or Layers(),music=None,audio_tracks=audio)
        plan=replace(self.plan(),clips=tuple(clips),layers=layers)
        try:plan.validate(layer_duration_limit=None)
        except (ValueError,OSError) as exc:
            self.status.configure(text=str(exc));return False
        self.edits.commit(clips,force=True)
        self.layer_config=config;self.native_layers=layers;self.proxy_key=None
        self.refresh_sequence()
        return True

    def link_selection(self,unlink=False):
        if self.busy or self.proxy_busy:return
        tl=self.final_timeline;refs=set(tl.selection)
        if not refs:return
        for ref in list(refs):refs.update(self.link_members(self.member_link(ref)))
        if not unlink and len(refs)<2:
            self.status.configure(text='Ctrl ile en az iki parÃ§a seÃ§in.');return
        indices=sorted(key for kind,key in refs if kind=='video')
        # V1 has no gaps; a linked video block must remain contiguous.
        if not unlink and indices and indices!=list(range(indices[0],indices[-1]+1)):
            self.status.configure(text='BaÄŸlanacak video parÃ§alarÄ± yan yana olmalÄ±.');return
        group='' if unlink else uuid.uuid4().hex
        clips=[replace(c,link_id=group) if ('video',i) in refs else c for i,c in enumerate(self.clips)]
        tracks=[dict(a,link_id=group) if ('audio',a['id']) in refs else a for a in self.audio_entries()]
        if self.commit_link_state(clips,tracks):tl.selection=refs;tl.draw()

    def move_linked_video(self,index,destination):
        """Move a contiguous video group; all linked audio retains its offset."""
        clips=self.clips;group=clips[index].link_id
        indices=[i for i,c in enumerate(clips) if group and c.link_id==group] or [index]
        if indices!=list(range(indices[0],indices[-1]+1)):
            self.status.configure(text='BaÄŸlantÄ±yÄ± kaldÄ±rÄ±p parÃ§alarÄ± yeniden dÃ¼zenleyin.');return True
        block=[clips[i] for i in indices];remaining=[c for i,c in enumerate(clips) if i not in indices]
        # destination is the selected clip's final slot, as in SequenceEdits.move.
        slot=max(0,min(destination-(index-indices[0]),len(remaining)))
        if 0<slot<len(remaining) and remaining[slot-1].link_id and remaining[slot-1].link_id==remaining[slot].link_id:
            self.status.configure(text='BaÄŸlÄ± grubun arasÄ±na parÃ§a yerleÅŸtirilemez.');return True
        reordered=remaining[:slot]+block+remaining[slot:]
        if reordered==clips:return True
        old_starts={i:a for i,a,b in self.edits.spans()}
        starts=[];t=0.
        for c in reordered:
            starts.append(t);s=self.edits.sources[c.source_id];t+=s.boundary(c.end_frame)-s.boundary(c.start_frame)
        # Every linked group affected by ripple ordering follows its video anchor.
        deltas={}
        for i,c in enumerate(clips):
            if c.link_id and c.link_id not in deltas:
                new=next(j for j,v in enumerate(reordered) if v is c)
                deltas[c.link_id]=starts[new]-old_starts[i]
        tracks=[dict(a,start=a['start']+deltas.get(a.get('link_id',''),0.)) for a in self.audio_entries()]
        if any(a['start']<0 or a['start']+a['duration']>t+.001 for a in tracks):
            self.status.configure(text='BaÄŸlÄ± ses timeline sÄ±nÄ±rÄ±nÄ± aÅŸÄ±yor; Ã¶nce baÄŸlantÄ±yÄ± kaldÄ±rÄ±n.');return True
        if not self.commit_link_state(reordered,tracks):return True
        self.final_timeline.selected=slot+(index-indices[0]);self.final_timeline.selection=self.link_members(group) if group else {('video',self.final_timeline.selected)}
        self.final_timeline.draw();return True

    def move_linked_audio(self,original,value):
        group=original.get('link_id','')
        if not group:return False
        videos=[i for i,c in enumerate(self.clips) if c.link_id==group]
        if videos:
            delta=value['start']-original['start'];spans=list(self.edits.spans())
            desired=spans[videos[0]][1]+delta
            destination=min(range(len(spans)),key=lambda i:abs(spans[i][1]-desired))
            return self.move_linked_video(videos[0],destination)
        tracks=self.audio_entries();members=[a for a in tracks if a.get('link_id')==group]
        delta=value['start']-original['start']
        delta=max(-min(a['start'] for a in members),min(delta,self.final_timeline.total()-max(a['start']+a['duration'] for a in members)))
        self.commit_link_state(self.clips,[dict(a,start=a['start']+delta) if a.get('link_id')==group else a for a in tracks])
        return True

    def linked_edit_guard(self,ref):
        if self.member_link(ref):
            self.status.configure(text='Kesme, kÄ±saltma veya silme iÃ§in Ã¶nce baÄŸlantÄ±yÄ± kaldÄ±rÄ±n.')
            return True
        return False
