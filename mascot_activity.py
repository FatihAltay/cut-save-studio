"""What the app is doing right now, for the mascot (read from the Tk thread).

One call merges every place where user-visible work runs: the Download tab
session (link resolution, download, conversion), audio and photo downloads,
subtitles, the Convert tab (single file and batch window), the Pixel Art tab,
channel downloads and Video -> Photo. Every read is a plain attribute or
widget lookup; a source that is missing or fails is skipped.

activity(app) -> {'kind': 'idle'|'resolving'|'downloading'|'converting',
                  'progress': float 0..1 or None, 'label': str or None,
                  'source': str or None, 'jobs': [{'name', 'state', 'progress'}]}
Finished/failed is not reported here: the mascot detects the edge itself
(was busy, now idle) with outcome(app, source).
"""
from pathlib import Path

CONVERT_STAGES = ('render', 'exact-index', 'audio-analysis', 'validated')


def _text(widget):
    try:
        return str(widget.cget('text'))
    except Exception:
        return None


def _exists(widget):
    try:
        return widget is not None and bool(widget.winfo_exists())
    except Exception:
        return False


def _download(app, out):
    p = getattr(app, 'public_url_panel', None)
    if p is None:
        return False
    s = getattr(p, 'session', None)
    op = getattr(p, 'operation', None)
    if op and s is not None and not s.done.is_set() and (getattr(p, 'revealed', False) or op != 'inspect'):
        pr = dict(getattr(s, 'progress', None) or {})
        stage = pr.get('stage')
        progress = pr.get('progress')
        if progress is not None and pr.get('output_count'):
            progress = (pr.get('output_index', 0) + progress) / pr['output_count']
        if op in ('inspect', 'prepare'):
            kind = 'resolving'
        elif stage in CONVERT_STAGES:
            kind = 'converting'
        else:
            kind = 'downloading'
        out.update(kind=kind, progress=progress, source='download', codec=pr.get('codec'), stage=stage)
        if pr.get('output_name'):
            out['jobs'].append({'name': pr['output_name'], 'state': kind, 'progress': progress})
        name = getattr(s, 'metadata', None) or {}
        if isinstance(name, dict) and name.get('title') and kind != 'resolving':
            out['jobs'].insert(0, {'name': str(name['title']), 'state': kind, 'progress': progress})
        return True
    update = getattr(p, 'site_update', None)
    if update is not None and not update.done.is_set():
        out.update(kind='resolving', progress=None, source='download')
        return True
    job = getattr(p, 'asset_job', None)
    if job is not None and not job.done.is_set():
        out.update(kind='downloading', progress=None, source='audio')
        return True
    box = getattr(p, 'photo_box', None)
    worker = getattr(box, 'worker', None)
    if worker is not None and worker.is_alive():
        out.update(kind='downloading', progress=None, source='photo')
        return True
    extras = getattr(p, 'extras', None)
    button = getattr(extras, 'subs_button', None)
    try:
        if button is not None and button.cget('state') == 'disabled':
            out.update(kind='downloading', progress=None, source='subtitles')
            return True
    except Exception:
        pass
    return False


def _convert(app, out):
    button = getattr(app, 'btn_donustur_baslat', None)
    try:
        running = button is not None and button.cget('state') == 'disabled'
    except Exception:
        running = False
    batch = getattr(app, '_batch_window', None)
    batch_running = _exists(batch) and getattr(batch, 'running', False)
    if not running and not batch_running:
        return False
    progress = None
    try:
        progress = float(app.c_prog_bar.get())
    except Exception:
        pass
    out.update(kind='converting', progress=progress, source='batch' if batch_running else 'convert')
    if batch_running:
        try:
            out['progress'] = float(batch.progress.get())
        except Exception:
            pass
        for item in getattr(batch, 'items', ()):
            for fmt, state in getattr(item, 'status', {}).items():
                out['jobs'].append({'name': f'{Path(item.path).name} → {fmt}', 'state': state, 'progress': None})
    else:
        try:
            source = app.donustur_kaynak_yolu if hasattr(app, 'donustur_kaynak_yolu') else None
            if source:
                out['jobs'].append({'name': Path(str(source)).name, 'state': 'converting', 'progress': progress})
        except Exception:
            pass
    return True


def _pixel(app, out):
    studio = getattr(app, 'pixel_studio', None)
    if studio is None or not getattr(studio, 'running', False):
        return False
    progress = None
    try:
        progress = float(studio.progress.get())
    except Exception:
        pass
    out.update(kind='converting', progress=progress, source='pixel')
    for item in getattr(studio, 'items', ()):
        out['jobs'].append({'name': Path(str(item.path)).name, 'state': getattr(item, 'state', ''), 'progress': None})
    return True


def _channel(app, out):
    win = getattr(app, 'channel_window', None)
    if not _exists(win) or not getattr(win, 'busy', False):
        return False
    job = {}
    try:
        job = win.client.jobs.get(win.active, {}) if win.active else {}
    except Exception:
        pass
    out.update(kind='downloading', progress=job.get('progress'), source='channel')
    return True


def _frames(app, out):
    for child in app.winfo_children():
        if type(child).__name__ == 'FrameWindow' and _exists(child) and getattr(child, 'busy', False):
            out.update(kind='converting', progress=None, source='frame')
            return True
    return False


def activity(app):
    out = {'kind': 'idle', 'progress': None, 'label': None, 'source': None, 'jobs': []}
    for source in (_download, _convert, _pixel, _channel, _frames):
        try:
            if source(app, out):
                break
        except Exception:
            continue
    p = out.get('progress')
    if p is not None:
        try:
            out['progress'] = max(0.0, min(1.0, float(p)))
        except (TypeError, ValueError):
            out['progress'] = None
    return out


def outcome(app, source):
    """'done', 'error' or 'cancelled' for a source that just stopped being busy."""
    try:
        if source in ('download', 'audio'):
            p = app.public_url_panel
            if source == 'audio' and p.asset_job is not None:
                state = p.asset_job.state
            else:
                state = getattr(p.session, 'state', '')
            return {'completed': 'done', 'failed': 'error', 'cancelled': 'cancelled'}.get(state, 'done')
        if source in ('convert', 'batch'):
            text = getattr(app.lbl_c_durum, '_source_text', {}).get('text')
            text = str(getattr(text, 'source', text) or '')
            if text.startswith('Hata'):
                return 'error'
            if text.startswith('İptal'):
                return 'cancelled'
            return 'done'
        if source == 'pixel':
            items = getattr(app.pixel_studio, 'items', ())
            return 'error' if any(getattr(i, 'state', '') == 'failed' for i in items) else 'done'
    except Exception:
        pass
    return 'done'
