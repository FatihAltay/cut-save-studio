"""Batch conversion queue window (Modern only; Classic never imports this).

Add many files or folders, set one rule per kind ("all photos to GIF"), then
select files in the list to exclude them, give them other formats instead, or
add extra formats. The queue runs the existing single-file converter one job
after another; a failed file never stops the queue and no dialog interrupts it.
"""
import os
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog
import localized_widgets as ctk
from localization import Message, RawText, tr
from batch_convert import (KINDS, KIND_LABELS, SUPPORTED_SUFFIXES, Item, Plan, formats_by_kind, image_options,
                           kind_of)

NO_RULE = 'Dönüştürme yok'
MAX_FILES = 2000
STATUS = {'queued': 'Bekliyor', 'running': 'Dönüştürülüyor', 'done': 'Tamamlandı', 'failed': 'Hata',
          'interrupted': 'Durduruldu', 'unsupported': 'Desteklenmiyor'}


class QuietDialogs:
    """Stands in for the converter's message boxes while the queue runs."""

    def __init__(self, sink):
        self.sink = sink

    def _record(self, kind, title='', message='', **_):
        self.sink.append((kind, str(tr(message)) if message else ''))
        return True

    def showerror(self, *a, **k): return self._record('error', *a, **k)
    def showwarning(self, *a, **k): return self._record('warning', *a, **k)
    def showinfo(self, *a, **k): return self._record('info', *a, **k)


REVEALED_ALPHA = 0.999  # 254/255, indistinguishable from opaque


