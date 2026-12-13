"""Immutable local edit plan. Frame intervals are [start, end), never FPS estimates."""
from dataclasses import dataclass, field
from pathlib import Path
import math
from audio_processing import AudioSettings
from edit_layers import Layers

@dataclass(frozen=True)
class EditSource:
    id: str
    path: str
    pts: tuple[float, ...]
    end_pts: float
    width: int
    height: int
    has_audio: bool
    video_codec: str = ''
    fps_label: str = ''
    size: int = 0
    mtime_ns: int = 0

    def boundary(self,index):
        if not 0<=index<=len(self.pts):raise ValueError('Frame boundary out of range')
        return self.end_pts if index==len(self.pts) else self.pts[index]

    def validate(self):
        if not self.pts or not all(math.isfinite(p) for p in (*self.pts,self.end_pts)):
            raise ValueError('Missing finite frame timestamps')
        if any(b<=a for a,b in zip(self.pts,self.pts[1:])) or self.end_pts<=self.pts[-1]:
            raise ValueError('Frame timestamps must increase strictly')
        stat=Path(self.path).stat()
        if self.size and (stat.st_size!=self.size or stat.st_mtime_ns!=self.mtime_ns):
            raise ValueError('Source file changed after indexing')

@dataclass(frozen=True)
class EditClip:
    source_id: str
    start_frame: int
    end_frame: int
    text: str = ''
    audio_muted: bool = False
    link_id: str = ''
    audio_settings: AudioSettings | None = None

@dataclass(frozen=True)
class EditOutput:
    container: str = 'MP4'
    video_codec: str = 'H.264'
    audio_codec: str = 'AAC'
    audio_bitrate: int = 192
    video_bitrate: int = 8000
    width: int | None = None
    height: int | None = None
    audio_settings: AudioSettings = field(default_factory=AudioSettings)
    # Desktop defaults remain unchanged; pure silent web conversion opts out.
    include_audio: bool = True
    resize_mode: str = 'pad'
    frame_rate: str | None = None

@dataclass(frozen=True)
class EditPlan:
    sources: tuple[EditSource, ...]
    clips: tuple[EditClip, ...]
    output: EditOutput = field(default_factory=EditOutput)
    layers: Layers | None = None

    def source(self,id):
        for source in self.sources:
            if source.id==id:return source
        raise ValueError('Unknown source identity')
    def duration(self):return sum(self.source(c.source_id).boundary(c.end_frame)-self.source(c.source_id).boundary(c.start_frame) for c in self.clips)
    def validate(self,*,layer_duration_limit=None):
        if not self.clips:raise ValueError('Sequence is empty')
        if self.layers is not None:
            self.layers.validate(self.duration(),duration_limit=layer_duration_limit)
            if (self.output.width or self.sources[0].width)*(self.output.height or self.sources[0].height)>2_073_600:raise ValueError('layers_canvas_limit_1080p')
        if self.sources:
            pixels=(self.output.width or self.sources[0].width)*(self.output.height or self.sources[0].height)
            if len({c.text for c in self.clips if c.text})*pixels>64*1024**2:raise ValueError('Caption pixel budget exceeded')
        self.output.audio_settings.snapshot()
        from edit_cadence import rate
        rate(self.output.frame_rate)
        if self.output.resize_mode not in ('fit', 'pad', 'crop', 'stretch'):raise ValueError('resize_mode_invalid')
        if len({s.id for s in self.sources})!=len(self.sources):raise ValueError('Duplicate source identity')
        for s in self.sources:s.validate()
        for c in self.clips:
            if c.audio_settings is not None:c.audio_settings.snapshot()
            if not isinstance(c.link_id,str) or len(c.link_id)>64:raise ValueError('Invalid clip link')
            if type(c.audio_muted) is not bool:raise ValueError('Invalid audio mute state')
            if not isinstance(c.text,str) or len(c.text)>500 or c.text.count('\n')>3 or any(ord(x)<32 and x!='\n' for x in c.text):raise ValueError('Invalid clip text')
            s=self.source(c.source_id)
            if type(c.start_frame) is not int or type(c.end_frame) is not int:raise ValueError('Frame boundaries must be integers')
            if not 0<=c.start_frame<c.end_frame<=len(s.pts):raise ValueError('Invalid inclusive/exclusive frame interval')
        if self.output.video_bitrate<=0:raise ValueError('Video bitrate must be positive')
        if self.output.audio_bitrate not in (0,48,96,128,192,256,320):raise ValueError('Unsupported audio bitrate')
        for value in (self.output.width,self.output.height):
            if value is not None and (value<2 or value%2):raise ValueError('Canvas dimensions must be positive even numbers')

