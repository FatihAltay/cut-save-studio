"""Extras for the link download panel.

* storyboard filmstrip (instant thumbnails of the whole video),
* "full quality frame": fetch about one second at the chosen export quality and
  show the exact frame at the playhead (the preview itself is low resolution),
* ready-made cuts from chapters and from SponsorBlock,
* subtitles in any number of languages (manual, automatic and auto-translated),
  saved as SRT; in cut mode they are trimmed and shifted for every output.
"""
import queue
import re
import threading
import tkinter as tk
from pathlib import Path

import localized_widgets as ctk
from localization import RawText
import localization
import ui_theme as brand

T = {
 'strip': ('Hızlı göz atma (tıkla: o ana git)', 'Quick browse (click to jump)', 'تصفح سريع (انقر للانتقال)'),
 'hq_frame': ('Bu karenin tam kalitesini göster', 'Show this frame in full quality', 'عرض هذا الإطار بالجودة الكاملة'),
 'hq_busy': ('Tam kalite kare alınıyor…', 'Fetching full-quality frame…', 'جارٍ جلب الإطار بالجودة الكاملة…'),
 'hq_done': ('Tam kalite kare gösteriliyor (oynatınca önizlemeye döner).', 'Showing the full-quality frame (play to return to the preview).', 'يتم عرض الإطار بالجودة الكاملة.'),
 'hq_failed': ('Tam kalite kare alınamadı.', 'Could not fetch the full-quality frame.', 'تعذّر جلب الإطار بالجودة الكاملة.'),
 'ready_cuts': ('Hazır kesitler', 'Ready-made cuts', 'مقاطع جاهزة'),
 'chapters': ('Bölümlerden kesit oluştur', 'Cuts from chapters', 'مقاطع من الفصول'),
 'sponsor': ('Sponsorları çıkar (SponsorBlock)', 'Remove sponsors (SponsorBlock)', 'إزالة الرعاة (SponsorBlock)'),
 'sponsor_busy': ('SponsorBlock sorgulanıyor (yalnız video kimliği gönderilir)…', 'Asking SponsorBlock (only the video ID is sent)…', 'جارٍ الاستعلام من SponsorBlock…'),
 'sponsor_none': ('SponsorBlock bu video için bölüm bilmiyor.', 'SponsorBlock has no segments for this video.', 'لا توجد مقاطع في SponsorBlock لهذا الفيديو.'),
 'sponsor_done': ('{0} sponsor bölümü çıkarıldı; kalan kısımlar tek videoda birleştirilecek.', '{0} sponsor segments removed; the rest will be joined into one video.', 'تمت إزالة {0} مقطع رعاية.'),
 'sponsor_failed': ('SponsorBlock\'a ulaşılamadı.', 'Could not reach SponsorBlock.', 'تعذّر الوصول إلى SponsorBlock.'),
 'chapters_limit': ('En fazla 20 kesit desteklenir; ilk 20 bölüm eklendi.', 'At most 20 cuts are supported; the first 20 chapters were added.', 'يُدعم 20 مقطعاً كحد أقصى.'),
 'chapters_done': ('{0} bölüm kesit olarak eklendi; her biri ayrı dosya.', '{0} chapters added as cuts, one file each.', 'تمت إضافة {0} فصل كمقاطع.'),
 'subs': ('Altyazılar (.srt)', 'Subtitles (.srt)', 'الترجمات (.srt)'),
 'subs_filter': ('Dil ara (ör. tr, English)', 'Search language (e.g. tr, English)', 'ابحث عن لغة'),
 'subs_manual': ('Yüklenen altyazılar', 'Uploaded subtitles', 'ترجمات مرفوعة'),
 'subs_auto': ('Otomatik (videonun dili dışındakiler bu bilgisayarda çevrilir)', 'Automatic (other languages are translated on this computer)', 'تلقائية (تُترجم اللغات الأخرى على هذا الحاسوب)'),
 'subs_download': ('Seçili altyazıları indir', 'Download selected subtitles', 'تنزيل الترجمات المحددة'),
 'subs_busy': ('Altyazılar indiriliyor…', 'Downloading subtitles…', 'جارٍ تنزيل الترجمات…'),
 'subs_done': ('Altyazılar kaydedildi: {0}', 'Subtitles saved: {0}', 'تم حفظ الترجمات: {0}'),
 'subs_translating': ('Altyazı videonun kendi dilinde indiriliyor, bu bilgisayarda çevrilecek…', 'Downloading captions in the video\'s language; they are translated on this computer…', 'جارٍ تنزيل الترجمة بلغة الفيديو وترجمتها على هذا الحاسوب…'),
 'subs_model': ('Çeviri modeli bir kez indiriliyor: {0}…', 'Downloading the translation model once: {0}…', 'جارٍ تنزيل نموذج الترجمة مرة واحدة: {0}…'),
 'subs_untranslatable': ('bu dil çiftine çeviri yapılamadı', 'no translation for this language pair', 'لا تتوفر ترجمة لهذا الزوج'),
 'subs_failed': ('Altyazılar indirilemedi.', 'Could not download subtitles.', 'تعذّر تنزيل الترجمات.'),
 'subs_none': ('Bu videoda altyazı yok.', 'This video has no subtitles.', 'لا توجد ترجمات لهذا الفيديو.'),
}


