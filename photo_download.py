"""Image acquisition, independent of yt-dlp's audio/video format processing."""
import io, json, re, time, uuid
from pathlib import Path
from urllib.parse import urlparse,parse_qs
from PIL import Image
import yt_dlp
from yt_dlp.extractor.instagram import InstagramIE
from yt_dlp.networking import Request

class PhotoInstagramIE(InstagramIE):
    def _extract_product_media(self, media):
        result = super()._extract_product_media(media)
        result['photo_media_type'] = media.get('media_type')
        # yt-dlp reverses these for video thumbnail preference. Keep image order:
        # logged-out metadata can omit candidate dimensions entirely.
        result['photo_candidates'] = (media.get('image_versions2') or {}).get('candidates') or []
        return result

def photo_items(info, instagram=False):
    """Keep carousel order, and never use an Instagram video's poster as a photo."""
    entries = list(info.get('entries') or [info])
    for index, entry in enumerate(entries, 1):
        if not entry:
            continue
        if instagram and entry.get('photo_media_type') != 1:
            continue
        index=entry.get('source_index',index)
        candidates = list(entry.get('photo_candidates') or entry.get('thumbnails') or [])
        if entry.get('thumbnail'):
            candidates.append({'url':entry['thumbnail']})
        candidates = [c for c in candidates if c.get('url')]
        if not candidates:
            continue
        def preference(c):
            transform=parse_qs(urlparse(c['url']).query).get('stp',[''])[0] if instagram else ''
            cropped=bool(re.search(r'(?:^|_)c\d',transform))
            resized=bool(re.search(r'(?:^|_)[ps]\d+x\d+',transform))
            return (not cropped,not resized,(c.get('width') or 0)*(c.get('height') or 0))
        candidate = max(candidates, key=preference)
        yield index, entry, candidate['url']

