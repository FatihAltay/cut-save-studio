"""Single-source conversion; never accepts sequence/cut fields."""
import json
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,field_validator
from media_resize import validate_resize
from fastapi import HTTPException,Request
from fastapi.responses import JSONResponse
from web.output_policy import conversion_quote
from web.audio_target import audio_target_budget, POLICY as AUDIO_TARGET_POLICY
from web.storage_capacity import capacity_for, processing_budget, DEFAULT_PROCESSING_BASE
from edit_engine import capture,probe
from runtime_paths import media_engine
from web.limits import check_size,MAX_PIXELS

from web.conversion_capabilities import AUDIO, PHOTO, AUDIO_DEMUXERS, available
class ConvertSpec(BaseModel):
    model_config=ConfigDict(extra='forbid')
    operation:Literal['convert']='convert'
    upload_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    kind:Literal['video','audio','photo']='video'
    format:str='MP4'
    video_codec:str='H.264'
    audio_codec:str='AAC'
    audio_bitrate: Literal[0,48,96,128,192,256,320]=192
    bitrate_kbps:int=Field(default=4000,ge=100,le=20000)
    compression:Literal['none','bitrate','target']='none'
    target_mb:float|None=Field(default=None,gt=0,le=256,allow_inf_nan=False)
    quality:int=Field(default=95,ge=1,le=100)
    lossless:bool=True
    processing_budget_bytes:int|None=Field(default=None,gt=0,strict=True)
    alpha:Literal['required','white','black']='required'
    photo_max_edge:int|None=Field(default=None,ge=16,le=4096,strict=True)
    strip_personal_metadata:bool=False
    resize:dict|None=None
    @field_validator("resize")
    @classmethod
    def check_resize(cls,value):return validate_resize(value)

def validate_selection(spec):
    """Reject stale recipes and unavailable encoders before accepting work."""
    caps=available()
    if spec.kind=="video" and spec.compression=="target" and not spec.audio_bitrate:raise HTTPException(422,"target_requires_audio_bitrate")
    if spec.kind=="audio" and spec.resize is not None:raise HTTPException(422,"resize_visual_only")
    if spec.resize is not None and spec.photo_max_edge is not None:raise HTTPException(422,"resize_conflicting_options")
    if spec.kind!='photo' and (spec.photo_max_edge is not None or spec.strip_personal_metadata):
        raise HTTPException(422,'photo_options_only')
    if spec.kind=='photo' and (spec.compression=='bitrate' or spec.compression=='target' and (spec.target_mb is None or spec.target_mb>100)):
        raise HTTPException(422,'photo_target_invalid')
    if spec.format not in caps[spec.kind]:raise HTTPException(422,'output_format_unavailable')
    if spec.kind=='video':
        allowed=caps['video'][spec.format]
        if spec.video_codec not in allowed['video'] or spec.audio_codec not in allowed['audio']:
            raise HTTPException(422,'codec_container_unavailable')
        from edit_engine import audio_bitrates
        if spec.audio_bitrate not in audio_bitrates(spec.audio_codec):raise HTTPException(422,'audio_bitrate_unsupported')

def validate_source(spec, item):
    from conversion_matrix import targets_for_metadata
    from web.limits import media_kind
    metadata = dict(item.get('metadata') or {}, kind=item['kind'])
    if item['kind']=='audio':metadata['has_audio']=True
    if spec.kind=='audio' and item['kind']=='video' and 'has_audio' not in metadata:
        metadata = media_kind(item['path'], True)
    caps = available()
    targets = targets_for_metadata(metadata, {k: list(caps[k]) for k in ('video','audio','photo')})
    if spec.format not in targets.get(spec.kind, []):
        raise HTTPException(422, 'source_type_mismatch')


