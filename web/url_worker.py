"""Isolated yt-dlp adapter; no personal cookies or unaudited native network transports."""
import json, sys, re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web.network_guard import install, validate_url
from web.download_errors import youtube_source
from web.download_recovery import TRANSPORT_OPTIONS

def download_info(ydl,spec,folder):
    # YouTube inspection data contains resolved, short-lived media selections.
    # Resolve the requested format again at download time. Recovery is limited
    # to transient transport failures; denied access is never retried.
    if spec.get('reuse_info') and not youtube_source(spec['url']):
        return ydl.process_ie_result(json.loads((folder/'source-info.json').read_text(encoding='utf-8')),download=True)
    if youtube_source(spec['url']):
        from web.download_recovery import extract_download
        return extract_download(ydl,spec['url'],folder)
    return ydl.extract_info(spec['url'],download=True)

def fast_download(ydl,spec,folder,progress_file):
    """Download the selected single format with parallel byte ranges.

    Returns the info dict, or None when yt-dlp's own downloader should be used
    (manifests, unknown size, servers without Range support, any failure).
    """
    from web.parallel_fetch import fetch,RangeUnsupported,denied
    import copy
    try:
        # One extraction per worker: the separate audio download re-selects its
        # format from the same extractor result instead of asking YouTube again.
        raw=getattr(ydl,'_scs_raw_info',None)
        if raw is None:
            raw=fresh_inspection(spec,folder) or ydl.extract_info(spec['url'],download=False,process=False)
            ydl._scs_raw_info=raw
        info=ydl.process_ie_result(copy.deepcopy(raw),download=False)
    except Exception:
        return None
    if info.get('_type') in ('playlist','multi_video') or 'entries' in info or info.get('requested_formats'):
        return None
    if info.get('protocol') not in ('http','https') or not info.get('url'):
        return None
    path=Path(ydl.prepare_filename(info)).resolve()
    if path.parent!=folder.resolve() or path.exists():return None
    if spec.get('operation')=='download' and info.get('acodec')=='none' and not getattr(ydl,'_scs_audio',None):
        early_audio(ydl,spec,folder,info)
    def report(done,total):
        progress_file.write_text(json.dumps({'downloaded':done,'total':total}),encoding='utf-8')
    try:
        validate_url(info['url'])
        fetch(ydl.urlopen,info['url'],info.get('http_headers') or {},path,info.get('filesize'),progress=report)
    except Exception as error:
        for leftover in (path,path.with_name(path.name+'.part')):
            try:leftover.unlink()
            except OSError:pass
        if denied(error) and youtube_source(spec['url']):
            # yt-dlp's own downloader would ask for the same refused URL and fail
            # again after several seconds. Fail now; transient_retry extracts
            # fresh URLs in a new worker.
            raise
        return None
    return info

REUSE_MARGIN_SECONDS=30*60

def fresh_inspection(spec,folder):
    """This session's YouTube inspection result while every media URL stays valid.

    Asking YouTube again costs 2-3 s per export. The saved result is used only
    when each format URL's own ``expire`` time is at least 30 minutes away;
    otherwise (or for any parse problem) the worker extracts anew. A refused
    URL raises, and the session's retry runs a new worker without this file.
    """
    if not (spec.get('reuse_info') and youtube_source(spec['url'])):return None
    import time
    from urllib.parse import urlsplit,parse_qs
    try:
        info=json.loads((folder/'source-info.json').read_text(encoding='utf-8'))
        formats=info['formats']
        expires=[int(parse_qs(urlsplit(str(f['url'])).query)['expire'][0]) for f in formats if f.get('protocol') in ('http','https')]
    except (OSError,ValueError,KeyError,TypeError,IndexError):
        return None
    if info.get('_type','video')!='video' or not expires or min(expires)-time.time()<REUSE_MARGIN_SECONDS:return None
    for key in ('requested_formats','requested_downloads','requested_subtitles'):info.pop(key,None)
    return info