def safe_name(value):
    value = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '', str(value)).strip(' .')[:100]
    if not value or value.upper() in ('CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]):
        value = 'image_' + value
    return value

def _extract(ydl, url):
    """Photo entries of a link: (info, instagram, [(index, entry, image_url)])."""
    host=(urlparse(url).hostname or '').lower()
    instagram=host in ('instagram.com','www.instagram.com')
    direct=Path(urlparse(url).path).suffix.lower() in ('.jpg','.jpeg','.png','.webp','.tiff','.bmp','.gif')
    if instagram:
        # Raw extractor result: no process_ie_result / video format selector.
        info=PhotoInstagramIE(ydl).extract(url)
    elif host in ('x.com','www.x.com','twitter.com','www.twitter.com'):
        from gallery_adapters import PhotoTwitterIE
        info=PhotoTwitterIE(ydl).extract(url)
    elif host in ('reddit.com','www.reddit.com','old.reddit.com'):
        from gallery_adapters import PhotoRedditIE
        info=PhotoRedditIE(ydl).extract(url)
    elif direct:
        info={'id':safe_name(Path(urlparse(url).path).stem),'thumbnail':url}
    else:
        info=ydl.extract_info(url,download=False,process=False)
    entries=list(info.get('entries') or [info]);info['entries']=entries
    candidates=list(photo_items(info,instagram))
    # A video playlist is not a gallery of video thumbnails.
    if not instagram and len(entries)>1:
        candidates=[c for c in candidates if c[1].get('photo_media_type')==1 or c[1].get('media_type')=='image']
    return info,instagram,candidates

def first_image(url, options=None, limit=10*1024*1024):
    """Decoded first photo of a link, for previews only; nothing is saved."""
    options=dict(options or {})
    for key in ('format','postprocessors','outtmpl','progress_hooks','writethumbnail','cookiesfrombrowser'):
        options.pop(key,None)
    options.update(skip_download=True,ignore_no_formats_error=True)
    with yt_dlp.YoutubeDL(options) as ydl:
        info,_,candidates=_extract(ydl,url)
        if not candidates:raise ValueError('no_photos')
        _,entry,image_url=candidates[0]
        preview=entry.get('thumbnail') or image_url
        headers={**options.get('http_headers',{}),**info.get('http_headers',{}),**entry.get('http_headers',{})}
        with ydl.urlopen(Request(preview,headers=headers)) as response:
            if not response.headers.get('Content-Type','').lower().startswith('image/'):raise ValueError('Invalid preview MIME')
            payload=response.read(limit+1)
        if len(payload)>limit:raise ValueError('Preview too large')
        with Image.open(io.BytesIO(payload)) as im:
            im.load();return im.copy()

def download_photos(url, folder, options=None, check_cancel=lambda:None, on_image=lambda _:None, select_images=None):
    folder=Path(folder)
    if not folder.is_dir():raise ValueError('Output directory does not exist')
    report={'url':url,'outputs':[],'status':'FAIL'}
    logs=folder/'photo-logs';logs.mkdir(exist_ok=True)
    log=logs/(time.strftime('%Y%m%d-%H%M%S-')+uuid.uuid4().hex[:8]+'.json')
    options=dict(options or {})
    for key in ('format','postprocessors','outtmpl','progress_hooks','writethumbnail','cookiesfrombrowser'):
        options.pop(key,None)
    options.update(skip_download=True,ignore_no_formats_error=True)
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            check_cancel()
            info,instagram,candidates=_extract(ydl,url)
            entries=info['entries']
            report['media_types']=[e.get('photo_media_type','unknown') for e in entries]
            report['entries']=len(entries)
            report['items']=[{'id':str(e.get('id',i)), 'index':i,'thumbnail':e.get('thumbnail') or u,
                             'url':u,'platform':urlparse(url).hostname,'width':e.get('width'),
                             'height':e.get('height'),'title':e.get('title',''),'selected':True}
                            for i,e,u in candidates]
            selected=None
            if len(candidates)>1 and select_images is not None:
                def fetch(item):
                    with ydl.urlopen(Request(item['thumbnail'],headers=options.get('http_headers',{}))) as response:
                        if not response.headers.get('Content-Type','').lower().startswith('image/'):
                            raise ValueError('Invalid thumbnail MIME')
                        payload=response.read(10*1024*1024+1)
                        if len(payload)>10*1024*1024:raise ValueError('Thumbnail too large')
                        return payload
                selected=select_images(report['items'],fetch)
                if not selected:raise RuntimeError('İşlem kullanıcı tarafından iptal edildi.')
                selected=set(selected)
                if not selected.issubset({c[0] for c in candidates}):raise ValueError('Invalid image selection')
            for item in report['items']:item['selected']=selected is None or item['index'] in selected
            for index,entry,image_url in candidates:
                if selected is not None and index not in selected:continue
                check_cancel()
                headers={**options.get('http_headers',{}),**info.get('http_headers',{}),**entry.get('http_headers',{})}
                with ydl.urlopen(Request(image_url,headers=headers)) as response:
                    status=response.status
                    mime=response.headers.get('Content-Type','').split(';')[0].lower()
                    if not 200<=status<300 or not mime.startswith('image/'):
                        raise ValueError(f'Image HTTP/MIME validation failed: {status} / {mime}')
                    payload=bytearray()
                    while chunk:=response.read(65536):
                        check_cancel();payload.extend(chunk)
                        if len(payload)>100*1024*1024:raise ValueError('Image exceeds 100 MiB verification limit')
                with Image.open(io.BytesIO(payload)) as im:
                    im.load();fmt=im.format;width,height=im.size
                extension={'JPEG':'jpg','PNG':'png','WEBP':'webp','TIFF':'tiff','BMP':'bmp','GIF':'gif'}.get(fmt)
                if not extension:raise ValueError(f'Unsupported decoded image format: {fmt}')
                name=safe_name(info.get('id') or info.get('title') or 'image')+f'_{index:02d}'
                suffix=0
                while True:
                    path=folder/(name+(f'_{suffix}' if suffix else '')+'.'+extension)
                    try:
                        with path.open('xb') as output:output.write(payload)
                        break
                    except FileExistsError:suffix+=1
                result={'index':index,'image_url':image_url,'path':str(path),'http_status':status,'mime':mime,'format':fmt,
                        'width':width,'height':height,'bytes':len(payload),'status':'PASS'}
                report['outputs'].append(result);on_image(result)
            if not report['outputs']:raise ValueError('No photo media found in this source')
            report['status']='PASS'
            return report
    except Exception as exc:
        report['error']=str(exc);raise
    finally:
        log.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
