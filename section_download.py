"""Download only the time windows a cut export needs, from any supported site.

1. The audited yt-dlp worker resolves the chosen format(s) to short-lived direct
   media URLs (operation ``resolve``); no media is downloaded there.
2. FFmpeg reads each window straight from those URLs with input seeking, so
   only the bytes around the window are transferred (HTTP Range for MP4/WebM,
   only the needed segments for HLS). Streams are copied, never re-encoded.
3. Windows are joined into one local partial source and every cut is remapped
   frame-exactly onto it, so the existing exact renderer and validation run
   unchanged.

When the windows would cover most of the video, or anything fails, the caller
falls back to the normal full download.
"""
import json
import subprocess
import threading
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from runtime_paths import media_engine

MARGIN_BEFORE = 1.0      # seconds; input seeking already starts at the previous keyframe
MARGIN_AFTER = 1.0
MERGE_GAP = 30.0          # cuts closer than this share one window
FULL_DOWNLOAD_RATIO = 0.7  # windows covering more than this -> full download is simpler
PARALLEL_WINDOWS = 3
PROTOCOLS = 'file,http,https,tcp,tls,crypto,hls,data'


def windows_for(cuts, duration):
    """Merged [start, end] windows (seconds) around the given (start, end) cuts."""
    spans = sorted((max(0.0, s - MARGIN_BEFORE), min(duration, e + MARGIN_AFTER)) for s, e in cuts)
    merged = []
    for s, e in spans:
        if merged and s - merged[-1][1] <= MERGE_GAP:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [tuple(w) for w in merged]


def worthwhile(windows, duration):
    if not duration or duration <= 0 or not windows:
        return False
    return sum(e - s for s, e in windows) <= FULL_DOWNLOAD_RATIO * duration


def all_cuts(specs):
    cuts = []
    for item in specs:
        if item.get('kind') in ('video', 'animated'):
            cuts += [(c['start_seconds'], c['end_seconds']) for c in item['spec'].get('time_cuts') or []]
        elif item.get('kind') == 'audio':
            cuts += [(c['start_seconds'], c['end_seconds']) for c in item['group'].get('time_cuts') or []]
    return cuts


def _headers_arg(headers):
    lines = ''.join(f'{k}: {v}\r\n' for k, v in (headers or {}).items()
                    if k.lower() not in ('range', 'accept-encoding') and '\n' not in str(v) and '\r' not in str(v))
    return ['-headers', lines] if lines else []


def _input(stream, start, end):
    args = ['-protocol_whitelist', PROTOCOLS]
    if stream.get('protocol') == 'm3u8_native':
        args += ['-allowed_extensions', 'ALL']
    if str(stream['url']).startswith(('http://', 'https://')):
        # HTTP input options: resume dropped connections instead of failing.
        args += ['-reconnect', '1', '-reconnect_on_network_error', '1', '-reconnect_delay_max', '5']
    return args + _headers_arg(stream.get('headers')) + ['-ss', f'{start:.3f}', '-to', f'{end:.3f}', '-i', stream['url']]