def pick_audio(info,spec):
    """Separate audio format for a video-only selection, or None."""
    audio=[f for f in info.get('formats',[]) if f.get('vcodec')=='none' and f.get('acodec') not in (None,'none') and f.get('protocol') in ('http','https','m3u8_native')]
    if not audio:return None
    from web.download_quality import audio_compatible
    compatible=lambda f:audio_compatible(spec.get('preferred_container'),f.get('acodec'))
    if spec.get('preview'):
        # Preview proxy: the smallest compatible audio is plenty.
        return next((f for f in audio if compatible(f)),audio[0])
    return next((f for f in reversed(audio) if compatible(f)),audio[-1])

def early_audio(ydl,spec,folder,info):
    """Fetch the separate audio file while the video downloads.

    Only plain HTTP(S) audio with a safe extension; the result is used only
    when it is the same format the sequential step would pick. Any failure
    leaves the sequential download (unchanged) to do the work.
    """
    import threading
    from web.parallel_fetch import fetch
    selected=pick_audio(info,spec)
    if not selected or selected.get('protocol') not in ('http','https') or not selected.get('url'):return
    ext=str(selected.get('ext') or '')
    if not re.fullmatch(r'[a-z0-9]{1,5}',ext):return
    target=(folder/f'audio.{ext}').resolve()
    if target.parent!=folder.resolve() or target.exists():return
    state={'format_id':str(selected.get('format_id')),'path':target,'ok':False}
    def run():
        try:
            validate_url(selected['url'])
            fetch(ydl.urlopen,selected['url'],selected.get('http_headers') or {},target,selected.get('filesize'))
            state['ok']=True
        except Exception:
            for leftover in (target,target.with_name(target.name+'.part')):
                try:leftover.unlink()
                except OSError:pass
    state['thread']=threading.Thread(target=run,daemon=True);state['thread'].start()
    ydl._scs_audio=state

def media_download(ydl,spec,folder):
    return fast_download(ydl,spec,folder,folder/'download-progress.json') or download_info(ydl,spec,folder)

def resolve_streams(ydl,spec,folder):
    """Direct media URLs of the chosen format(s); nothing is downloaded."""
    info=ydl.extract_info(spec['url'],download=False)
    if info.get('_type') in ('playlist','multi_video') or 'entries' in info:raise ValueError('playlist_selection_required')
    chosen=info.get('requested_formats') or [info]
    def stream(f,kind):
        if f.get('protocol') not in ('http','https','m3u8_native') or not f.get('url'):raise ValueError('section_protocol_unsupported')
        validate_url(f['url'])
        return {'url':f['url'],'headers':f.get('http_headers') or {},'protocol':f.get('protocol'),'ext':f.get('ext'),'format_id':str(f.get('format_id')),'kind':kind}
    streams=[]
    for f in chosen:
        has_v=f.get('vcodec') not in (None,'none');has_a=f.get('acodec') not in (None,'none')
        streams.append(stream(f,'av' if has_v and has_a else 'video' if has_v else 'audio'))
    if not any(s['kind'] in ('audio','av') for s in streams):
        audio=[f for f in info.get('formats',[]) if f.get('vcodec')=='none' and f.get('acodec') not in (None,'none') and f.get('protocol') in ('http','https','m3u8_native')]
        if audio:
            from web.download_quality import audio_compatible
            selected=next((f for f in reversed(audio) if audio_compatible(spec.get('preferred_container'),f.get('acodec'))),audio[-1])
            streams.append(stream(selected,'audio'))
    return {'title':str(info.get('title','Video'))[:300],'duration':info.get('duration'),'streams':streams,'selected_format_id':str(info.get('format_id'))}

