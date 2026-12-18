"""One timed visual layer and one music track; no user-supplied filter strings."""
from dataclasses import dataclass
from pathlib import Path
import math

@dataclass(frozen=True)
class VisualLayer:
    path:str
    start:float
    duration:float
    source_start:float=0
    x:float=.65
    y:float=.05
    width:float=.3
    height:float=.3
    photo:bool=False
    size:int=0
    mtime_ns:int=0

@dataclass(frozen=True)
class MusicLayer:
    path:str
    start:float
    duration:float
    source_start:float=0
    gain_db:float=-12
    fade_in:float=.25
    fade_out:float=.25
    size:int=0
    mtime_ns:int=0
    id:str=''
    lane_id:str=''
    link_id:str=''

@dataclass(frozen=True)
class Layers:
    visual:VisualLayer|None=None
    music:MusicLayer|None=None
    source_gain_db:float=0
    audio_tracks:tuple[MusicLayer,...]=()

    def audio_items(self):
        return ([('music',self.music)] if self.music else [])+[('audio_'+str(i),m) for i,m in enumerate(self.audio_tracks)]

    def items(self):
        return ([('visual',self.visual)] if self.visual else [])+self.audio_items()

    def validate(self,duration,*,duration_limit=None):
        # Capacity is governed by each renderer's resource policy, not an
        # arbitrary timeline length. Timing and media checks still apply.
        if not math.isfinite(duration) or duration<=0:raise ValueError('layers_timing_invalid')
        if duration_limit is not None and duration>duration_limit:raise ValueError('layers_sequence_duration_limit')
        if not math.isfinite(self.source_gain_db) or not -60<=self.source_gain_db<=0:raise ValueError('layers_gain_invalid')
        if len(self.audio_tracks)>32:raise ValueError('audio_track_limit_32')
        ids=[m.id for m in self.audio_tracks]
        if any(not i for i in ids) or len(set(ids))!=len(ids):raise ValueError('audio_track_identity_invalid')
        for _,item in self.items():
            if item is None:continue
            if any(not math.isfinite(v) for v in (item.start,item.duration,item.source_start)) or item.start<0 or item.source_start<0 or item.duration<.04 or item.start+item.duration>duration+.001:raise ValueError('layers_timing_invalid')
            if not Path(item.path).is_file():raise ValueError('layers_source_missing')
            stat=Path(item.path).stat()
            if item.size and (stat.st_size!=item.size or stat.st_mtime_ns!=item.mtime_ns):raise ValueError('layers_source_changed')
        if self.visual:
            v=self.visual
            if any(not math.isfinite(n) for n in (v.x,v.y,v.width,v.height)) or min(v.x,v.y)<0 or min(v.width,v.height)<.05 or v.x+v.width>1.000001 or v.y+v.height>1.000001:raise ValueError('layers_bounds_invalid')
        for _,m in self.audio_items():
            if not isinstance(m.link_id,str) or len(m.link_id)>64:raise ValueError('audio_link_invalid')
            if any(not math.isfinite(n) for n in (m.gain_db,m.fade_in,m.fade_out)) or not -60<=m.gain_db<=0 or min(m.fade_in,m.fade_out)<0 or m.fade_in+m.fade_out>m.duration:raise ValueError('layers_audio_invalid')

def inputs(layers,command,index,threads=2):
    indices={}
    for key,item in layers.items():
        if item:
            indices[key]=index;index+=1
            if key=='visual' and item.photo:command+=['-loop','1','-framerate','30']
            command+=['-threads',str(threads),'-protocol_whitelist','file,pipe','-i',item.path]
    return indices

def filters(layers,indices,width,height,duration,include_audio,pixel_format):
    graph=[]
    if layers.visual:
        v=layers.visual;w=max(2,int(width*v.width)//2*2);h=max(2,int(height*v.height)//2*2)
        # A transparent bounding box preserves logos and the source aspect ratio.
        graph.append(f'[{indices["visual"]}:v:0]trim=start={v.source_start:.9f}:duration={v.duration:.9f},setpts=PTS-STARTPTS+{v.start:.9f}/TB,scale={w}:{h}:force_original_aspect_ratio=decrease,format=rgba,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black@0,setsar=1[layer]')
        graph.append(f'[vbase][layer]overlay=x={int(width*v.x)}:y={int(height*v.y)}:eof_action=pass:repeatlast=0:shortest=0:enable=\'gte(t,{v.start:.9f})*lt(t,{v.start+v.duration:.9f})\',format={pixel_format}[vout]')
    else:graph.append('[vbase]null[vout]')
    if include_audio:
        graph.append(f'[abase]volume={layers.source_gain_db:.6f}dB[original]')
        audio=layers.audio_items()
        for key,m in audio:
            fade=''
            if m.fade_in:fade+=f',afade=t=in:st=0:d={m.fade_in:.9f}'
            if m.fade_out:fade+=f',afade=t=out:st={m.duration-m.fade_out:.9f}:d={m.fade_out:.9f}'
            graph.append(f'[{indices[key]}:a:0]atrim=start={m.source_start:.9f}:duration={m.duration:.9f},asetpts=PTS-STARTPTS,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume={m.gain_db:.6f}dB{fade},asetpts=PTS+{round(m.start*48000)}/48000/TB,aresample=48000:async=1:first_pts=0,apad,atrim=duration={duration:.9f}[{key}]')
        if audio:
            graph.append('[original]'+''.join(f'[{key}]' for key,_ in audio)+f'amix=inputs={1+len(audio)}:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.707945784:level=0:latency=1[alayer]')
        else:graph.append('[original]anull[alayer]')
    return graph
