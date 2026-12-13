"""Modern desktop project import/relink/render screen. No automatic downloads."""
import queue
import threading
from pathlib import Path
from tkinter import filedialog
import localized_widgets as ctk
from localization import RawText
from portable_project import load, relink_near_selection, source_references
from native_project_render import PortableRenderer, render_manifest


class ProjectHandoffDialog(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app)
        self.title('Web projesini masaüstünde aç / Open web project')
        self.geometry('760x600')
        self.manifest = None
        self.bindings = {}
        self.selected_paths = []
        self.busy = False
        self.closing = False
        self.owner = PortableRenderer()
        self.events = queue.Queue()
        self.protocol('WM_DELETE_WINDOW', self.close)
        body = ctk.CTkScrollableFrame(self)
        body.pack(fill='both', expand=True, padx=16, pady=16)
        ctk.CTkLabel(body, text='Web projesi: kesitler, yazılar, katmanlar ve dosya başına dönüşüm ayarları.\n'
                    'Web project: cuts, captions, layers and per-file conversion settings.\n'
                    'Özgün dosyaları yeniden seçin; içerik SHA-256 + boyut ile doğrulanır.\n'
                    'Select one original; matching files in that same folder are found automatically.\n'
                    'Bir özgün dosyayı seçin; aynı klasördeki eşleşen kaynaklar otomatik bulunur.\n'
                    'Alt klasörler ve bağlantılar taranmaz / No subfolders or symlinks are scanned.\n'
                    'Bulut eşitleme yok / No cloud sync. Yerel disk ve bellek gerekir / Local disk and memory required.',
                    wraplength=680, justify='left').pack(fill='x', pady=8)
        self.open_button = ctk.CTkButton(body, text='1. Proje seç / sürükle-bırak · Open / drop project', command=self.choose_project)
        self.open_button.pack(fill='x', pady=6)
        self.sources_button = ctk.CTkButton(body, text='2. Kaynak seç / sürükle-bırak · Locate / drop originals', command=self.choose_sources, state='disabled')
        self.sources_button.pack(fill='x', pady=6)
        self.summary = ctk.CTkLabel(body, text='', wraplength=680, justify='left', anchor='w')
        self.summary.pack(fill='x', pady=12)
        self.render_button = ctk.CTkButton(body, text='3. Çıktı klasörünü seç ve işle / Choose output folder and render', command=self.render, state='disabled')
        self.render_button.pack(fill='x', pady=6)
        self.cancel_button = ctk.CTkButton(body, text='İptal / Cancel', command=lambda: self.owner.cancel(), state='disabled')
        self.cancel_button.pack(fill='x', pady=6)
        self.progress = ctk.CTkProgressBar(body)
        self.progress.set(0)
        self.progress.pack(fill='x', pady=8)
        self.status = ctk.CTkLabel(body, text='', wraplength=680, justify='left')
        self.status.pack(fill='x')
        from native_drop import attach
        self.file_drop=attach(body,self.drop_files,self.status)
        self.project_drop=attach(self.open_button,self.drop_project,self.status)
        self.sources_drop=attach(self.sources_button,self.choose_sources,self.status)
        self.after(100, self.poll)

    def refresh(self):
        self.open_button.configure(state='disabled' if self.busy else 'normal')
        self.sources_button.configure(state='normal' if self.manifest and not self.busy else 'disabled')
        complete = self.manifest and all(key in self.bindings for key, _ in source_references(self.manifest))
        self.render_button.configure(state='normal' if complete and not self.busy else 'disabled')
        self.cancel_button.configure(state='normal' if self.busy else 'disabled')
        if not self.manifest:
            return
        manifest = self.manifest
        if manifest['operation'] == 'edit':
            project = manifest['project']
            settings = project['settings']
            details = f"{len(project['clips'])} kesit / clips · {settings['container']} · {settings['video_codec']} / {settings['audio_codec']} · {settings['bitrate_kbps']} kbps · {settings['compression']}"
        else:
            details = '\n'.join(f"{item['name']} → {item['settings']['format']} · {item['settings'].get('video_codec', '')} · {item['settings'].get('bitrate_kbps', '')} kbps · {item['settings'].get('compression', 'none')}"
                                for item in manifest['items'])
        sources = '\n'.join(('✓ ' if key in self.bindings else '○ Eksik / Missing: ') + (ref.get('name') or f'Missing file {index + 1}') + ' · ' + ref['sha256'][:12]
                            for index, (key, ref) in enumerate(source_references(manifest)))
        self.summary.configure(text=RawText(f"{manifest['name']}\n{details}\n\n{sources}"))

    def drop_files(self, paths):
        if self.busy:return
        if len(paths)==1 and Path(paths[0]).suffix.lower()=='.json':self.drop_project(paths)
        elif self.manifest:self.choose_sources(paths)
        else:self.status.configure(text='Önce proje JSON dosyasını ekleyin. / Add the project JSON file first.')

    def drop_project(self, paths):
        if self.busy:return
        from native_drop import single_path
        try:self.choose_project(single_path(paths,{'.json'}))
        except (ValueError,OSError) as exc:self.status.configure(text=RawText(str(exc)))

    def choose_project(self, path=None):
        if self.busy:
            return
        if path is None:path = filedialog.askopenfilename(parent=self, title='Web proje dosyası / Web project', filetypes=[('Cut Save Studio project', '*.cssproject.json'), ('JSON', '*.json')])
        if not path:
            return
        try:
            manifest = load(path)
            self.manifest, self.bindings, self.selected_paths = manifest, {}, []
            self.status.configure(text='Proje yüklendi. Kaynakları yeniden seçin. / Project loaded. Relink original media.')
            self.refresh()
        except Exception as exc:
            self.status.configure(text=RawText(str(exc)))

    def start(self, kind, work):
        if self.busy:
            return
        self.busy = True
        self.owner = PortableRenderer()
        self.refresh()
        self.status.configure(text='İşleniyor… / Working…')
        def run():
            try:
                self.events.put((kind, work(), None))
            except Exception as exc:
                self.events.put((kind, None, exc))
        threading.Thread(target=run, daemon=True).start()

    def choose_sources(self, selected=None):
        if self.busy or not self.manifest:
            return
        if selected is None:selected = filedialog.askopenfilenames(parent=self, title='Özgün video, fotoğraf ve ses / Original video, photo and audio')
        if not selected:
            return
        from native_drop import single_path
        try:selected=[single_path([path]) for path in selected]
        except (ValueError,OSError) as exc:
            self.status.configure(text=RawText(str(exc)));return
        self.start('relink', lambda: relink_near_selection(self.manifest, selected, self.owner.cancelled,
                                                         previous_bindings=self.bindings))

    def render(self):
        if self.busy or not self.manifest:
            return
        folder = filedialog.askdirectory(parent=self, title='Çıktı klasörü / Output folder', mustexist=True)
        if not folder:
            return
        self.progress.set(0)
        self.start('render', lambda: render_manifest(self.manifest, self.bindings, folder, self.owner,
                                                    lambda value: self.events.put(('progress', value, None))))

    def poll(self):
        while not self.events.empty():
            kind, result, error = self.events.get()
            if kind == 'progress':
                self.progress.set(result)
                continue
            self.busy = False
            if error:
                from edit_engine import RenderCancelled
                text = 'İptal edildi / Cancelled' if isinstance(error, RenderCancelled) else str(error)
                self.status.configure(text=RawText(text))
            elif kind == 'relink':
                self.bindings, missing = result
                self.status.configure(text=f'{len(missing)} eksik/eşleşmeyen kaynak / missing or mismatched sources' if missing else 'Tüm kaynaklar doğrulandı / All sources verified')
            else:
                self.status.configure(text=RawText('Tamamlandı / Complete:\n' + '\n'.join(row['path'] for row in result)))
            self.refresh()
        if self.closing and not self.busy:
            self.destroy()
            return
        self.after(100, self.poll)

    def close(self):
        if self.busy:
            self.closing = True
            self.owner.cancel()
            self.status.configure(text='Durduruluyor… / Stopping…')
        else:
            self.destroy()


def install(app):
    def open_project():
        dialog = getattr(app, 'project_handoff_dialog', None)
        if dialog is not None and dialog.winfo_exists():
            dialog.lift()
        else:
            app.project_handoff_dialog = ProjectHandoffDialog(app)
    app.open_web_project = open_project
    app.project_handoff_button = ctk.CTkButton(app.modern_working_area.primary,
                                             text='Web projesini aç / Open web project', command=open_project)
    app.project_handoff_button.pack(fill='x', pady=(0, 12))