def extras(info):
    """Chapters, subtitle languages and the best storyboard (instant thumbnails)."""
    out={}
    chapters=[{'start':float(c['start_time']),'end':float(c['end_time']),'title':str(c.get('title') or '')[:200]}
              for c in info.get('chapters') or [] if c.get('start_time') is not None and c.get('end_time') is not None and float(c['end_time'])>float(c['start_time'])]
    if chapters:out['chapters']=chapters[:500]
    def langs(table):
        return {str(k)[:40]:str((v or [{}])[0].get('name') or k)[:80] for k,v in (table or {}).items() if k!='live_chat' and v}
    subs=langs(info.get('subtitles'));auto=langs(info.get('automatic_captions'))
    if subs:out['subtitles']=subs
    if auto:
        out['auto_captions']=auto
        # Language the automatic captions were made in; other languages are
        # translated by the app itself (YouTube rate-limits its translations).
        original=next((k[:-5] for k in auto if k.endswith('-orig')),None) or info.get('language')
        if original:out['caption_language']=str(original)[:20]
    boards=[f for f in info.get('formats') or [] if f.get('format_note')=='storyboard' and f.get('fragments') and f.get('rows') and f.get('columns')]
    if boards:
        b=max(boards,key=lambda f:(f.get('width') or 0)*(f.get('height') or 0))
        frags=[{'url':x['url'],'duration':float(x.get('duration') or 0)} for x in b['fragments'] if str(x.get('url','')).startswith('https://')]
        if frags:out['storyboard']={'rows':int(b['rows']),'columns':int(b['columns']),'width':int(b.get('width') or 0),'height':int(b.get('height') or 0),'fps':float(b.get('fps') or 0),'fragments':frags[:2000]}
    for key in ('id','uploader','channel','channel_url','upload_date','webpage_url','description'):
        if info.get(key):out[key if key!='id' else 'video_id']=str(info[key])[:5000 if key=='description' else 500]
    return out

def artwork_url(ydl, url):
    """A direct image or one cover; never silently expand a gallery."""
    from urllib.parse import urlsplit
    from web.channel_media import best
    if Path(urlsplit(url).path).suffix.lower() in ('.png','.jpg','.jpeg','.webp','.gif','.bmp','.tiff'):
        return url
    info=ydl.extract_info(url,download=False)
    if info.get('entries') is not None:raise ValueError('single_media_required')
    selected=best(info.get('thumbnails') or [])
    target=(selected or {}).get('url') or info.get('thumbnail')
    if not target:raise ValueError('no_downloadable_formats')
    return target