def t(key, *args):
    """Turkish source text, translated through the app catalogs (locales/*.json)."""
    from localization import Message
    return RawText(localization.tr(Message(T[key][0], *args)))


def safe_name(value):
    value = re.sub(r'[\x00-\x1f<>:"/\\|?*]', '_', str(value)).strip(' .')[:100]
    return value or 'Altyazi'


def unique(folder, name):
    path = Path(folder) / name; stem, suffix = path.stem, path.suffix; n = 2
    while path.exists():
        path = Path(folder) / f'{stem} ({n}){suffix}'; n += 1
    return path


class Extras:
    def __init__(self, panel):
        self.panel = panel; self.events = queue.Queue(); self.sub_vars = {}; self.metadata = None
        from storyboard_strip import StoryboardStrip
        self.strip_label = ctk.CTkLabel(panel.viewer, text=t('strip'), anchor='w', font=ctk.CTkFont(size=12))
        self.strip = StoryboardStrip(panel.viewer, self.seek, height=60, bg=str(brand.BACKGROUND))
        self.hq_button = ctk.CTkButton(panel.viewer, text=t('hq_frame'), command=self.full_quality_frame, height=32)
        # Ready-made cuts (cut mode)
        self.ready = ctk.CTkFrame(panel.cut_section, fg_color='transparent')
        ctk.CTkLabel(self.ready, text=t('ready_cuts'), font=ctk.CTkFont(size=15, weight='bold'), anchor='w').pack(fill='x', pady=(8, 4))
        row = ctk.CTkFrame(self.ready, fg_color='transparent'); row.pack(fill='x')
        self.chapter_button = ctk.CTkButton(row, text=t('chapters'), command=self.chapters)
        self.sponsor_button = ctk.CTkButton(row, text=t('sponsor'), command=self.sponsors)
        self.chapter_button.pack(side='left', padx=(0, 12)); self.sponsor_button.pack(side='left')
        self.ready_status = ctk.CTkLabel(self.ready, text='', anchor='w', justify='left', wraplength=600)
        self.ready_status.pack(fill='x', pady=4)
        # Subtitles (both modes)
        self.subs = ctk.CTkFrame(panel.body, fg_color=brand.SURFACE)
        ctk.CTkLabel(self.subs, text=t('subs'), font=ctk.CTkFont(size=15, weight='bold'), anchor='w').pack(fill='x', padx=12, pady=(10, 4))
        self.filter = tk.StringVar(); self.filter.trace_add('write', lambda *_: self.fill_languages())
        ctk.CTkEntry(self.subs, textvariable=self.filter, placeholder_text=str(t('subs_filter'))).pack(fill='x', padx=12, pady=4)
        # A plain Tk listbox: a CTkScrollableFrame with hundreds of checkboxes
        # nested inside the panel's own scrollable body made the geometry
        # manager loop forever when the preview opened (UI froze).
        holder = tk.Frame(self.subs, bg=str(brand.SURFACE)); holder.pack(fill='x', padx=12)
        self.lang_list = tk.Listbox(holder, selectmode='multiple', height=8, exportselection=False, activestyle='none',
                                    bg=str(brand.SURFACE_RAISED), fg=str(brand.TEXT_PRIMARY), selectbackground=str(brand.BRAND_BLUE),
                                    selectforeground='white', highlightthickness=0, borderwidth=0, font=('Segoe UI', 10))
        scroll = tk.Scrollbar(holder, orient='vertical', command=self.lang_list.yview)
        self.lang_list.configure(yscrollcommand=scroll.set)
        self.lang_list.pack(side='left', fill='x', expand=True); scroll.pack(side='right', fill='y')
        self.lang_list.bind('<<ListboxSelect>>', lambda e: self._remember_selection())
        self.lang_rows = []; self.sub_selected = set()
        self.subs_button = ctk.CTkButton(self.subs, text=t('subs_download'), command=self.download_subtitles)
        self.subs_button.pack(anchor='w', padx=12, pady=8)
        self.subs_status = ctk.CTkLabel(self.subs, text='', anchor='w', justify='left', wraplength=600)
        self.subs_status.pack(fill='x', padx=12, pady=(0, 10))
        panel.after(150, self.poll)

    # ---------- metadata
    def refresh(self, metadata):
        self.metadata = metadata
        board = (metadata or {}).get('storyboard')
        self.strip.set_board(board, (metadata or {}).get('duration'))
        if board:
            self.strip_label.pack(fill='x', before=self.panel.clock); self.strip.pack(fill='x', pady=(2, 6), before=self.panel.clock)
        else:
            self.strip_label.pack_forget(); self.strip.pack_forget()
        if metadata and metadata.get('quality', {}).get('resolutions'):
            self.hq_button.pack(anchor='w', pady=(0, 8), before=self.panel.clock)
        else:
            self.hq_button.pack_forget()
        chapters = bool((metadata or {}).get('chapters')); sponsor = bool((metadata or {}).get('video_id')) and 'youtube' in str((metadata or {}).get('extractor', '')).lower()
        self.chapter_button.configure(state='normal' if chapters else 'disabled')
        self.sponsor_button.configure(state='normal' if sponsor else 'disabled')
        if metadata and (chapters or sponsor):
            if not self.ready.winfo_manager():
                self.ready.pack(fill='x', pady=(4, 8), before=self.panel.cutlist)
        else:
            self.ready.pack_forget()
        self.ready_status.configure(text='')
        self.sub_selected = set()
        has_subs = bool((metadata or {}).get('subtitles') or (metadata or {}).get('auto_captions'))
        if has_subs:
            self.fill_languages()
            # Below the output choices, so the preview stays at the top.
            self.subs.pack(fill='x', pady=8, after=self.panel.outputs_ui.frame)
        else:
            self.subs.pack_forget()
        self.subs_status.configure(text='')

    def fill_languages(self):
        """Fill the list (filtered); section titles are not selectable."""
        m = self.metadata or {}; needle = self.filter.get().strip().lower()
        self.lang_list.delete(0, 'end'); self.lang_rows = []
        for auto, table in ((False, m.get('subtitles') or {}), (True, m.get('auto_captions') or {})):
            items = [(code, name) for code, name in table.items() if not needle or needle in code.lower() or needle in str(name).lower()]
            if not items:
                continue
            self.lang_list.insert('end', '— ' + str(t('subs_auto' if auto else 'subs_manual')) + ' —')
            self.lang_list.itemconfigure('end', foreground=str(brand.TEXT_SECONDARY), selectbackground=str(brand.SURFACE_RAISED))
            self.lang_rows.append(None)
            for code, name in sorted(items, key=lambda x: str(x[1]).lower())[:400]:
                self.lang_list.insert('end', f'  {name} ({code})'); self.lang_rows.append((code, auto))
                if (code, auto) in self.sub_selected:
                    self.lang_list.selection_set('end')

    def _remember_selection(self):
        visible = {row for row in self.lang_rows if row}
        picked = {self.lang_rows[i] for i in self.lang_list.curselection() if self.lang_rows[i]}
        for i in self.lang_list.curselection():
            if self.lang_rows[i] is None:
                self.lang_list.selection_clear(i)   # section titles
        self.sub_selected = (self.sub_selected - visible) | picked

    # ---------- storyboard / frames
    def seek(self, seconds):
        panel = self.panel
        if getattr(panel, 'exact', None):
            panel.seek(seconds)

    def full_quality_frame(self):
        panel = self.panel
        if not panel.session or not panel.metadata or panel.operation or not getattr(panel, 'exact', None):
            return
        at = panel.relative(panel.current_frame) if hasattr(panel, 'current_frame') else 0.0
        values = panel.values(); session = panel.session
        panel.status.configure(text=t('hq_busy'))

        def work():
            try:
                import tempfile
                from section_download import fetch_window, video_pts
                from desktop_url_download import DesktopRenderer
                from runtime_paths import media_engine
                from bisect import bisect_left
                import subprocess
                from PIL import Image
                owner = DesktopRenderer()
                previous_owner = session.owner; session.owner = owner
                try:
                    streams = [s for s in session.resolve(values) if s['kind'] in ('video', 'av')][:1]
                finally:
                    session.owner = previous_owner
                folder = Path(tempfile.mkdtemp(dir=session.root))
                piece = fetch_window([dict(streams[0], kind='video')], max(0.0, at - 0.25), at + 0.75, folder / 'frame.mkv', owner)
                pts = video_pts(piece, owner); index = min(len(pts) - 1, bisect_left(pts, at - 1e-6))
                image = folder / 'frame.png'
                subprocess.run([media_engine('ffmpeg'), '-v', 'error', '-nostdin', '-i', str(piece), '-vf', f'select=eq(n\\,{index})',
                                '-frames:v', '1', '-pix_fmt', 'rgb24', str(image)], check=True, capture_output=True,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                with Image.open(image) as im:
                    im.load(); self.events.put(('hq', im.convert('RGB')))
            except Exception:
                self.events.put(('hq', None))
        threading.Thread(target=work, daemon=True).start()

    # ---------- ready-made cuts
    def _ensure_cut_mode(self):
        if not self.panel.cut_mode:
            self.panel.switch_mode(True)

    def chapters(self):
        from cut_sources import chapter_cuts
        panel = self.panel; m = self.metadata or {}
        cuts = chapter_cuts(m.get('chapters'), m.get('duration'))
        if not cuts or panel.operation:
            return
        limited = len(cuts) > 20; cuts = cuts[:20]
        self._ensure_cut_mode(); panel.stop()
        for cid in list(panel.model.cuts):
            panel.model.delete(cid)
        if not panel.model.outputs:
            panel.model.group('1')
        for start, end, _ in cuts:
            panel.model.add(start, end)
        panel.model.preset(True)
        for (oid, group), (_, _, title) in zip(panel.model.outputs.items(), cuts):
            group['name'] = safe_name(title)[:80] or group['name']
        panel.selected = None; panel.refresh_lists()
        self.ready_status.configure(text=t('chapters_limit') if limited else t('chapters_done', len(cuts)))

    def sponsors(self):
        m = self.metadata or {}
        if self.panel.operation or not m.get('video_id'):
            return
        self.ready_status.configure(text=t('sponsor_busy')); video_id = m['video_id']; duration = m.get('duration')

        def work():
            try:
                from cut_sources import sponsor_segments, keep_cuts
                segments = sponsor_segments(video_id)
                self.events.put(('sponsor', (segments, keep_cuts([(s, e) for s, e, _ in segments], duration) if segments else [])))
            except Exception:
                self.events.put(('sponsor', None))
        threading.Thread(target=work, daemon=True).start()

    def apply_sponsor_cuts(self, segments, cuts):
        panel = self.panel
        if not segments:
            self.ready_status.configure(text=t('sponsor_none')); return
        self._ensure_cut_mode(); panel.stop()
        for cid in list(panel.model.cuts):
            panel.model.delete(cid)
        if not panel.model.outputs:
            panel.model.group('1')
        for start, end in cuts[:20]:
            panel.model.add(start, end)
        panel.model.preset(False)
        panel.selected = None; panel.refresh_lists()
        self.ready_status.configure(text=t('sponsor_done', len(segments)))

    # ---------- subtitles
    def download_subtitles(self):
        panel = self.panel; m = self.metadata or {}
        chosen = sorted(self.sub_selected)
        if not chosen or not panel.session:
            return
        url = panel.session.url; folder = panel.folder
        title = safe_name(m.get('title') or 'Video')
        groups = [(safe_name(g['name']), [(c['start_seconds'], c['end_seconds']) for c in g['time_cuts']])
                  for g in panel.model.snapshot() if g['time_cuts']] if panel.cut_mode else []
        self.subs_button.configure(state='disabled'); self.subs_status.configure(text=t('subs_busy'))

        def work():
            saved = []
            try:
                import tempfile
                from web.download_api import action
                from desktop_url_download import DesktopRenderer
                from subtitle_tools import parse, to_srt, for_cuts
                def write(cues, tag):
                    if groups:
                        for name, cuts in groups:
                            target = unique(folder, f'{name}.{tag}.srt'); target.write_text(to_srt(for_cuts(cues, cuts)), encoding='utf-8'); saved.append(target.name)
                    else:
                        target = unique(folder, f'{title}.{tag}.srt'); target.write_text(to_srt(cues), encoding='utf-8'); saved.append(target.name)

                def download(langs, auto):
                    job = {'folder': Path(tempfile.mkdtemp(dir=panel.session.root)), 'progress': None}
                    action(job, DesktopRenderer(), url, 'subtitles', langs=langs, auto=auto)
                    files = []
                    for f in job['metadata'].get('files') or []:
                        source = (job['folder'] / f['file']).resolve()
                        if source.parent == job['folder'].resolve():
                            files.append((f['lang'], parse(source.read_text(encoding='utf-8', errors='replace'))))
                    return files

                manual = [c for c, a in chosen if not a]
                fetched = {}
                if manual:
                    for lang, cues in download(manual, False):
                        fetched[lang] = cues
                        write(cues, lang)
                wanted = [c for c, a in chosen if a]
                failed = {}
                if wanted:
                    # Automatic captions: download ONCE in the video's own language,
                    # translate the rest on this computer (YouTube rate-limits its
                    # own translations with HTTP 429).
                    from subtitle_translate import auto_subtitles, code as lang_code
                    original = m.get('caption_language') or 'en'
                    progress = lambda pair: self.events.put(('subs_status', t('subs_model', pair)))
                    def fetch():
                        files = download([original], True)
                        if not files:
                            raise ValueError('subtitles_not_available')
                        return files[0][1]
                    # Automatic speech captions have no punctuation, so the
                    # translator got 300-character run-ons and garbled them.
                    # Uploaded captions in the video's language are punctuated:
                    # translate from those when the video has them.
                    source_key = next((k for k in (m.get('subtitles') or {}) if lang_code(k) == lang_code(original)), None)
                    def fetch_source():
                        if source_key in fetched:
                            return fetched[source_key]
                        try:
                            files = download([source_key], False)
                        except Exception:
                            files = []
                        return files[0][1] if files else fetch()
                    same = [c for c in wanted if lang_code(c) == lang_code(original)]
                    other = [c for c in wanted if c not in same]
                    self.events.put(('subs_status', t('subs_translating')))
                    results = {}
                    if same:
                        found, failed = auto_subtitles(fetch, original, same, progress)
                        results.update(found)
                    if other:
                        found, missed = auto_subtitles(fetch_source if source_key else fetch, original, other, progress)
                        results.update(found); failed = {**failed, **missed}
                    for lang, cues in results.items():
                        write(cues, f'{lang}.auto' if lang in same else f'{lang}.auto-translated')
                if failed:
                    saved.append('(' + ', '.join(failed) + ': ' + str(t('subs_untranslatable')) + ')')
                self.events.put(('subs', saved))
            except Exception:
                self.events.put(('subs', None if not saved else saved))
        threading.Thread(target=work, daemon=True).start()

    # ---------- UI thread
    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == 'hq':
                    panel = self.panel
                    if value is None:
                        panel.status.configure(text=t('hq_failed'))
                    else:
                        panel.stop(); panel.display_image = value
                        panel.still.place(relx=.5, rely=.5, anchor='center', relwidth=1, relheight=1); panel.resize_still()
                        panel.status.configure(text=t('hq_done'))
                elif kind == 'sponsor':
                    if value is None:
                        self.ready_status.configure(text=t('sponsor_failed'))
                    else:
                        self.apply_sponsor_cuts(*value)
                elif kind == 'subs_status':
                    self.subs_status.configure(text=value)
                elif kind == 'subs':
                    self.subs_button.configure(state='normal')
                    if value:
                        self.subs_status.configure(text=t('subs_done', ', '.join(value[:6]) + (' …' if len(value) > 6 else '')))
                    else:
                        self.subs_status.configure(text=t('subs_failed'))
        except queue.Empty:
            pass
        if self.panel.winfo_exists():
            self.panel.after(150, self.poll)


def install(panel):
    panel.extras = Extras(panel)
    return panel.extras