class BatchWindow(ctk.CTkToplevel):
    def __init__(self, app, paths=()):
        super().__init__(app)
        # Invisible until built and painted: the window was filmed appearing
        # empty, then as grey placeholder boxes, then styled (four frames).
        self._hidden_until_painted = self._hide_while_building()
        self.app = app; self.module = sys.modules[type(app).__module__]
        self.title(tr('Toplu dönüştürme kuyruğu')); self.geometry('1040x720'); self.minsize(820, 560)
        self.items = []; self.by_path = {}; self.plan = Plan(); self.probes = queue.SimpleQueue()
        self.running = False; self.stop = threading.Event(); self.events = queue.SimpleQueue()
        self.folder = Path(getattr(app, 'c_hedef_klasor', '') or Path.home())
        self.build()
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.after(100, self.poll)
        self._mode = None
        if paths:
            self.add_paths(paths)
        if self._hidden_until_painted:
            self.after(0, self._reveal)

    def _hide_while_building(self):
        try:
            self.attributes('-alpha', 0.0)
            return True
        except tk.TclError:
            return False

    def _reveal(self, tries=0):
        """Show the window once mapped and painted (CTk maps it a moment later)."""
        try:
            if not self.winfo_exists():
                return
            if not self.winfo_ismapped() and tries < 40:
                self.after(25, lambda: self._reveal(tries + 1))
                return
            # Not update(): it does not return while timers are due again and again.
            import startup_batch
            startup_batch.drain_paint(self)
            # Below 1.0: Tk would drop the layered style and throw the painted
            # window away for one (black) frame.
            self.attributes('-alpha', REVEALED_ALPHA)
        except tk.TclError:
            pass

    # ---- layout ---------------------------------------------------------
    def build(self):
        top = ctk.CTkFrame(self, fg_color='transparent'); top.pack(fill='x', padx=16, pady=(14, 6))
        ctk.CTkButton(top, text='Dosya ekle', width=120, command=self.pick_files).pack(side='left')
        ctk.CTkButton(top, text='Klasör ekle', width=120, command=self.pick_folder).pack(side='left', padx=8)
        ctk.CTkButton(top, text='Seçilenleri listeden çıkar', width=190, command=self.remove_selected).pack(side='left')
        self.count = ctk.CTkLabel(top, text=''); self.count.pack(side='right')

        rules = ctk.CTkFrame(self); rules.pack(fill='x', padx=16, pady=6)
        ctk.CTkLabel(rules, text='Kurallar: her türün hedef formatı', anchor='w',
                     font=ctk.CTkFont(size=15, weight='bold')).grid(row=0, column=0, columnspan=3, sticky='w', padx=12, pady=(10, 4))
        self.rule_menus = {}; self.kind_folder_buttons = {}
        for col, kind in enumerate(KINDS):
            ctk.CTkLabel(rules, text=Message('Bütün {0} dosyaları', Message(KIND_LABELS[kind])), anchor='w').grid(row=1, column=col, sticky='w', padx=12, pady=(0, 2))
            menu = ctk.CTkOptionMenu(rules, values=[NO_RULE], width=190, command=lambda v, k=kind: self.rule_changed(k, v))
            menu.set(NO_RULE); menu.grid(row=2, column=col, sticky='w', padx=12, pady=(0, 4))
            self.rule_menus[kind] = menu
            folder = ctk.CTkButton(rules, text='Klasör: ana klasör', width=190, height=26,
                                   command=lambda k=kind: self.pick_kind_folder(k))
            folder.grid(row=3, column=col, sticky='w', padx=12, pady=(0, 10))
            self.kind_folder_buttons[kind] = folder

        lst = ctk.CTkFrame(self); lst.pack(fill='both', expand=True, padx=16, pady=6)
        ctk.CTkLabel(lst, text='Dosyalar: Ctrl veya Shift ile birden çok dosya seçin', anchor='w').pack(fill='x', padx=12, pady=(8, 4))
        holder = tk.Frame(lst); holder.pack(fill='both', expand=True, padx=12, pady=(0, 10))
        self.listbox = tk.Listbox(holder, selectmode='extended', activestyle='none', borderwidth=0, highlightthickness=1,
                                  font=('Segoe UI', 10))
        bar = ctk.CTkScrollbar(holder, command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=bar.set)
        self.listbox.pack(side='left', fill='both', expand=True); bar.pack(side='right', fill='y')
        self.listbox.bind('<<ListboxSelect>>', lambda e: self.selection_changed())

        sel = ctk.CTkFrame(self); sel.pack(fill='x', padx=16, pady=6)
        ctk.CTkLabel(sel, text='Seçilen dosyalar:', anchor='w').pack(side='left', padx=(12, 8), pady=10)
        self.selection_format = ctk.CTkOptionMenu(sel, values=['—'], width=190); self.selection_format.pack(side='left')
        for text, mode in (('Yalnız bu formata', 'only'), ('Ek olarak bu formata', 'add')):
            ctk.CTkButton(sel, text=text, width=150, command=lambda m=mode: self.apply_selection(m)).pack(side='left', padx=(8, 0))
        ctk.CTkButton(sel, text='Hariç tut', width=100, command=lambda: self.apply_selection('skip')).pack(side='left', padx=(8, 0))
        ctk.CTkButton(sel, text='Klasör seç', width=100, command=self.pick_selection_folder).pack(side='left', padx=(8, 0))
        ctk.CTkButton(sel, text='Kurala döndür', width=120, command=lambda: self.apply_selection('reset')).pack(side='left', padx=(8, 12))

        bottom = ctk.CTkFrame(self, fg_color='transparent'); bottom.pack(fill='x', padx=16, pady=(6, 14))
        ctk.CTkButton(bottom, text='Çıktı klasörü', width=120, command=self.pick_output).pack(side='left')
        self.folder_label = ctk.CTkLabel(bottom, text=RawText(str(self.folder)), anchor='w'); self.folder_label.pack(side='left', padx=8)
        self.split_box = ctk.CTkCheckBox(bottom, text='Her formatı ayrı alt klasöre koy', command=self.split_changed)
        self.split_box.pack(side='left', padx=(12, 0))
        self.start_button = ctk.CTkButton(bottom, text='Kuyruğu başlat', width=150, command=self.start)
        self.start_button.pack(side='right')
        self.stop_button = ctk.CTkButton(bottom, text='Durdur', width=100, command=self.request_stop, state='disabled')
        self.stop_button.pack(side='right', padx=8)
        info = ctk.CTkFrame(self, fg_color='transparent'); info.pack(fill='x', padx=16, pady=(0, 12))
        self.progress = ctk.CTkProgressBar(info, height=6); self.progress.set(0); self.progress.pack(fill='x')
        self.summary = ctk.CTkLabel(info, text='', anchor='w', justify='left'); self.summary.pack(fill='x', pady=(6, 0))
        self.restyle()

    def restyle(self):
        try:
            from desktop_workspace_colors import PALETTES
            mode = getattr(getattr(self.app, 'theme_transition', None), 'value', 'dark')
            p = PALETTES.get(mode, PALETTES['dark'])
            # Same boxed monochrome controls as the Modern workspace.
            self.configure(fg_color=p['canvas'])

            def visit(widget, bg):
                for child in widget.winfo_children():
                    child_bg = bg
                    if isinstance(child, ctk.CTkButton):
                        if child is self.start_button:
                            child.configure(fg_color=p['action'], hover_color=p['hover'], text_color=p['onprimary'],
                                            text_color_disabled=p['disabled_text'], border_width=0, bg_color=bg)
                        else:
                            child.configure(fg_color=p['neutralhover'], hover_color=p['selection'], text_color=p['text'],
                                            text_color_disabled=p['muted'], border_width=1, border_color=p['controlborder'], bg_color=bg)
                    elif isinstance(child, ctk.CTkOptionMenu):
                        child.configure(fg_color=p['neutralhover'], button_color=p['neutralhover'], button_hover_color=p['selection'],
                                        text_color=p['text'], dropdown_fg_color=p['panel'], dropdown_hover_color=p['selection'],
                                        dropdown_text_color=p['text'], bg_color=bg)
                    elif isinstance(child, ctk.CTkProgressBar):
                        child.configure(fg_color=p['divider'], progress_color=p['action'], bg_color=bg)
                    elif isinstance(child, ctk.CTkLabel):
                        child.configure(text_color=p['text'], bg_color=bg)
                    elif isinstance(child, ctk.CTkScrollbar):
                        child.configure(button_color=p['divider'], button_hover_color=p['controlborder'], fg_color=p['panel'])
                    elif isinstance(child, ctk.CTkFrame):
                        transparent = child.cget('fg_color') == 'transparent'
                        if not transparent:
                            child.configure(fg_color=p['panel'], bg_color=bg)
                        child_bg = bg if transparent else p['panel']
                    visit(child, child_bg)
            visit(self, p['canvas'])
            self.listbox.configure(background=p['panel'], foreground=p['text'], selectbackground=p['selection'],
                                   selectforeground=p['text'], highlightbackground=p['divider'], highlightcolor=p['focus'])
            self.listbox.master.configure(background=p['panel'])
        except Exception:
            pass

    # ---- adding files ---------------------------------------------------
    def pick_files(self):
        paths = filedialog.askopenfilenames(parent=self, title=tr('Dosya ekle'))
        if paths:
            self.add_paths(paths)

    def pick_folder(self):
        folder = filedialog.askdirectory(parent=self, title=tr('Klasör ekle'))
        if not folder:
            return
        found = []
        for root, _dirs, files in os.walk(folder):
            for name in sorted(files):
                if Path(name).suffix.lower() in SUPPORTED_SUFFIXES:
                    found.append(os.path.join(root, name))
        self.add_paths(found)

    def add_paths(self, paths):
        if self.running:
            return
        added = []
        for path in paths:
            path = os.path.normpath(str(path))
            if path in self.by_path or not os.path.isfile(path):
                continue
            if len(self.items) >= MAX_FILES:
                self.summary.configure(text=Message('En fazla {0} dosya eklenebilir.', MAX_FILES)); break
            item = Item(path); self.items.append(item); self.by_path[path] = item; added.append(item)
        if added:
            threading.Thread(target=self.probe, args=(added,), daemon=True).start()
        self.refresh()

    def probe(self, items):
        from desktop_conversion_filter import inspect_source
        from concurrent.futures import ThreadPoolExecutor
        ffprobe = self.module.ffprobe_yolunu_getir()

        def one(item):
            try:
                source = inspect_source(item.path, ffprobe); self.probes.put((item, source, None))
            except Exception as exc:
                self.probes.put((item, None, str(exc)))
        # Four ffprobe processes at a time: hundreds of files are inspected in seconds.
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(one, items))

    def remove_selected(self):
        if self.running:
            return
        chosen = {self.items[i].path for i in self.listbox.curselection()}
        self.items = [i for i in self.items if i.path not in chosen]
        for path in chosen:
            self.by_path.pop(path, None)
        self.plan.reset(chosen); self.refresh()

    # ---- rules and selection --------------------------------------------
    def rule_changed(self, kind, value):
        self.plan.set_rule(kind, None if value == NO_RULE else value); self.refresh()

    def selected_items(self):
        return [self.items[i] for i in self.listbox.curselection() if i < len(self.items)]

    def selection_changed(self):
        offered = formats_by_kind(self.selected_items())
        values = list(dict.fromkeys(f for kind in KINDS for f in offered[kind])) or ['—']
        current = self.selection_format.get()
        self.selection_format.configure(values=values)
        self.selection_format.set(current if current in values else values[0])

    def apply_selection(self, mode):
        if self.running:
            return
        items = self.selected_items()
        if not items:
            self.summary.configure(text='Önce listeden dosya seçin.'); return
        paths = [i.path for i in items]
        if mode == 'reset':
            self.plan.reset(paths)
        elif mode == 'skip':
            self.plan.override(paths, 'skip')
        else:
            fmt = self.selection_format.get()
            if fmt in ('', '—'):
                return
            self.plan.override(paths, mode, [fmt])
        keep = self.listbox.curselection(); self.refresh()
        for index in keep:
            self.listbox.selection_set(index)

    # ---- list rendering --------------------------------------------------
    def line(self, item):
        name = Path(item.path).name
        if item.error:
            return f'{name}    —    {tr("Desteklenmiyor")}'
        if item.kind is None:
            return f'{name}    —    {tr("İnceleniyor…")}'
        formats = self.plan.formats_for(item)
        mode = self.plan.overrides.get(item.path, (None,))[0]
        if not formats:
            target = tr('Hariç tutuldu') if mode == 'skip' else tr('Dönüştürme yok')
        else:
            parts = []
            for fmt in formats:
                state = item.status.get(fmt)
                parts.append(fmt + (f' ({tr(STATUS[state])})' if state else ''))
            target = ' + '.join(parts)
        mark = {'only': '  [' + tr('seçime göre') + ']', 'add': '  [' + tr('ek çıktı') + ']'}.get(mode, '')
        custom = self.plan.path_folders.get(item.path) or self.plan.folders.get(item.kind)
        if formats and custom:
            mark += '  [' + str(tr(Message('klasör: {0}', RawText(self.short(custom))))) + ']'
        return f'{name}    ·    {tr(KIND_LABELS[item.kind])}  →  {target}{mark}'

    def refresh(self):
        top = self.listbox.yview()[0]
        self.listbox.delete(0, 'end')
        for item in self.items:
            self.listbox.insert('end', self.line(item))
        self.listbox.yview_moveto(top)
        offered = formats_by_kind(self.items)
        for kind, menu in self.rule_menus.items():
            values = [NO_RULE] + offered[kind]
            if list(menu.cget('values')) != values:
                menu.configure(values=values)
            menu.configure(state='normal' if offered[kind] and not self.running else 'disabled')
        jobs, unsupported = self.plan.jobs(self.items)
        pending = sum(1 for i in self.items if i.kind is None and not i.error)
        text = Message('{0} dosya · {1} dönüştürme işi', len(self.items), len(jobs))
        if pending:
            text = Message('{0} · {1} dosya inceleniyor', text, pending)
        if unsupported:
            text = Message('{0} · {1} desteklenmiyor', text, len(unsupported))
        self.count.configure(text=text)
        self.start_button.configure(state='normal' if jobs and not self.running and not pending else 'disabled')

    # ---- output folders ----------------------------------------------------
    def short(self, folder):
        name = Path(folder).name or str(folder)
        return name if len(name) <= 22 else name[:21] + '…'

    def pick_kind_folder(self, kind):
        if self.running:
            return
        folder = filedialog.askdirectory(parent=self, initialdir=str(self.folder), title=tr('Klasör seç'))
        self.plan.set_folder(kind, folder or None)
        self.kind_folder_buttons[kind].configure(text=Message('Klasör: {0}', RawText(self.short(folder))) if folder else 'Klasör: ana klasör')
        self.refresh()

    def pick_selection_folder(self):
        if self.running:
            return
        items = self.selected_items()
        if not items:
            self.summary.configure(text='Önce listeden dosya seçin.'); return
        folder = filedialog.askdirectory(parent=self, initialdir=str(self.folder), title=tr('Klasör seç'))
        if folder:
            keep = self.listbox.curselection()
            self.plan.set_path_folder([i.path for i in items], folder); self.refresh()
            for index in keep:
                self.listbox.selection_set(index)

    def split_changed(self):
        self.plan.split_by_format = bool(self.split_box.get()); self.refresh()

    # ---- running -----------------------------------------------------------
    def pick_output(self):
        folder = filedialog.askdirectory(parent=self, initialdir=str(self.folder), title=tr('Çıktı klasörü'))
        if folder:
            self.folder = Path(folder); self.folder_label.configure(text=RawText(folder))

    def start(self):
        if self.running or self.app.btn_donustur_baslat.cget('state') == 'disabled':
            return
        jobs, unsupported = self.plan.jobs(self.items)
        if not jobs:
            return
        for item in self.items:
            item.status = {}
        for item, _category, fmt in unsupported:
            item.status[fmt] = 'unsupported'
        for item, _category, fmt in jobs:
            item.status[fmt] = 'queued'
        self.running = True; self.stop.clear(); self.done_count = 0; self.failed = []
        self.start_button.configure(state='disabled'); self.stop_button.configure(state='normal')
        self.app.btn_donustur_baslat.configure(state='disabled')
        self.refresh(); self.progress.set(0)
        threading.Thread(target=self.run, args=(jobs,), daemon=True).start()

    def run(self, jobs):
        notes = []
        saved = self.module.messagebox
        self.module.messagebox = QuietDialogs(notes)
        try:
            for index, (item, category, fmt) in enumerate(jobs):
                if self.stop.is_set():
                    break
                self.events.put(('state', item, fmt, 'running', index, len(jobs)))
                self.app._convert_cancel_event.clear()
                options = image_options() if category == 'Görsel Formatı Değiştir' else None
                folder = self.plan.folder_for(item, fmt, self.folder)
                try:
                    os.makedirs(folder, exist_ok=True)
                except OSError as exc:
                    notes.append(('error', str(exc)))
                before = len(notes)
                try:
                    result = self.app.donustur_worker(item.path, category, fmt, False, '', folder, options)
                except Exception as exc:
                    result = {'state': 'failed'}; notes.append(('error', str(exc)))
                state = (result or {}).get('state') or ('done' if (result or {}).get('path') else 'failed')
                state = {'completed': 'done'}.get(state, state)
                if self.stop.is_set() and state != 'done':
                    state = 'interrupted'
                detail = '; '.join(n[1] for n in notes[before:] if n[0] == 'error')[:300]
                self.events.put(('state', item, fmt, state if state in STATUS else 'failed', index + 1, len(jobs), detail))
        finally:
            self.module.messagebox = saved
            self.events.put(('finished',))

    def request_stop(self):
        self.stop.set()
        try:
            self.app._convert_cancel_event.set()
        except Exception:
            pass
        self.stop_button.configure(state='disabled')

    def poll(self):
        if not self.winfo_exists():
            return
        changed = False
        while not self.probes.empty():
            item, source, error = self.probes.get()
            item.source, item.error = source, error
            item.kind = kind_of(source) if source else None
            if source and item.kind is None:
                item.error = 'unsupported'
            changed = True
        while not self.events.empty():
            event = self.events.get()
            if event[0] == 'finished':
                self.finish(); changed = True; continue
            _tag, item, fmt, state, done, total = event[:6]
            item.status[fmt] = state
            if state == 'failed':
                self.failed.append((Path(item.path).name, fmt, event[6] if len(event) > 6 else ''))
            self.progress.set(done / max(1, total))
            self.summary.configure(text=Message('{0} / {1} iş · {2} hata', done, total, len(self.failed)))
            changed = True
        if changed:
            self.refresh()
        mode = getattr(getattr(self.app, 'theme_transition', None), 'value', 'dark')
        if mode != self._mode:
            self._mode = mode; self.restyle()
        self.after(150, self.poll)

    def finish(self):
        self.running = False
        self.stop_button.configure(state='disabled')
        self.app.btn_donustur_baslat.configure(state='normal')
        done = sum(1 for i in self.items for s in i.status.values() if s == 'done')
        text = Message('Bitti: {0} çıktı · {1} hata · klasör: {2}', done, len(self.failed), RawText(str(self.folder)))
        if self.failed:
            first = self.failed[:3]
            text = Message('{0}\n{1}', text, RawText('\n'.join(f'{n} → {f}: {d}' for n, f, d in first)))
        self.summary.configure(text=text)

    def close(self):
        if self.running:
            self.request_stop()
        try:
            # Gone at once: destroying removes the controls one by one first,
            # which can show a black, half-emptied window for a frame.
            self.attributes('-alpha', 0.0)
            self.update_idletasks()
        except tk.TclError:
            pass
        self.destroy()


def open_batch(app, paths=()):
    window = getattr(app, '_batch_window', None)
    if window is not None and window.winfo_exists():
        window.lift(); window.focus_force()
        if paths:
            window.add_paths(paths)
        return window
    app._batch_window = BatchWindow(app, paths)
    return app._batch_window


def install(app):
    app.open_batch_convert = lambda paths=(): open_batch(app, paths)
    # Next to "Choose file": the queue for many files at once.
    button = ctk.CTkButton(app.frame_dosya_secim, text='Toplu dönüştürme kuyruğu', command=lambda: open_batch(app))
    button.pack(anchor='w', padx=16, pady=(8, 0))  # same left edge as 'Dosya seç'
    app.batch_convert_button = button
    return button
