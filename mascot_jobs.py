"""The job list that opens when the cat is clicked.

Shows what runs now (with its progress) and what waits in the durable queues
(downloads and conversions). Monochrome, like the rest of Modern; it closes on
Escape, when it loses focus or when the cat is clicked again.
"""
import tkinter as tk
from pathlib import Path

import customtkinter as ctk

import mascot_activity
from localization import Message, tr

STATE = {
    'queued': Message('Sırada'), 'running': Message('Çalışıyor'), 'interrupted': Message('Yarıda kaldı'),
    'failed': Message('Hata'), 'cancelled': Message('İptal edildi'), 'done': Message('Bitti'),
    'unsupported': Message('Desteklenmiyor'), 'downloading': Message('İndiriliyor…'),
    'converting': Message('İşleniyor…'), 'resolving': Message('Bağlantı çözümleniyor…'),
}
KIND = {'resolving': Message('Bağlantı çözümleniyor…'), 'downloading': Message('İndiriliyor…'),
        'converting': Message('İşleniyor…')}


def palette(app):
    from desktop_workspace_colors import PALETTES
    mode = getattr(getattr(app, 'theme_transition', None), 'value', None) or ctk.get_appearance_mode().lower()
    return PALETTES['light' if mode == 'light' else 'dark']


def waiting(app):
    """Rows of the durable queues that are not finished, newest first."""
    rows = []
    try:
        from native_download_queue import DownloadQueue
        for row in DownloadQueue().pending():
            specs = row.get('specs') or [{}]
            name = specs[0].get('name') or row.get('id', '')[:8]
            rows.append((row.get('updated', 0), str(name), row.get('state', '')))
    except Exception:
        pass
    try:
        for row in app.conversion_queue.pending():
            args = row.get('args') or ['']
            rows.append((row.get('updated', 0), Path(str(args[0])).name, row.get('state', '')))
    except Exception:
        pass
    rows.sort(key=lambda r: r[0] or 0, reverse=True)
    return [(name, state) for _, name, state in rows]


class JobList:
    def __init__(self, mascot, activity):
        self.mascot = mascot
        app = mascot.app
        p = palette(app)
        self.win = tk.Toplevel(app)
        self.win._background_helper = True
        self.win.overrideredirect(True)
        self.win.transient(app)
        self.win.configure(bg=p['controlborder'])
        body = ctk.CTkFrame(self.win, fg_color=p['panel'], corner_radius=0)
        body.pack(fill='both', expand=True, padx=1, pady=1)
        self.title = ctk.CTkLabel(body, text=tr(Message('İşler')), font=ctk.CTkFont(size=16, weight='bold'),
                                  text_color=p['text'], anchor='w')
        self.title.pack(fill='x', padx=14, pady=(10, 2))
        self.now = ctk.CTkLabel(body, text='', text_color=p['text'], anchor='w', justify='left', wraplength=300)
        self.now.pack(fill='x', padx=14)
        self.bar = ctk.CTkProgressBar(body, height=4, progress_color=p['action'], fg_color=p['divider'])
        self.bar.pack(fill='x', padx=14, pady=(4, 8))
        self.rows = ctk.CTkFrame(body, fg_color='transparent')
        self.rows.pack(fill='both', expand=True, padx=14, pady=(0, 6))
        foot = ctk.CTkFrame(body, fg_color='transparent')
        foot.pack(fill='x', padx=14, pady=(0, 10))
        self.options = ctk.CTkButton(foot, text=tr(Message('Kedi seçenekleri')), width=10, height=28,
                                     fg_color=p['neutralhover'], hover_color=p['selection'], text_color=p['text'],
                                     border_width=1, border_color=p['controlborder'], corner_radius=10,
                                     command=self.open_options)
        self.options.pack(side='left')
        self.hint = ctk.CTkLabel(body, text=tr(Message('Sol tıkla miyavlar, basılı tutup sürükleyerek taşırsın, sağ tıkla seversin.')),
                                 text_color=p['muted'], font=ctk.CTkFont(size=12), anchor='w', justify='left', wraplength=300)
        self.hint.pack(fill='x', padx=14, pady=(0, 10))
        self.menu_open = False
        self.palette = p
        self.signature = None
        self.queued = waiting(app)
        self.refresh(activity)
        self.place()
        self.win.bind('<Leave>', lambda e: mascot.leave())
        self.win.after(500, self.tick)

    def open_options(self):
        self.menu_open = True
        try:
            b = self.options
            self.mascot.menu(at=(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height()))
        finally:
            self.menu_open = False

    def destroy(self):
        self.win.destroy()

    def place(self):
        self.win.update_idletasks()
        top = self.mascot.top
        w, h = max(320, self.win.winfo_reqwidth()), self.win.winfo_reqheight()
        x = top.winfo_rootx() + top.winfo_width() // 2 - w // 2
        y = top.winfo_rooty() - h - 6
        if y < self.mascot.app.winfo_rooty():
            y = top.winfo_rooty() + top.winfo_height() + 6
        x = max(self.mascot.app.winfo_rootx(), min(x, self.mascot.app.winfo_rootx() + self.mascot.app.winfo_width() - w))
        self.win.geometry(f'{w}x{h}+{x}+{y}')

    def tick(self):
        try:
            if not self.win.winfo_exists():
                return
        except tk.TclError:
            return
        self.refresh(mascot_activity.activity(self.mascot.app))
        self.win.after(500, self.tick)

    def refresh(self, activity):
        from desktop_mascot import percent_text
        p = self.palette
        kind = activity.get('kind')
        progress = activity.get('progress')
        if kind in KIND:
            text = tr(KIND[kind]) + (f' {percent_text(progress)}' if progress is not None else '')
            self.now.configure(text=text)
            if progress is None:
                if self.bar.cget('mode') != 'indeterminate':
                    self.bar.configure(mode='indeterminate'); self.bar.start()
            else:
                if self.bar.cget('mode') != 'determinate':
                    self.bar.stop(); self.bar.configure(mode='determinate')
                self.bar.set(progress)
        else:
            self.now.configure(text=tr(Message('Şu an çalışan bir iş yok.')))
            if self.bar.cget('mode') != 'determinate':
                self.bar.stop(); self.bar.configure(mode='determinate')
            self.bar.set(0)
        rows = [(j['name'], j.get('state', '')) for j in activity.get('jobs', [])][:6]
        rows += [r for r in self.queued if r not in rows][:8 - len(rows)]
        if rows == self.signature:
            return
        self.signature = rows
        for child in self.rows.winfo_children():
            child.destroy()
        if not rows:
            ctk.CTkLabel(self.rows, text=tr(Message('Kuyrukta iş yok.')), text_color=p['muted'], anchor='w').pack(fill='x')
        for name, state in rows:
            line = ctk.CTkFrame(self.rows, fg_color='transparent')
            line.pack(fill='x', pady=1)
            short = name if len(name) <= 38 else name[:36] + '…'
            from localization import RawText
            ctk.CTkLabel(line, text=RawText(short), text_color=p['text'], anchor='w').pack(side='left')
            ctk.CTkLabel(line, text=tr(STATE.get(state, Message('Sırada'))), text_color=p['muted'],
                         anchor='e').pack(side='right')
        self.place()
