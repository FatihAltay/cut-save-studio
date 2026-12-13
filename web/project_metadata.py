"""Exact allowlist validation for portable project metadata (moved from the removed web.accounts)."""
import json


def project_metadata(raw):
    if isinstance(raw,dict) and raw.get('schema')==2:
        from web.conversion_project import metadata
        return metadata(raw)
    # Exact allowlist; arbitrary nested blobs/URLs/handles cannot enter account storage.
    if not isinstance(raw,dict) or raw.get('schema')!=1:raise ValueError('invalid_project')
    allowed={'schema','id','name','created','updated','revision','sources','clips','settings'}
    if set(raw)-{'layers'}!=allowed or len(json.dumps(raw))>16*1024*1024:raise ValueError('invalid_project')
    if 'layers' in raw:
        from web.editor_layers import metadata
        raw={**raw,'layers':metadata(raw['layers'])}
    if not isinstance(raw['name'],str) or len(raw['name'])>200 or type(raw['revision']) is not int or raw['revision']<0:raise ValueError('invalid_project')
    import math, re
    if not re.fullmatch(r'[a-f0-9-]{32,36}',raw['id']):raise ValueError('invalid_project')
    from datetime import datetime
    for key in ('created','updated'):
        if not isinstance(raw[key],str) or len(raw[key])>40:raise ValueError('invalid_project')
        stamp=datetime.fromisoformat(raw[key].replace('Z','+00:00'))
        if stamp.tzinfo is None:raise ValueError('invalid_project')
    if not isinstance(raw['sources'],list) or not isinstance(raw['clips'],list):raise ValueError('invalid_project')
    ids={}
    for source in raw['sources']:
        if not isinstance(source,dict):raise ValueError('invalid_project')
        if set(source)-{'photo_seconds'}!={'id','name','size','modified','fingerprint','sha256','relativePath','pts','end'}:raise ValueError('invalid_project')
        if 'photo_seconds' in source:
            seconds=source['photo_seconds']
            if type(seconds) not in (int,float) or not math.isfinite(seconds) or not .1<=seconds<=60 or type(source['end']) not in (int,float) or abs(source['end']-seconds)>.04:raise ValueError('invalid_project')
        if any(not isinstance(source[k],str) or len(source[k])>4096 for k in ('name','relativePath')):raise ValueError('invalid_project')
        if type(source['size']) is not int or not 0<source['size']<=10_000_000_000:raise ValueError('invalid_project')
        if type(source['modified']) not in (int,float) or not math.isfinite(source['modified']) or source['modified']<0:raise ValueError('invalid_project')
        if not re.fullmatch(r'[a-f0-9-]{32,36}',source['id']) or source['id'] in ids:raise ValueError('invalid_project')
        if any(not re.fullmatch(r'[a-f0-9]{64}',source[k]) for k in ('fingerprint','sha256')):raise ValueError('invalid_project')
        pts=source['pts']
        if not isinstance(pts,list) or not pts or any(type(p) not in (int,float) or not math.isfinite(p) or p<0 or i and p<=pts[i-1] for i,p in enumerate(pts)):raise ValueError('invalid_project')
        if not math.isfinite(source['end']) or source['end']<=pts[-1]:raise ValueError('invalid_project')
        ids[source['id']]=len(pts)
    seen=set()
    for clip in raw['clips']:
        if not isinstance(clip,dict) or not isinstance(clip.get('id'),str) or not 1<=len(clip['id'])<=128:raise ValueError('invalid_project')
        if set(clip)-{'text'}!={'id','source_id','start_frame','end_frame'} or clip['id'] in seen:raise ValueError('invalid_project')
        from web.editor_api import Clip
        Clip.model_validate({k:v for k,v in clip.items() if k!='id'})
        if clip['source_id'] not in ids or any(type(clip[k]) is not int for k in ('start_frame','end_frame')) or not 0<=clip['start_frame']<clip['end_frame']<=ids[clip['source_id']]:raise ValueError('invalid_project')
        seen.add(clip['id'])
    settings=raw['settings']
    required={'container','video_codec','audio_codec','audio_bitrate','bitrate_kbps','compression'}
    if not isinstance(settings,dict) or not required<=set(settings) or set(settings)-required-{'target_mb','width','height'}:raise ValueError('invalid_project')
    if ('width' in settings)!=('height' in settings):raise ValueError('invalid_project')
    if 'width' in settings:
        if any(type(settings[k]) is not int or not 2<=settings[k]<=8192 or settings[k]%2 for k in ('width','height')) or settings['width']*settings['height']>8_388_608:raise ValueError('invalid_project')
    if settings['container'] not in ('MP4','MKV','MOV','WebM'):raise ValueError('invalid_project')
    if any(not isinstance(settings[k],str) or not 1<=len(settings[k])<=64 for k in ('video_codec','audio_codec')):raise ValueError('invalid_project')
    if type(settings['audio_bitrate']) is not int or settings['audio_bitrate'] not in (48,96,128,192,256,320):raise ValueError('invalid_project')
    if type(settings['bitrate_kbps']) is not int or not 100<=settings['bitrate_kbps']<=20000:raise ValueError('invalid_project')
    if settings['compression'] not in ('none','bitrate','target'):raise ValueError('invalid_project')
    if settings['compression']=='target':
        target=settings.get('target_mb')
        if type(target) not in (int,float) or not math.isfinite(target) or not 0<target<=256:raise ValueError('invalid_project')
    elif 'target_mb' in settings:raise ValueError('invalid_project')
    return raw