def main():
    from web.worker_lifetime import contain_windows_children
    contain_windows_children()
    spec=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    folder=Path(sys.argv[1]).parent
    import ytdlp_component
    ytdlp_component.apply()  # verified update zip first, bundled copy otherwise
    import yt_dlp
    from yt_dlp.globals import plugin_dirs
    plugin_dirs.value=[]
    from web.js_runtime import runtime_path,ready
    from urllib.parse import urlsplit
    js=runtime_path()
    install(js);validate_url(spec['url'])
    host=urlsplit(spec['url']).hostname.lower()
    youtube=host=='youtu.be' or host=='youtube.com' or host.endswith('.youtube.com')
    available=ready(js)
    if youtube and not available:raise ValueError('youtube_js_runtime_unavailable')
    class Guarded(yt_dlp.YoutubeDL):
        received_bytes=0
        def urlopen(self,request):
            validate_url(request if isinstance(request,str) else request.url)
            response=super().urlopen(request)
            original=response.read
            def bounded_read(size=-1):
                # Extractor read-all responses are bounded after decompression.
                # Media downloaders stream with positive chunk sizes.
                limit=8*1024*1024
                data=original(limit+1 if size is None or size<0 else min(size,limit+1))
                self.received_bytes+=len(data)
                if len(data)>limit:
                    response.close();raise ValueError('network_response_budget')
                return data
            response.read=bounded_read
            return response
    import time as _clock
    last_progress=[0.0]
    def progress(data):
        # yt-dlp calls this for every block; one small file write per 0.2 s is enough.
        now=_clock.monotonic()
        if data.get('status')=='downloading' and now-last_progress[0]<.2:return
        last_progress[0]=now
        downloaded=data.get('downloaded_bytes',0)
        (folder/'download-progress.json').write_text(json.dumps({'downloaded':downloaded,'total':data.get('total_bytes') or data.get('total_bytes_estimate')}),encoding='utf-8')
    options={'quiet':True,'no_warnings':False,'noplaylist':True,'playlistend':1,'skip_download':spec['operation']=='inspect',
             'outtmpl':str(folder/'download.%(ext)s'),'restrictfilenames':True,'overwrites':False,
             **TRANSPORT_OPTIONS,
             'cachedir':False,'cookiefile':None,'cookiesfrombrowser':None,'proxy':'',
             'js_runtimes':{'deno':{'path':js}} if available else {},'remote_components':set(),'enable_file_urls':False,'hls_prefer_native':True,
             'progress_hooks':[progress]}
    options['match_filter']=lambda info,**kwargs:'Live or upcoming content is not a finite download.' if info.get('is_live') or info.get('live_status') in ('is_live','is_upcoming') else None
    if spec.get('hosted'):
        def hosted_filter(info,**kwargs):
            if spec['operation']!='channel' and (info.get('is_live') or info.get('live_status') in ('is_live','is_upcoming') or (info.get('duration') is not None and not 0<float(info['duration'])<=600)):raise ValueError('download_duration_limit')
            return None
        options['match_filter']=hosted_filter
    if spec.get('format'):options['format']=spec['format']
    if spec['operation']=='audio':options.update(format='bestaudio[protocol=https]/bestaudio[protocol=http]/bestaudio[protocol=m3u8_native]/best[protocol=https]/best[protocol=http]/best[protocol=m3u8_native]',skip_download=False)
    if spec['operation']=='artwork':options.update(skip_download=True,ignore_no_formats_error=True)
    with Guarded(options) as ydl:
        # Force Python's audited socket transport. curl_cffi/impersonation and
        # child FFmpeg network access cannot silently bypass the guard.
        director=ydl._request_director
        # Subtitles only: YouTube answers caption requests that need browser
        # impersonation (auto-translated captions) with HTTP 429 otherwise.
        # Every URL still passes Guarded.urlopen's validation first.
        allowed={'Urllib','CurlCFFI'} if spec['operation']=='subtitles' else {'Urllib'}
        for key in list(director.handlers):
            if key not in allowed:director.handlers.pop(key).close()
        if 'Urllib' not in director.handlers or not set(director.handlers)<=allowed:raise RuntimeError('audited_transport_unavailable')
        if spec['operation'] in ('channel','image'):
            from web.channel_media import discover,image
            output=discover(ydl,spec,folder) if spec['operation']=='channel' else image(ydl,spec['url'],folder,'image')
            (folder/'download-result.json').write_text(json.dumps(output,ensure_ascii=False),encoding='utf-8')
            return
        if spec['operation']=='artwork':
            from web.channel_media import image
            target=artwork_url(ydl,spec['url'])
            result=image(ydl,target,folder,'artwork')
            (folder/'download-result.json').write_text(json.dumps(result),encoding='utf-8');return
        if spec['operation']=='audio':
            info=download_info(ydl,{**spec,'reuse_info':False},folder)
            if info.get('entries') is not None:raise ValueError('single_media_required')
            file=Path(ydl.prepare_filename(info))
            if file.resolve().parent!=folder.resolve() or not file.is_file():raise ValueError('invalid_download_path')
            (folder/'download-result.json').write_text(json.dumps({'file':file.name,'title':info.get('title','Audio')}),encoding='utf-8');return
        if spec['operation']=='subtitles':
            import copy,time as _time
            langs=[str(x)[:40] for x in spec.get('langs') or []][:200]
            auto=bool(spec.get('auto'))
            if not langs:raise ValueError('subtitle_languages_required')
            ydl.params.update(skip_download=True,writesubtitles=not auto,writeautomaticsub=auto,
                              subtitlesformat='vtt/srt/best',sleep_interval_subtitles=1,
                              outtmpl={'default':str(folder/'subs.%(ext)s'),'subtitle':str(folder/'subs.%(ext)s')})
            info=ydl.extract_info(spec['url'],download=False)
            failed=[]
            # One language at a time with backoff: YouTube rate-limits (HTTP 429)
            # bursts of caption requests, especially auto-translated ones.
            for lang in langs:
                ydl.params['subtitleslangs']=[lang]
                for attempt in range(4):
                    try:
                        ydl.process_ie_result(copy.deepcopy(info),download=True);break
                    except Exception as exc:
                        if attempt==3 or '429' not in str(exc):failed.append(lang);break
                        _time.sleep(4*(attempt+1))
            files=[]
            for f in sorted(folder.glob('subs.*')):
                parts=f.name.split('.')
                if len(parts)>=3 and f.suffix.lower() in ('.vtt','.srt') and f.resolve().parent==folder.resolve():files.append({'lang':parts[-2],'file':f.name})
            if not files and failed:raise ValueError('subtitles_rate_limited')
            (folder/'download-result.json').write_text(json.dumps({'title':str(info.get('title','Video'))[:300],'files':files,'failed':failed,'auto':auto}),encoding='utf-8');return
        if spec['operation']=='resolve':
            (folder/'download-result.json').write_text(json.dumps(resolve_streams(ydl,spec,folder),ensure_ascii=False),encoding='utf-8');return
        if spec['operation']=='download':
            info=media_download(ydl,spec,folder)
        else:
            info=ydl.extract_info(spec['url'],download=spec['operation']=='download')
        if info.get('_type') in ('playlist','multi_video') or 'entries' in info:raise ValueError('playlist_selection_required')
        formats=[]
        for fmt in info.get('formats') or [info]:
            # Generic direct-file extractors put their single format at top level.
            # The parent still fully decodes downloads before publishing results.
            if fmt.get('vcodec')=='none' or (fmt.get('vcodec') is None and fmt.get('ext') not in ('mp4','webm','mkv','mov','avi')):continue
            if not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}',str(fmt.get('format_id',''))):continue
            if fmt.get('protocol') not in ('http','https','m3u8_native'):continue
            formats.append({'id':str(fmt['format_id']),'extension':fmt.get('ext'),'width':fmt.get('width'),'height':fmt.get('height'),'fps':fmt.get('fps'),'bytes':fmt.get('filesize'),'estimated_bytes':fmt.get('filesize_approx'),'vcodec':fmt.get('vcodec'),'acodec':fmt.get('acodec'),'separate_audio':fmt.get('acodec')=='none','output_container':'MKV' if fmt.get('acodec')=='none' else fmt.get('ext')})
        if not formats and not (spec['operation']=='inspect' and (any(f.get('acodec') not in (None,'none') for f in info.get('formats') or [info]) or info.get('ext') in ('mp3','wav','flac','m4a','aac','ogg'))):raise ValueError('no_downloadable_formats')
        output={'title':str(info.get('title','Video'))[:300],'duration':info.get('duration'),'formats':formats,'extractor':info.get('extractor_key'),'has_audio':None if all(f.get('acodec') is None for f in info.get('formats') or [info]) else any(f.get('acodec') not in (None,'none') for f in info.get('formats') or [info])}
        if spec['operation']=='inspect':
            output.update(extras(info))
            # Retain extractor information only in this owned job directory.
            # Later format exports reuse it; network requests still use Guarded.
            (folder/'source-info.json').write_text(json.dumps(ydl.sanitize_info(info)),encoding='utf-8')
            from web.channel_media import ranked,image
            # The best listed size (e.g. YouTube maxresdefault) is missing for many
            # older or low-resolution videos (HTTP 404): fall back to the next ones.
            candidates=[x['url'] for x in ranked(info.get('thumbnails') or [])][:4]
            if info.get('thumbnail') and info['thumbnail'] not in candidates:candidates.append(info['thumbnail'])
            for thumbnail in candidates:
                (folder/'thumbnail.part').unlink(missing_ok=True)  # a failed try may leave it
                try:
                    cover=image(ydl,thumbnail,folder,'thumbnail',limit=5_000_000)
                    output['thumbnail_file']=cover['file'];output.pop('thumbnail_unavailable',None);break
                except Exception:output['thumbnail_unavailable']=True
        if spec['operation']=='download':
            path=Path(ydl.prepare_filename(info)).resolve()
            if path.parent!=folder.resolve() or not path.is_file():raise ValueError('download_output_missing')
            output['file']=path.name
            output['selected_format_id']=info.get('format_id')
            if info.get('acodec')=='none':
                selected=pick_audio(info,spec)
                if not selected:
                    (folder/'download-result.json').write_text(json.dumps(output,ensure_ascii=False),encoding='utf-8');return
                early=getattr(ydl,'_scs_audio',None)
                if early:
                    early['thread'].join()
                    if early['ok'] and early['format_id']==str(selected['format_id']) and early['path'].is_file():
                        output['audio_file']=early['path'].name
                        (folder/'download-result.json').write_text(json.dumps(output,ensure_ascii=False),encoding='utf-8');return
                    early['path'].unlink(missing_ok=True)
                ydl.params['format']=selected['format_id']
                # yt-dlp compiles this selector at construction; changing params
                # alone leaves the previous video selector active.
                ydl.format_selector=ydl.build_format_selector(selected['format_id'])
                ydl.params['outtmpl']={'default':str(folder/'audio.%(ext)s')}
                audio_info=media_download(ydl,spec,folder)
                audio_path=Path(ydl.prepare_filename(audio_info)).resolve()
                if audio_path.parent!=folder.resolve() or not audio_path.is_file():raise ValueError('download_audio_missing')
                output['audio_file']=audio_path.name
        (folder/'download-result.json').write_text(json.dumps(output,ensure_ascii=False),encoding='utf-8')

