"""Channel adapter called only inside the existing audited yt-dlp child."""
import json,re
from pathlib import Path
from urllib.parse import urlsplit
from web.network_guard import validate_url

TABS=('videos','shorts','streams','podcasts','playlists')
def tab_url(url,tab='original'):
    """Change only a YouTube channel's tab, never a watch/playlist URL."""
    if tab=='original':return url
    if tab not in TABS:raise ValueError('channel_tab_invalid')
    parsed=urlsplit(url);parts=parsed.path.rstrip('/').split('/')
    if parsed.hostname not in ('youtube.com','www.youtube.com','m.youtube.com'):
        raise ValueError('channel_tab_requires_youtube')
    if len(parts)<2 or not (parts[1].startswith('@') or parts[1] in ('channel','c','user')):
        raise ValueError('channel_tab_requires_channel')
    base=parts[:2] if parts[1].startswith('@') else parts[:3]
    if not base[-1]:raise ValueError('channel_tab_requires_channel')
    return 'https://www.youtube.com'+'/'.join(base)+'/'+tab

def _rank(x):return ((x.get('preference') or 0), (x.get('width') or 0)*(x.get('height') or 0))
def best(images):
    return max((x for x in images if x.get('url')),key=_rank,default=None)
def ranked(images):
    """Images with a URL, best first (same order best() uses)."""
    return sorted((x for x in images if x.get('url')),key=_rank,reverse=True)
def filename(text):
    value=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',str(text)).strip(' .')[:110] or 'media'
    if value.split('.')[0].upper() in ('CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))):value='_'+value
    return value
def image(ydl,url,folder,stem,limit=100_000_000):
    from PIL import Image
    validate_url(url);temporary=folder/(stem+'.part')
    with ydl.urlopen(url) as response,temporary.open('xb') as out:
        size=0
        while True:
            chunk=response.read(65536)
            if not chunk:break
            size+=len(chunk)
            if size>limit:raise ValueError('image_download_budget')
            out.write(chunk)
    with Image.open(temporary) as im:
        im.verify();fmt=im.format
    with Image.open(temporary) as im:
        if im.width*im.height>40_000_000:raise ValueError('image_pixel_budget')
        im.load();width,height=im.size
    ext={'JPEG':'jpg','PNG':'png','WEBP':'webp','GIF':'gif','BMP':'bmp','TIFF':'tiff'}.get(fmt)
    if not ext:raise ValueError('unsupported_image')
    dest=folder/(stem+'.'+ext);temporary.rename(dest)
    return {'file':dest.name,'bytes':size,'width':width,'height':height,'format':fmt}
def discover(ydl,spec,folder):
    start=(spec.get('page',1)-1)*20+1
    ydl.params.update(extract_flat='in_playlist',skip_download=True,noplaylist=False,playliststart=start,playlistend=start+20,lazy_playlist=True)
    selected_tab=spec.get('tab','original')
    target=tab_url(spec['url'],selected_tab)
    parsed=urlsplit(target);parts=parsed.path.strip('/').split('/')
    root_channel=(len(parts)==1 and parts[0].startswith('@')) or (len(parts)==2 and parts[0] in ('channel','c','user'))
    if selected_tab=='original' and root_channel and parsed.hostname in ('youtube.com','www.youtube.com','m.youtube.com'):
        target=tab_url(target,'videos')
    info=ydl.extract_info(target,download=False)
    if info.get('_type') not in ('playlist','multi_video'):raise ValueError('channel_or_playlist_required')
    entries=[]
    for entry in info.get('entries') or []:
        if entry:entries.append(entry)
        if len(entries)>=21:break
    # YouTube root channels can expose tabs rather than videos. Choose videos explicitly.
    if selected_tab=='original' and entries and entries[0].get('_type')=='url' and entries[0].get('ie_key')=='YoutubeTab' and '/playlist?' not in entries[0].get('url',''):
        video_tab=next((e for e in entries if str(e.get('url','')).endswith('/videos')),None)
        if not video_tab:raise ValueError('choose_channel_videos_or_playlist')
        validate_url(video_tab['url']);info=ydl.extract_info(video_tab['url'],download=False)
        entries=[]
        for entry in info.get('entries') or []:
            if entry:entries.append(entry)
            if len(entries)>=21:break
    assets={};videos=[];previews={};preview_errors={}
    thumbnails=info.get('thumbnails') or []
    for role in ('avatar','banner'):
        # Never substitute a playlist/video thumbnail for a channel identity image.
        selected=best([x for x in thumbnails if str(x.get('id','')).startswith(role)])
        if selected:assets[role]={'url':selected['url'],'name':role,'role':role}
    for index,e in enumerate(entries[:20]):
        identity=str(e.get('id') or index)[:100];url=e.get('webpage_url') or e.get('url')
        if not isinstance(url,str) or not url.startswith(('http://','https://')):continue
        collection=e.get('ie_key')=='YoutubeTab' or 'list=' in url and '/watch' not in url
        row={'id':identity,'title':str(e.get('title') or identity)[:300],'url':url,'collection':collection,'duration':e.get('duration'),'date':e.get('upload_date') or e.get('release_timestamp'),'live':bool(e.get('is_live') or e.get('live_status') in ('is_live','is_upcoming'))}
        thumbs=e.get('thumbnails') or [];full=best(thumbs)
        if full:assets['thumb-'+identity]={'url':full['url'],'name':row['title'],'role':'thumbnail'}
        preview=best([t for t in thumbs if 0<(t.get('width') or 0)<=480]) or (thumbs[0] if thumbs else None)
        if preview and not spec.get('hosted'):
            try:previews[identity]=image(ydl,preview['url'],folder,'preview-'+str(index),1_000_000)['file']
            except Exception as exc:preview_errors[identity]=type(exc).__name__
        videos.append(row)
    for role in ('avatar','banner'):
        if role in assets and not spec.get('hosted'):
            try:
                from PIL import Image
                original=image(ydl,assets[role]['url'],folder,'identity-'+role)
                name='preview-'+role+'.png'
                with Image.open(folder/original['file']) as im:
                    im.thumbnail((1600,400) if role=='banner' else (256,256));im.convert('RGBA').save(folder/name)  # banner shown full width
                previews[role]=name
            except Exception as exc:preview_errors[role]=type(exc).__name__
    return {'channel':str(info.get('channel') or info.get('title') or 'Channel')[:300],'description':str(info.get('description') or '')[:20000],'channel_url':str(info.get('channel_url') or info.get('webpage_url') or '')[:500],'items':videos,'assets':{} if spec.get('hosted') else assets,'previews':previews,'preview_errors':preview_errors,'page':spec.get('page',1),'has_more':len(entries)>20,'tab':selected_tab,'scope':'loaded_page','extractor':info.get('extractor_key')}
