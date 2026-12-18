"""Download selection contract. IDs remain private implementation details in the UI."""
import math
from edit_engine import capabilities,VIDEO,AUDIO,CONTAINERS
def account_premium(access):
    """Only call with server-owned, expiry-resolved account access."""
    return access.get('role') in ('owner','admin') or access.get('plan') in ('plus','pro')

def request_premium(state,token):
    uid=state.sessions.get(token,{}).get('user')
    return bool(uid and hasattr(state,'account_access') and account_premium(state.account_access(uid)))

def owner_premium(owner):
    value=getattr(owner,'download_premium',False)
    return (value() if callable(value) else value) is True

def resolution(width,height):
    try:
        a,b=sorted((int(width),int(height)))
        if a<=0 or b>7680 or a>4320:return None
        return a
    except (TypeError,ValueError):return 0 # Direct sources can lack dimensions before download.

def label(value):return '8K' if value==4320 else '4K' if value==2160 else f'{value}p' if value else 'Auto'

def locked(value,premium=False):
    # Free desktop edition: every resolution the source offers is available.
    return False

def formats(metadata,premium=False):
    result=[]
    for f in metadata.get('formats',[]):
        r=resolution(f.get('width'),f.get('height'))
        if r is None:continue
        # Existing web processing budget: do not advertise unsupported intermediate sizes.
        result.append({**f,'resolution':r,'locked':locked(r,premium)})
    return result

def catalog(metadata,premium=False):
    fs=formats(metadata,premium);groups=[]
    containers={k:v for k,v in capabilities().items() if v['video'] and v['audio']}
    for r in sorted({f['resolution'] for f in fs},reverse=True):
        values=sorted({float(f['fps']) for f in fs if f['resolution']==r and f.get('fps') and math.isfinite(float(f['fps'])) and float(f['fps'])>0})
        estimates={}
        if not locked(r,premium):
            for target in ('Auto',*containers):
                estimates[target]={}
                for fps in (None,*values):
                    f=choose(metadata,r,fps,container=target,premium=premium)
                    key='Auto' if fps is None else str(fps).removesuffix('.0')
                    estimates[target][key]=None if f.get('separate_audio') else f.get('bytes') or f.get('estimated_bytes')
        groups.append({'value':r,'label':label(r),'locked':locked(r,premium),'fps':values,'estimates':estimates})
    return {'resolutions':groups,'containers':containers,'has_audio':metadata.get('has_audio')}

def source_codec(value):
    value=str(value or '').lower()
    for prefix,name in [('avc','h264'),('h264','h264'),('hev','hevc'),('hvc','hevc'),('av01','av1'),('vp09','vp9'),('vp9','vp9'),('vp8','vp8'),('mp4a','aac'),('aac','aac'),('opus','opus'),('vorbis','vorbis')]:
        if value.startswith(prefix):return name
    return value

def audio_compatible(container,codec):
    return container in CONTAINERS and source_codec(codec) in [AUDIO[n][1] for n in CONTAINERS[container][2]]

AV1_FROM=2160  # 4K and above: AV1 is about half the size of VP9 (10-minute 4K: 701 MB vs 1469 MB)

def candidates(metadata,res,fps,legacy_id=None,container='Auto',*,premium=False,prefer_av1=False):
    fs=formats(metadata,premium)
    if legacy_id is not None:fs=[f for f in fs if f['id']==legacy_id]
    else:fs=[f for f in fs if f['resolution']==res and (fps is None or f.get('fps') is not None and abs(float(f['fps'])-fps)<.0001)]
    if not fs:raise ValueError('invalid_download_selection')
    if any(f['locked'] for f in fs):raise ValueError('download_8k_locked')
    def compatible(f):
        return container in CONTAINERS and source_codec(f.get('vcodec')) in [VIDEO[n][1] for n in CONTAINERS[container][1]] and (f.get('separate_audio') or audio_compatible(container,f.get('acodec')))
    av1=lambda f:prefer_av1 and source_codec(f.get('vcodec'))=='av1'
    return sorted(fs,reverse=True,key=lambda f:(float(f.get('fps') or 0),compatible(f),av1(f),not f.get('separate_audio'),f.get('bytes') or f.get('estimated_bytes') or 0))

def choose(metadata,res,fps,legacy_id=None,container='Auto',*,premium=False):
    return candidates(metadata,res,fps,legacy_id,container,premium=premium)[0]