def _exit_with_app(pid):
    """The spare ends as soon as the app process ends (even mid-import or mid-job)."""
    import os, threading
    try:pid=int(pid)
    except (TypeError,ValueError):return
    def watch():
        if os.name=='nt':
            import ctypes
            k=ctypes.windll.kernel32
            handle=k.OpenProcess(0x00100000,False,pid)  # SYNCHRONIZE
            if not handle:os._exit(0)
            k.WaitForSingleObject(handle,0xFFFFFFFF)
        else:
            import time
            while True:
                try:os.kill(pid,0)
                except OSError:break
                time.sleep(1)
        os._exit(0)  # like a fresh worker in the app job object: nothing outlives the app
    threading.Thread(target=watch,daemon=True).start()


def wait_for_job():
    """Spare worker (web.spare_worker): load yt-dlp now, then wait for a job path on stdin."""
    import os
    _exit_with_app(os.environ.get('SCS_SPARE_PARENT'))
    import ytdlp_component
    ytdlp_component.apply()
    import yt_dlp  # noqa: F401  (the expensive part, done before the link arrives)
    import web.js_runtime, web.download_errors, web.network_guard  # noqa: F401
    line=sys.stdin.buffer.readline().decode('utf-8','replace').strip()
    path=Path(line) if line else None
    if path is None or path.name!='url-request.json' or not path.is_file():sys.exit(0)
    log=os.open(str(path.parent/'download.stderr.log'),os.O_WRONLY|os.O_CREAT|os.O_APPEND)
    try:os.dup2(log,2)
    except OSError:pass
    sys.stderr=open(log,'w',encoding='utf-8',errors='replace',buffering=1,closefd=False)
    sys.argv=[sys.argv[0],str(path)]

def run():
    if len(sys.argv)==2 and sys.argv[1]=='--spare':wait_for_job()
    try:main()
    except Exception as exc:
        # No credentials/URL query tokens in public errors. Full diagnostic stderr
        # stays in this owned test/job directory, never in account metadata.
        from web.download_errors import category,cause
        try:source_url=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')).get('url')
        except (OSError,ValueError,IndexError,AttributeError):source_url=None
        safe=category(exc,source_url)
        try:(Path(sys.argv[1]).parent/'download-error.json').write_text(json.dumps({'category':safe,'cause':cause(exc)}),encoding='utf-8')
        except OSError:pass
        print(type(exc).__name__+': '+str(exc),file=sys.stderr);sys.exit(1)

if __name__=='__main__':run()