def fetch_window(streams, start, end, target, owner):
    """Copy one window from the direct streams into ``target`` (Matroska)."""
    from web.network_guard import validate_url
    command = [media_engine('ffmpeg'), '-v', 'error', '-nostdin', '-n']
    maps = []
    for n, stream in enumerate(streams):
        validate_url(stream['url'])
        command += _input(stream, start, end)
        if stream['kind'] in ('video', 'av'):
            maps += ['-map', f'{n}:v:0']
        if stream['kind'] in ('audio', 'av'):
            maps += ['-map', f'{n}:a:0' if stream['kind'] == 'audio' else f'{n}:a:0?']
    # -copyts + -start_at_zero: keep timestamps on the source's own timeline
    # (relative to its start), which is the timeline every cut is expressed in.
    command += maps + ['-c', 'copy', '-copyts', '-start_at_zero', '-f', 'matroska', str(target)]
    result = owner._start(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    _, err = result.communicate()
    Path(str(target) + '.stderr.log').write_bytes(err or b'')
    if owner.cancelled.is_set():
        from edit_engine import RenderCancelled
        raise RenderCancelled()
    if result.returncode or not Path(target).is_file() or Path(target).stat().st_size == 0:
        raise ValueError('section_fetch_failed')
    return Path(target)


def video_pts(path, owner):
    """Sorted video frame timestamps (seconds) of a local file."""
    command = [media_engine('ffprobe'), '-v', 'error', '-select_streams', 'v:0',
               '-show_entries', 'packet=pts_time,flags', '-of', 'json', str(path)]
    process = owner._start(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    out, _ = process.communicate()
    if process.returncode:
        raise ValueError('section_probe_failed')
    values = sorted(float(p['pts_time']) for p in json.loads(out or b'{}').get('packets', [])
                    if p.get('pts_time') not in (None, 'N/A'))
    if not values:
        raise ValueError('section_has_no_frames')
    return values


def join(pieces, target, owner):
    """Concatenate window pieces (stream copy) into one partial source."""
    if len(pieces) == 1:
        return pieces[0]
    listing = Path(target).with_suffix('.txt')
    listing.write_text(''.join("file '" + str(p).replace("'", "'\\''") + "'\n" for p in pieces), encoding='utf-8')
    command = [media_engine('ffmpeg'), '-v', 'error', '-nostdin', '-n', '-protocol_whitelist', 'file',
               '-f', 'concat', '-safe', '0', '-i', str(listing), '-map', '0', '-c', 'copy', '-f', 'matroska', str(target)]
    process = owner._start(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    _, err = process.communicate()
    Path(str(target) + '.stderr.log').write_bytes(err or b'')
    if process.returncode:
        raise ValueError('section_join_failed')
    return Path(target)


def remapper(pieces, windows, joined, owner):
    """Function mapping original seconds -> seconds relative to the partial source start.

    Each original time is mapped to a frame index inside its window piece
    (pieces keep original timestamps through -copyts), and that frame's
    timestamp in the joined file gives the new time. Mapping is by frame, so
    joining can never shift a cut by a fraction of a frame.
    """
    piece_pts = [video_pts(p, owner) for p in pieces]
    joined_pts = piece_pts[0] if len(pieces) == 1 else video_pts(joined, owner)
    if sum(len(p) for p in piece_pts) != len(joined_pts):
        raise ValueError('section_join_frame_mismatch')
    offsets, total = [], 0
    for p in piece_pts:
        offsets.append(total); total += len(p)
    base = joined_pts[0]

    def remap(seconds, end=False):
        index = next((i for i, (s, e) in enumerate(windows) if s - 1e-6 <= seconds <= e + 1e-6), None)
        if index is None:
            raise ValueError('section_cut_outside_window')
        pts = piece_pts[index]
        # Same rule as the exact renderer: a cut starts (or stops before) the
        # first frame whose timestamp is at or after the requested time.
        frame = bisect_left(pts, seconds - 1e-6)
        if frame >= len(pts):
            if not end:
                raise ValueError('section_cut_outside_window')
            # End exactly at the window's last frame boundary.
            last = joined_pts[offsets[index] + len(pts) - 1]
            step = (pts[-1] - pts[-2]) if len(pts) > 1 else 0.04
            return last + step - base
        return joined_pts[offsets[index] + frame] - base
    return remap


def remap_specs(specs, remap):
    out = []
    for item in specs:
        item = json.loads(json.dumps(item))
        cuts = item['spec'].get('time_cuts') if item.get('kind') in ('video', 'animated') else item['group'].get('time_cuts') if item.get('kind') == 'audio' else None
        for c in cuts or []:
            c['start_seconds'] = round(remap(c['start_seconds']), 6)
            c['end_seconds'] = round(remap(c['end_seconds'], end=True), 6)
            if c['end_seconds'] <= c['start_seconds']:
                raise ValueError('section_cut_has_no_frames')
        out.append(item)
    return out


RETRY_DELAYS = (2.0, 5.0)


def _temporary_403(piece):
    """FFmpeg was refused with HTTP 403 for this window (no other failure)."""
    try:
        text = Path(str(piece) + '.stderr.log').read_text(encoding='utf-8', errors='replace').lower()
    except OSError:
        return False
    return '403' in text and 'forbidden' in text


def download_sections(resolve, specs, duration, folder, owner, progress=None, retried=None, sleep=None):
    """Return (partial_source_path, remapped_specs) or None when a full download is better.

    ``resolve`` is a callable returning the direct streams for the chosen format.
    Windows refused with a temporary HTTP 403 are fetched again (up to twice,
    after 2 s and 5 s) with freshly resolved URLs; finished windows are kept.
    """
    import time
    sleep = sleep or time.sleep
    for item in specs:
        # An output of the whole video needs the whole video.
        if item.get('kind') in ('video', 'animated') and not item['spec'].get('time_cuts'):
            return None
        if item.get('kind') == 'audio' and not item['group'].get('time_cuts'):
            return None
    cuts = all_cuts(specs)
    if not cuts:
        return None
    windows = windows_for(cuts, float(duration or 0))
    if not worthwhile(windows, float(duration or 0)):
        return None
    folder = Path(folder); folder.mkdir(parents=True, exist_ok=True)
    pieces = [folder / f'window-{i:03d}.mkv' for i in range(len(windows))]
    lock = threading.Lock(); finished = set()
    attempts = len(RETRY_DELAYS) + 1
    for attempt in range(attempts):
        # Fresh media URLs on every attempt: YouTube sometimes refuses a URL
        # with 403 and accepts a newly extracted one moments later.
        streams = resolve()
        failed = []

        def one(i):
            try:
                fetch_window(streams, windows[i][0], windows[i][1], pieces[i], owner)
            except ValueError:
                failed.append(i); raise
            with lock:
                finished.add(i)
                if progress:
                    progress(len(finished) / len(windows))
        todo = [i for i in range(len(windows)) if i not in finished]
        errors = []
        with ThreadPoolExecutor(max_workers=min(PARALLEL_WINDOWS, len(todo))) as pool:
            for future in [pool.submit(one, i) for i in todo]:
                try:
                    future.result()
                except Exception as exc:
                    errors.append(exc)
        if not errors:
            break
        if owner.cancelled.is_set() or attempt == attempts - 1 or not all(_temporary_403(pieces[i]) for i in failed) or len(failed) != len(errors):
            raise errors[0]
        for i in failed:   # ffmpeg -n never overwrites: drop the incomplete pieces
            for leftover in (pieces[i], Path(str(pieces[i]) + '.stderr.log')):
                try:
                    leftover.unlink()
                except OSError:
                    pass
        if retried is not None:
            retried(attempt + 1, RETRY_DELAYS[attempt])
        waited = 0.0
        while waited < RETRY_DELAYS[attempt]:
            if owner.cancelled.is_set():
                raise errors[0]
            sleep(0.2); waited += 0.2
    joined = join(pieces, folder / 'sections.mkv', owner)
    remap = remapper(pieces, windows, joined, owner)
    return joined, remap_specs(specs, remap)
