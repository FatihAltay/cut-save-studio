"""In-process channel jobs for the desktop app (no web service).

Same audited yt-dlp worker (web.download_api.action) the former web route used,
but the job lives in this process and results are copied straight to the
user's chosen folder.
"""
import shutil
import tempfile
import threading
import uuid
from pathlib import Path

from web.channel_media import filename, tab_url

# Highest available quality: video-only streams get the matching audio added
# and merged locally by the worker pipeline.
VIDEO_SELECTOR = ('bestvideo[protocol=https]/bestvideo[protocol=m3u8_native]/'
                  'best[protocol=https]/best[protocol=http]/best[protocol=m3u8_native]')


def text_file(folder, stem, lines):
    path = Path(folder) / (stem + '.txt')
    path.write_text('\n'.join(str(x) for x in lines if x is not None) + '\n', encoding='utf-8')
    return path


class LocalChannelClient:
    def __init__(self, root=None):
        self.temp = None if root else tempfile.TemporaryDirectory(prefix='scs-channel-')
        self.root = Path(root or self.temp.name)
        self.jobs = {}
        self.lock = threading.RLock()
        self.user = None

    def _launch(self, work):
        from desktop_url_download import DesktopRenderer
        jid = uuid.uuid4().hex
        folder = self.root / jid
        folder.mkdir(parents=True)
        job = {'id': jid, 'state': 'running', 'folder': folder, 'progress': None,
               'owner': DesktopRenderer(), 'error': None}
        with self.lock:
            self.jobs[jid] = job

        def run():
            try:
                work(job, job['owner'])
                job['state'] = 'completed'
            except Exception as exc:  # reported to the panel, never raised in Tk
                job['error'] = str(exc)
                job['state'] = 'cancelled' if job['owner'].cancelled.is_set() else 'failed'
        threading.Thread(target=run, daemon=True).start()
        return self._public(job)

    @staticmethod
    def _public(job):
        return {k: v for k, v in job.items() if k in ('id', 'state', 'progress', 'error', 'metadata')}

    def _job(self, jid):
        with self.lock:
            job = self.jobs.get(jid)
        if job is None:
            raise ValueError('job_missing')
        return job

    def _page(self, jid):
        job = self._job(jid)
        if job['state'] != 'completed' or not isinstance(job.get('metadata', {}).get('items'), list):
            raise ValueError('channel_inspection_required')
        return job

    def request(self, path, method='GET', body=None):
        from web.download_api import action
        if path == 'channel/inspect':
            url = body['url']; page = int(body.get('page', 1)); tab = body.get('tab', 'original')
            tab_url(url, tab)
            from desktop_url_download import public_url
            public_url(url)
            return self._launch(lambda job, owner: action(job, owner, url, 'channel', page=page, tab=tab))
        if path == 'channel/start':
            page = self._page(body['page_job']); meta = page['metadata']
            kind = body['kind']; item = body.get('item', '')
            channel = filename(meta['channel'])
            if kind == 'channel_description':
                def work(job, owner):
                    path = text_file(job['folder'], 'channel', [meta['channel'], meta.get('channel_url'), '',
                                                                 meta.get('description') or ''])
                    job['result_path'] = path; job['download_name'] = channel + '_açıklama.txt'
                return self._launch(work)
            if kind in ('description', 'subtitles'):
                entry = next((e for e in meta['items'] if e['id'] == item), None)
                if not entry or entry.get('collection'):
                    raise ValueError('unavailable_or_live_video')
                stem = channel + '_' + filename(entry['title'] + '_' + entry['id'])
                if kind == 'description':
                    def work(job, owner):
                        action(job, owner, entry['url'], 'inspect')
                        m = job['metadata']
                        path = text_file(job['folder'], 'description', [m.get('title'), m.get('webpage_url') or entry['url'],
                                                                         m.get('upload_date'), '', m.get('description') or ''])
                        job['result_path'] = path; job['download_name'] = stem + '_açıklama.txt'
                    return self._launch(work)
                langs = [x for x in body.get('langs') or [] if x][:50]
                auto = bool(body.get('auto'))

                def work(job, owner):
                    from subtitle_tools import parse, to_srt
                    def download(langs, automatic):
                        sub = {'folder': job['folder'] / ('auto' if automatic else 'manual'), 'progress': None}
                        sub['folder'].mkdir(exist_ok=True)
                        action(sub, owner, entry['url'], 'subtitles', langs=langs, auto=automatic)
                        found = []
                        for f in sub['metadata'].get('files') or []:
                            source = (sub['folder'] / f['file']).resolve()
                            if source.parent == sub['folder'].resolve():
                                found.append((f['lang'], parse(source.read_text(encoding='utf-8', errors='replace'))))
                        return found, sub['metadata']
                    paths = []
                    def write(lang_tag, cues):
                        target = job['folder'] / f"{stem}.{lang_tag}.srt"
                        target.write_text(to_srt(cues), encoding='utf-8'); paths.append(target)
                    if not auto:
                        for lang, cues in download(langs, False)[0]:
                            write(lang, cues)
                    else:
                        # One download in the video's own language, the rest
                        # translated on this computer (YouTube rate-limits its own).
                        from subtitle_translate import auto_subtitles
                        probe = {'folder': job['folder'] / 'probe', 'progress': None}; probe['folder'].mkdir()
                        action(probe, owner, entry['url'], 'inspect')
                        original = probe['metadata'].get('caption_language') or 'en'
                        def fetch():
                            found = download([original], True)[0]
                            if not found:
                                raise ValueError('subtitles_not_available')
                            return found[0][1]
                        results, failed = auto_subtitles(fetch, original, langs)
                        for lang, cues in results.items():
                            write(f'{lang}.auto' if lang == original else f'{lang}.auto-translated', cues)
                        job['failed_languages'] = failed
                    if not paths:
                        raise ValueError('subtitles_not_available')
                    job['result_paths'] = paths
                return self._launch(work)
            if kind == 'video':
                entry = next((e for e in meta['items'] if e['id'] == item), None)
                if not entry or entry['live'] or entry.get('collection'):
                    raise ValueError('unavailable_or_live_video')
                url, operation, selector = entry['url'], 'download', VIDEO_SELECTOR
                name = entry['title'] + '_' + entry['id']
            else:
                key = 'thumb-' + item if kind == 'thumbnail' else kind
                asset = meta.get('assets', {}).get(key)
                if not asset:
                    raise ValueError('channel_image_missing')
                url, operation, selector = asset['url'], 'image', None
                name = asset['name'] + ('_' + item if item else '')

            def work(job, owner):
                from transient_retry import action_with_retry
                attempt = {'n': 0}
                def make_job():
                    attempt['n'] += 1
                    sub = {'folder': job['folder'] / f'try-{attempt["n"]}', 'progress': None}
                    sub['folder'].mkdir()
                    return sub
                done = action_with_retry(make_job, owner, url, operation, selector)
                job['result_path'] = done['result_path']
                job['download_name'] = filename(meta['channel']) + '_' + filename(name) + Path(job['result_path']).suffix
            return self._launch(work)
        if path.startswith('jobs/'):
            parts = path.split('/')
            job = self._job(parts[1])
            if len(parts) == 3 and parts[2] == 'cancel':
                job['owner'].cancel()
            return self._public(job)
        raise ValueError('unsupported_request')

    def channel_preview(self, job_id, item):
        job = self._page(job_id)
        name = job['metadata'].get('previews', {}).get(item)
        if not name:
            raise ValueError('preview_missing')
        path = (job['folder'] / name).resolve()
        if path.parent != job['folder'].resolve():
            raise ValueError('preview_missing')
        data = path.read_bytes()
        if len(data) > 8_000_000:   # full-width banner previews are a few MB at most
            raise ValueError('preview_budget')
        return data

    def save_channel_result(self, job_id, folder):
        job = self._job(job_id)
        if job['state'] != 'completed':
            raise ValueError('job_not_completed')
        folder = Path(folder)
        if not folder.is_dir():
            raise ValueError('output_folder_missing')
        if job.get('result_paths'):
            return ', '.join(self._copy(p, Path(p).name, folder) for p in job['result_paths'])
        return self._copy(job['result_path'], job.get('download_name') or Path(job['result_path']).name, folder)

    @staticmethod
    def _copy(source, name, folder):
        name = Path(name)
        destination = folder / name.name
        n = 2
        while destination.exists():
            destination = folder / f'{name.stem} ({n}){name.suffix}'; n += 1
        partial = destination.with_name(destination.name + '.partial')
        shutil.copyfile(source, partial)
        partial.rename(destination)
        return str(destination)

    def close(self):
        for job in list(self.jobs.values()):
            job['owner'].cancel()
        if self.temp:
            try:
                self.temp.cleanup()
            except OSError:
                pass