def install(app,state):
    @app.get('/api/convert/formats')
    def formats(request:Request):
        state.session(request)
        return available()
    @app.post('/api/convert',status_code=202)
    def convert(spec:ConvertSpec,request:Request,admission_only:bool=False):
        state.require_feature(request,"convert_compress")
        if spec.resize is not None or spec.photo_max_edge is not None:state.require_feature(request,"resize")
        token=state.session(request,True);item=state.own(state.uploads,spec.upload_id,token)
        validate_source(spec, item)
        validate_selection(spec)
        audio_calculation = None
        if spec.kind == 'audio' and spec.compression == 'target':
            metadata = item.get('metadata', {})
            try:
                audio_calculation = audio_target_budget(spec.format, metadata.get('duration'), spec.target_mb, metadata.get('channels', 0))
            except ValueError as error:
                raise HTTPException(422, str(error)) from None
        caps = available()
        quote = conversion_quote(spec, item, caps['video'].get(spec.format) if spec.kind=='video' else caps.get(spec.kind))
        copied = item['bytes'] if spec.kind=='video' else 0
        estimated = quote['estimated_output_bytes']
        proposed = (DEFAULT_PROCESSING_BASE + 2*estimated + copied if estimated is not None
                    else processing_budget([item], copy_bytes=copied))
        reserved = spec.processing_budget_bytes if spec.processing_budget_bytes is not None else proposed
        if admission_only:
            snapshot = capacity_for(state).describe()
            accepted = snapshot['admission_available'] and reserved <= snapshot['available_processing_bytes']
            return JSONResponse({**snapshot, **quote, 'processing_budget_bytes':reserved,
                                 'admission_available':accepted, 'reservation_created':False,
                                 'reason':None if accepted else snapshot.get('reason') or snapshot.get('limiting_reason')})
        if quote['output_fit']=='may_exceed':raise HTTPException(413,'web_output_limit')
        if spec.kind=='video':
            try:job=state.JobSpec(upload_id=spec.upload_id,operation='convert',container=spec.format,
                video_codec=spec.video_codec,audio_codec=spec.audio_codec,audio_bitrate=spec.audio_bitrate,
                bitrate_kbps=spec.bitrate_kbps,compression=spec.compression,target_mb=spec.target_mb,resize=spec.resize,processing_budget_bytes=reserved)
            except ValueError:raise HTTPException(422,'unsupported_conversion')
            return state.create_job(job,request)
        if audio_calculation is None and not (spec.kind=='photo' and spec.compression=='target') and (spec.compression!='none' or spec.target_mb is not None):raise HTTPException(422,'video_compression_only')
        if spec.format not in (AUDIO if spec.kind=='audio' else PHOTO):raise HTTPException(422,'unsupported_conversion')
        def action(job,owner):
            path=item['path'];check_size(item['kind'],item['bytes']);job['stage']='render'
            if spec.kind=='photo':
                from PIL import Image
                from web.photo_target import encode_photo
                with Image.open(path) as im:
                    if im.width*im.height>MAX_PIXELS:raise ValueError('image_pixel_budget')
                    if getattr(im,'n_frames',1)!=1:raise ValueError('animated_image_not_supported')
                output=job['folder']/('result.'+PHOTO[spec.format])
                warnings,measurement=encode_photo(path,output,spec.format,
                    options={'quality':spec.quality,'lossless':spec.lossless,'metadata':True,
                             'resize':spec.resize,'max_edge':spec.photo_max_edge,'strip_personal_metadata':spec.strip_personal_metadata,
                             'alpha':{'required':'Seçim gerekli','white':'Beyaz','black':'Siyah'}[spec.alpha]},
                    target_mb=spec.target_mb if spec.compression=='target' else None, cancelled=owner.cancelled.is_set)
                with Image.open(output) as im:im.load();meta={'width':im.width,'height':im.height,'format':im.format}
                job['result']={'bytes':output.stat().st_size,'image':meta,'measurement':measurement,'warnings':[str(x) for x in warnings],'decode_exit':0,
                               **({'compression':{'target_mb':spec.target_mb}} if spec.compression=='target' else {})}
            else:
                ext,codec=AUDIO[spec.format];output=job['folder']/('result.'+ext)
                command=[media_engine('ffmpeg'),'-v','error','-nostdin','-n','-protocol_whitelist','file,pipe',
                    '-format_whitelist',AUDIO_DEMUXERS,'-i',str(path),'-map','0:a:0','-vn','-c:a',codec]
                if audio_calculation:
                    command += ['-ar', str(AUDIO_TARGET_POLICY['sample_rate']), '-b:a', str(audio_calculation['audio_kbps'])+'k']
                    if spec.format == 'Opus':command += ['-vbr', 'off']
                elif spec.format not in ('WAV','FLAC','AIFF','ALAC') and spec.audio_bitrate:command+=['-b:a',str(spec.audio_bitrate)+'k']
                command+=[str(output)];encoded=capture(command,owner)
                (job['folder']/'encode.stderr.log').write_bytes(encoded.stderr)
                if encoded.returncode:raise ValueError('audio_encode_failed')
                decoded=capture([media_engine('ffmpeg'),'-v','error','-xerror','-protocol_whitelist','file,pipe','-i',str(output),'-f','null','-'],owner)
                (job['folder']/'decode.stderr.log').write_bytes(decoded.stderr)
                if decoded.returncode:raise ValueError('audio_decode_failed')
                meta=probe(output,owner);check_size('audio',output.stat().st_size)
                # Encoders and short-file headers vary. Never publish an overshoot
                # or silently re-encode at a lower quality than the displayed rate.
                if audio_calculation and output.stat().st_size > audio_calculation['target_mb']*1e6:
                    raise ValueError('audio_target_exceeded')
                job['result']={'bytes':output.stat().st_size,'duration':meta['format'].get('duration'),'ffmpeg_exit':encoded.returncode,'decode_exit':decoded.returncode,'streams':meta['streams'],**({'compression':audio_calculation} if audio_calculation else {})}
            check_size(spec.kind,output.stat().st_size)
            from output_naming import output_name
            image=job['result'].get('image',{})
            named=output.with_name(output_name('convert',width=image.get('width'),height=image.get('height'),
                                  duration=job['result'].get('duration'),codec=spec.format)+output.suffix)
            with named.open('xb'):pass
            from media_publication import publish_reserved
            publish_reserved(output,named,owner.cancelled,{})
            output=named
            job['result_path']=output;job['stage']='validated'
        return state.launch_media_job(token,[item],action,('convert',spec.model_dump()),
                                      processing_budget_bytes=reserved, output_kind=spec.kind)
    state.convert_media=convert

