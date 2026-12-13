"""Validated, session-owned layers; capacity is enforced by the web worker."""
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,model_validator
from edit_layers import Layers,VisualLayer,MusicLayer

class Timing(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    start:float=Field(default=0,ge=0,strict=True)
    duration:float=Field(ge=.04,strict=True)
    source_start:float=Field(default=0,ge=0,strict=True)

class Visual(Timing):
    upload_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    x:float=Field(default=.65,ge=0,le=.95,strict=True)
    y:float=Field(default=.05,ge=0,le=.95,strict=True)
    width:float=Field(default=.3,ge=.05,le=1,strict=True)
    height:float=Field(default=.3,ge=.05,le=1,strict=True)
    @model_validator(mode='after')
    def bounds(self):
        if self.x+self.width>1.000001 or self.y+self.height>1.000001:raise ValueError('layers_bounds_invalid')
        return self

class Music(Timing):
    upload_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    gain_db:float=Field(default=-12,ge=-60,le=0,strict=True)
    fade_in:float=Field(default=.25,ge=0,strict=True)
    fade_out:float=Field(default=.25,ge=0,strict=True)
    @model_validator(mode='after')
    def fades(self):
        if self.fade_in+self.fade_out>self.duration:raise ValueError('layers_fade_invalid')
        return self

class LayerSpec(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    visual:Visual|None=None
    music:Music|None=None
    source_gain_db:float=Field(default=0,ge=-60,le=0,strict=True)

class Asset(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    name:str=Field(max_length=4096)
    size:int=Field(gt=0,le=10_000_000_000,strict=True)
    sha256:str=Field(pattern=r'^[a-f0-9]{64}$')
    kind:Literal['photo','video','audio']
    duration:float=Field(ge=0,strict=True)

def metadata(raw):
    if not isinstance(raw,dict) or set(raw)-{'visual','music','source_gain_db'}:raise ValueError('invalid_layers')
    checked={'source_gain_db':raw.get('source_gain_db',0)};result={}
    for key in ('visual','music'):
        item=raw.get(key)
        if item is None:continue
        if not isinstance(item,dict) or 'asset' not in item or 'upload_id' in item:raise ValueError('invalid_layers')
        asset=Asset.model_validate(item['asset'])
        if (key=='music')!=(asset.kind=='audio'):raise ValueError('layers_source_type')
        checked[key]={**{k:v for k,v in item.items() if k!='asset'},'upload_id':'0'*32}
        result[key]={**{k:v for k,v in item.items() if k!='asset'},'asset':asset.model_dump()}
    LayerSpec.model_validate(checked)
    return {**result,'source_gain_db':checked['source_gain_db']}

def resolve(spec,owned,folder,owner,total):
    import json,math
    from PIL import Image,ImageOps
    from edit_engine import capture
    from web.media import inspect,exact_source
    from web.conversion_capabilities import AUDIO_DEMUXERS
    from runtime_paths import media_engine
    visual=music=None
    for key,model in (('visual',spec.visual),('music',spec.music)):
        if not model:continue
        item=owned[key];path=item['path'];values=model.model_dump(exclude={'upload_id'})
        if key=='visual':
            if item['kind']=='photo':
                if model.source_start:raise ValueError('layers_photo_source_start')
                with Image.open(path) as im:
                    if im.width*im.height>8_388_608 or getattr(im,'n_frames',1)!=1:raise ValueError('layers_image_budget')
                    rgba=ImageOps.exif_transpose(im).convert('RGBA');path=folder/'visual-layer.png';rgba.save(path)
                visual=VisualLayer(str(path),**values,photo=True)
            elif item['kind']=='video':
                info=inspect(path,owner)
                source=exact_source(path,owner,info)
                if model.source_start+model.duration>source.end_pts-source.pts[0]+.001:raise ValueError('layers_source_too_short')
                values['source_start']+=source.pts[0]
                visual=VisualLayer(str(path),**values)
            else:raise ValueError('layers_source_type')
        else:
            if item['kind']!='audio':raise ValueError('layers_source_type')
            data=capture([media_engine('ffprobe'),'-v','error','-protocol_whitelist','file,pipe','-format_whitelist',AUDIO_DEMUXERS,'-show_streams','-show_format','-of','json',str(path)],owner)
            if data.returncode:raise ValueError('layers_audio_invalid')
            info=json.loads(data.stdout);streams=[s for s in info['streams'] if s['codec_type']=='audio'];duration=float(info['format'].get('duration',0))
            if len(streams)!=1 or not math.isfinite(duration) or duration<=0 or model.source_start+model.duration>duration+.001:raise ValueError('layers_audio_duration')
            music=MusicLayer(str(path),**values)
    from dataclasses import replace
    from pathlib import Path
    def stamp(item):
        if item is None:return None
        stat=Path(item.path).stat();return replace(item,size=stat.st_size,mtime_ns=stat.st_mtime_ns)
    result=Layers(stamp(visual),stamp(music),spec.source_gain_db);result.validate(total);return result

