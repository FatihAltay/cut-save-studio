"""Live (network) acceptance for the free-edition download features.

Uses a public, openly licensed video (Big Buck Bunny, Blender Foundation,
CC BY 3.0). Run manually; results go to development/test-outputs/live-free-*.

  python development/live_free_edition.py [URL]
"""
import json, subprocess, sys, time, tempfile
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from runtime_paths import media_engine
from desktop_url_session import WorkspaceSession
from desktop_url_download import DesktopRenderer
from web.download_api import action, DownloadSpec
from web.download_finish import finish

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://www.youtube.com/watch?v=aqz-KE-bpKQ'
OUT = R / 'development/test-outputs' / ('live-free-' + time.strftime('%Y%m%d-%H%M%S')); OUT.mkdir(parents=True)
report = {'url': URL, 'steps': {}}


def step(name, fn):
    started = time.perf_counter()
    try:
        value = fn(); report['steps'][name] = {'status': 'PASS', 'seconds': round(time.perf_counter() - started, 2), **(value or {})}
    except Exception as exc:
        report['steps'][name] = {'status': 'FAIL', 'seconds': round(time.perf_counter() - started, 2), 'error': f'{type(exc).__name__}: {exc}'[:400]}
    print(name, json.dumps(report['steps'][name], ensure_ascii=False)[:300], flush=True)
    (OUT / 'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')


session = WorkspaceSession(URL)


def wait(kind, *args):
    session.start(kind, *args)
    while not session.done.wait(.5):
        pass
    if session.state != 'completed':
        raise RuntimeError(session.error)
    return session.result


def inspect():
    wait('inspect'); m = session.metadata
    return {'title': m.get('title'), 'duration': m.get('duration'), 'chapters': len(m.get('chapters') or []),
            'subtitles': len(m.get('subtitles') or {}), 'auto_captions': len(m.get('auto_captions') or {}),
            'storyboard_fragments': len((m.get('storyboard') or {}).get('fragments') or []),
            'resolutions': [r['label'] for r in m['quality']['resolutions']]}
step('inspect', inspect)


def storyboard():
    from storyboard_strip import fetch_sheet, tile_at
    board = session.metadata['storyboard']
    image = fetch_sheet(board['fragments'][tile_at(board, 60)[0]]['url']); image.save(OUT / 'storyboard-sheet.jpg')
    return {'sheet': list(image.size), 'grid': [board['rows'], board['columns']]}
step('storyboard', storyboard)


def preview():
    path = wait('preview')
    probe = json.loads(subprocess.run([media_engine('ffprobe'), '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)],
                                      capture_output=True, check=True).stdout)
    v = next(s for s in probe['streams'] if s['codec_type'] == 'video')
    return {'bytes': Path(path).stat().st_size, 'height': v['height'], 'duration': float(probe['format']['duration']),
            'has_audio': any(s['codec_type'] == 'audio' for s in probe['streams'])}
step('preview_proxy', preview)

res = next(r for r in session.metadata['quality']['resolutions'] if r['value'] == 360) if any(r['value'] == 360 for r in session.metadata['quality']['resolutions']) else session.metadata['quality']['resolutions'][-1]
values = {'resolution': res['value'], 'container': 'MP4'}
cuts = [{'start_seconds': 60.0, 'end_seconds': 64.0}, {'start_seconds': 300.0, 'end_seconds': 302.5}]
spec = DownloadSpec(inspect_job='0' * 32, container='MP4', resolution=res['value'], time_cuts=cuts, cut_output='joined').model_dump()
specs = [{'name': 'live_MP4', 'kind': 'video', 'spec': spec}]
state = {}


def sections():
    session.owner = DesktopRenderer(); started = time.perf_counter()
    result = session.sections(values, specs)
    if not result:
        raise RuntimeError('sections not used: ' + json.dumps(session.timings[-1:]))
    state['partial'], state['remapped'] = result
    job = {'folder': Path(tempfile.mkdtemp(dir=OUT)), 'stage': 'render'}
    finish(job, DesktopRenderer(), state['partial'], DownloadSpec.model_validate(state['remapped'][0]['spec']))
    state['section_out'] = job['result_path']
    return {'partial_bytes': Path(state['partial']).stat().st_size, 'frames': sum(i['frames'] for i in job['result']['items']),
            'fetch_and_render_seconds': round(time.perf_counter() - started, 2)}
step('section_download', sections)


def compare_full():
    session.owner = DesktopRenderer(); started = time.perf_counter()
    full = session.prepare(values)
    job = {'folder': Path(tempfile.mkdtemp(dir=OUT)), 'stage': 'render'}
    finish(job, DesktopRenderer(), full, DownloadSpec.model_validate(spec))
    def md5s(path):
        out = subprocess.run([media_engine('ffmpeg'), '-v', 'error', '-i', str(path), '-map', '0:v:0', '-f', 'framemd5', '-'], capture_output=True, check=True).stdout.decode()
        return [l.rsplit(',', 1)[-1].strip() for l in out.splitlines() if l and not l.startswith('#')]
    a, b = md5s(job['result_path']), md5s(state['section_out'])
    if a != b:
        raise AssertionError(f'frames differ: full={len(a)} section={len(b)}')
    return {'full_bytes': Path(full).stat().st_size, 'full_seconds': round(time.perf_counter() - started, 2), 'identical_frames': len(a)}
step('section_equals_full_download', compare_full)


def subtitles():
    from subtitle_tools import parse, to_srt
    langs = ['tr', 'en']; job = {'folder': Path(tempfile.mkdtemp(dir=OUT)), 'progress': None}
    action(job, DesktopRenderer(), URL, 'subtitles', langs=langs, auto=True)
    files = job['metadata'].get('files') or []
    for f in files:
        cues = parse((job['folder'] / f['file']).read_text(encoding='utf-8', errors='replace'))
        (OUT / f"subs.{f['lang']}.srt").write_text(to_srt(cues), encoding='utf-8')
    return {'files': [f['lang'] for f in files]}
step('subtitles_auto_translated', subtitles)


def sponsorblock():
    from cut_sources import sponsor_segments
    return {'segments': len(sponsor_segments(session.metadata.get('video_id')))}
step('sponsorblock_query', sponsorblock)


def ytdlp_update():
    import os, ytdlp_component as yc
    os.environ['SCS_COMPONENT_DIR'] = str(OUT / 'components')
    info = yc.latest(); state_ = yc.install(info)
    return {'latest': info['version'], 'installed': state_['version'], 'bundled': yc.bundled_version()}
step('ytdlp_component_update', ytdlp_update)

session.close()
print(json.dumps({k: v['status'] for k, v in report['steps'].items()}))
print(OUT)
