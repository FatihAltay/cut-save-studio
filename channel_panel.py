"""Channel and playlist downloader laid out like a YouTube channel page.

Banner on top, round avatar with name and description, tabs, a grid of video
cards (thumbnail, duration badge, title) that are selected by clicking, and a
fixed bar at the bottom with what to download. Jobs run locally through the
audited yt-dlp worker (channel_local).
"""
import json, queue, threading, time
from pathlib import Path
from tkinter import filedialog
import localized_widgets as ctk
from localization import RawText
import localization as loc
from PIL import Image, ImageDraw, ImageOps
from io import BytesIO
import ui_theme as brand
from channel_local import LocalChannelClient
from runtime_paths import asset
COPY = json.loads(asset('assets/shared/channel_copy.json').read_text(encoding='utf-8'))

CARD_WIDTH = 236
THUMB = (CARD_WIDTH, round(CARD_WIDTH * 9 / 16))
AVATAR = 76
# Avatar and banner are chosen on the images themselves (check box, like the cards).
DOWNLOAD_KINDS = ('video', 'thumbnail', 'description', 'subtitles', 'channel_description')


def round_image(im, size):
    im = ImageOps.fit(im.convert('RGBA'), (size, size), Image.Resampling.LANCZOS)
    mask = Image.new('L', (size * 4, size * 4), 0); ImageDraw.Draw(mask).ellipse((0, 0, size * 4, size * 4), fill=255)
    im.putalpha(mask.resize((size, size), Image.Resampling.LANCZOS)); return im


def duration_text(seconds):
    if seconds is None:
        return ''
    seconds = int(seconds); h, rem = divmod(seconds, 3600); m, s = divmod(rem, 60)
    return f'{h}:{m:02}:{s:02}' if h else f'{m}:{s:02}'


class ChannelPanel(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app); self.title(brand.PRODUCT_NAME + ' — ' + self.tr('title'))
        self.transient(app); self.overrideredirect(True)
        width = min(1160, max(900, app.winfo_width() - 60)); height = min(880, max(680, app.winfo_height() - 60))
        self.geometry(f'{width}x{height}+{max(0, app.winfo_rootx() + (app.winfo_width() - width) // 2)}+{max(0, app.winfo_rooty() + (app.winfo_height() - height) // 2)}')
        self.client = LocalChannelClient(); self.app = app; self.pages = []; self.rows = {}; self.active = ''; self.stop = False
        self.busy = False; self.events = queue.Queue(); self.source = ''; self.failed = []; self.selected = {}
        self.page_index = 0; self.current_tab = 'videos'; self.columns = 4; self.images = []
        self.folder = app.hedef_klasor
        # ---- header (drag to move)
        header = ctk.CTkFrame(self, fg_color=brand.SURFACE, corner_radius=0); header.pack(fill='x')
        title = ctk.CTkLabel(header, text=RawText(self.tr('title')), font=ctk.CTkFont(size=17, weight='bold')); title.pack(side='left', padx=18, pady=10)
        ctk.CTkButton(header, text='×', width=42, height=34, command=self.close, text_color=brand.TEXT_SECONDARY, fg_color='transparent').pack(side='right', padx=10)
        def drag_start(e): self._drag = (e.x_root - self.winfo_x(), e.y_root - self.winfo_y())
        def drag(e): self.geometry(f'+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}')
        for w in (header, title): w.bind('<Button-1>', drag_start); w.bind('<B1-Motion>', drag)
        self.bind('<Escape>', lambda e: self.close())
        # ---- search row
        search = ctk.CTkFrame(self, fg_color='transparent'); search.pack(fill='x', padx=18, pady=(10, 6))
        self.url = ctk.CTkEntry(search, height=38, corner_radius=19, placeholder_text='https://www.youtube.com/@kanal'); self.url.pack(side='left', fill='x', expand=True)
        try: self.url.insert(0, app.entry_url.get())
        except Exception: pass
        self.url.bind('<Return>', lambda e: self.discover(reset=True))
        self.inspect = ctk.CTkButton(search, text=RawText(self.tr('inspect')), width=150,
                                     command=lambda: self.discover(reset=True), **{**brand.primary_style(), 'height': 38, 'corner_radius': 19})
        self.inspect.pack(side='left', padx=(10, 0))
        # ---- bottom action bar (packed before the body so it always stays visible)
        self.build_bar()
        # ---- page body (one scroll area: banner, channel row, tabs, grid)
        self.body = ctk.CTkScrollableFrame(self, fg_color=brand.BACKGROUND, corner_radius=0); self.body.pack(fill='both', expand=True)
        import tkinter as tk
        self.asset_vars = {'banner': tk.BooleanVar(value=False), 'avatar': tk.BooleanVar(value=False)}
        self.banner = ctk.CTkLabel(self.body, text='', corner_radius=12)
        self.banner_check = self.asset_check(self.banner, 'banner')
        identity = ctk.CTkFrame(self.body, fg_color='transparent'); identity.pack(fill='x', padx=18, pady=(14, 6))
        self.avatar = ctk.CTkLabel(identity, text='', width=AVATAR, height=AVATAR); self.avatar.pack(side='left', anchor='n')
        self.avatar_check = self.asset_check(self.avatar, 'avatar')
        info = ctk.CTkFrame(identity, fg_color='transparent'); info.pack(side='left', fill='x', expand=True, padx=16)
        self.heading = ctk.CTkLabel(info, text='', font=ctk.CTkFont(size=24, weight='bold'), anchor='w'); self.heading.pack(fill='x')
        self.meta = ctk.CTkLabel(info, text='', anchor='w', text_color=brand.TEXT_SECONDARY); self.meta.pack(fill='x')
        self.description = ctk.CTkLabel(info, text='', anchor='w', justify='left', text_color=brand.TEXT_SECONDARY, wraplength=700); self.description.pack(fill='x', pady=(4, 0))
        tabs = ctk.CTkFrame(self.body, fg_color='transparent'); tabs.pack(fill='x', padx=18, pady=(6, 0))
        self.tab_keys = ('videos', 'shorts', 'streams', 'playlists', 'podcasts', 'original')
        self.tab_buttons = {}
        for key in self.tab_keys:
            cell = ctk.CTkFrame(tabs, fg_color='transparent', width=10, height=10); cell.pack(side='left', padx=(0, 4))  # CTkFrame defaults to 200 px
            label = self.tr('link_tab' if key == 'original' else key)
            # Text-width tabs, left aligned, like YouTube (labels size to their text).
            button = ctk.CTkLabel(cell, text=RawText(label), text_color=brand.TEXT_SECONDARY, height=34, width=8, cursor='hand2',
                                  font=ctk.CTkFont(size=14, weight='bold'))
            button.pack(padx=10); button.bind('<Button-1>', lambda e, k=key: self.change_tab(k))
            line = ctk.CTkFrame(cell, height=3, width=10, fg_color='transparent', corner_radius=2); line.pack(fill='x')
            self.tab_buttons[key] = (button, line)
        ctk.CTkFrame(self.body, height=1, fg_color=brand.SEPARATION).pack(fill='x', padx=18)
        self.status = ctk.CTkLabel(self.body, text=RawText(self.tr('scope')), anchor='w', justify='left', text_color=brand.TEXT_SECONDARY)
        self.status.pack(fill='x', padx=18, pady=8)
        self.grid_frame = ctk.CTkFrame(self.body, fg_color='transparent'); self.grid_frame.pack(padx=12)   # centered like YouTube
        more = ctk.CTkFrame(self.body, fg_color='transparent'); more.pack(pady=14)
        self.more = ctk.CTkButton(more, text=RawText(self.tr('more')), command=lambda: self.discover(reset=False), corner_radius=17)
        self.all_pages = ctk.CTkButton(more, text=RawText(self.tr('all_pages')), command=self.load_all, corner_radius=17,
                                       fg_color=brand.SURFACE_RAISED, text_color=brand.TEXT_PRIMARY)
        self.mark_tab()
        self.body.bind('<Configure>', self.reflow, add='+')
        self.protocol('WM_DELETE_WINDOW', self.close); self.after(100, self.poll)

    # ---------- bottom bar
    def build_bar(self):
        bar = ctk.CTkFrame(self, fg_color=brand.SURFACE, corner_radius=0); bar.pack(side='bottom', fill='x')
        top = ctk.CTkFrame(bar, fg_color='transparent'); top.pack(fill='x', padx=16, pady=(10, 4))
        self.count = ctk.CTkLabel(top, text='', font=ctk.CTkFont(size=14, weight='bold')); self.count.pack(side='left')
        ctk.CTkButton(top, text=RawText(self.tr('loaded')), width=10, fg_color='transparent', text_color=brand.BRAND_BLUE,
                      command=lambda: self.select(True)).pack(side='left', padx=(12, 0))
        ctk.CTkButton(top, text=RawText(self.tr('clear')), width=10, fg_color='transparent', text_color=brand.TEXT_SECONDARY,
                      command=lambda: self.select(False)).pack(side='left')
        self.result = ctk.CTkLabel(top, text='', text_color=brand.TEXT_SECONDARY, anchor='e'); self.result.pack(side='right', fill='x', expand=True)
        chips = ctk.CTkFrame(bar, fg_color='transparent'); chips.pack(fill='x', padx=16, pady=2)
        ctk.CTkLabel(chips, text=RawText(self.tr('download_what')), text_color=brand.TEXT_SECONDARY).pack(side='left', padx=(0, 8))
        self.types = {}
        for kind in DOWNLOAD_KINDS:
            check = ctk.CTkCheckBox(chips, text=RawText(self.tr(kind)), checkbox_width=17, checkbox_height=17, corner_radius=4,
                                    fg_color=brand.BRAND_BLUE, checkmark_color='#FFFFFF', command=self.sync_bar)
            check.pack(side='left', padx=(0, 12)); self.types[kind] = check
        self.types['video'].select()
        bottom = ctk.CTkFrame(bar, fg_color='transparent'); bottom.pack(fill='x', padx=16, pady=(4, 10))
        self.subs_row = ctk.CTkFrame(bottom, fg_color='transparent')
        ctk.CTkLabel(self.subs_row, text=RawText(self.tr('sub_langs'))).pack(side='left')
        self.sub_langs = ctk.CTkEntry(self.subs_row, width=150); self.sub_langs.pack(side='left', padx=6); self.sub_langs.insert(0, 'tr,en')
        self.sub_auto = ctk.CTkCheckBox(self.subs_row, text=RawText(self.tr('sub_auto')), checkbox_width=17, checkbox_height=17,
                                        corner_radius=4, fg_color=brand.BRAND_BLUE, checkmark_color='#FFFFFF'); self.sub_auto.pack(side='left', padx=6)
        self.retry = ctk.CTkButton(bottom, text=RawText(self.tr('retry')), width=110, command=lambda: self.run_specs(list(self.failed)))
        self.start = ctk.CTkButton(bottom, text=RawText(self.tr('start')), command=self.download, **{**brand.primary_style(), 'width': 190})
        self.start.pack(side='right')
        ctk.CTkButton(bottom, text=RawText(self.tr('cancel')), width=90, command=self.cancel, fg_color=brand.SURFACE_RAISED,
                      text_color=brand.TEXT_PRIMARY).pack(side='right', padx=8)
        self.folder_button = ctk.CTkButton(bottom, text='', width=10, command=self.choose_folder, fg_color='transparent',
                                           text_color=brand.TEXT_SECONDARY, anchor='e')
        self.folder_button.pack(side='right', padx=8)
        self.sync_bar()

    def asset_check(self, image_label, role):
        """Check box on the banner/avatar image; clicking the image toggles it too."""
        check = ctk.CTkCheckBox(image_label, text='', width=22, checkbox_width=20, checkbox_height=20, corner_radius=5,
                                bg_color='#000000', fg_color=brand.BRAND_BLUE, checkmark_color='#FFFFFF',
                                variable=self.asset_vars[role], command=self.sync_bar)
        def toggle(event=None):
            if check.winfo_ismapped() and not self.busy:
                self.asset_vars[role].set(not self.asset_vars[role].get()); self.sync_bar()
        image_label.bind('<Button-1>', toggle)
        image_label.configure(cursor='hand2')
        return check

    def show_asset_check(self, role, available):
        check = self.banner_check if role == 'banner' else self.avatar_check
        if available:
            check.place(x=10 if role == 'banner' else 0, y=10 if role == 'banner' else 0)
        else:
            check.place_forget(); self.asset_vars[role].set(False)

    def sync_bar(self):
        name = Path(str(self.folder)).name or str(self.folder)
        self.folder_button.configure(text=RawText('📁 ' + name))
        if self.types['subtitles'].get():
            if not self.subs_row.winfo_manager(): self.subs_row.pack(side='left')
        else:
            self.subs_row.pack_forget()
        if self.failed and not self.retry.winfo_manager(): self.retry.pack(side='right', padx=8)
        elif not self.failed and self.retry.winfo_manager(): self.retry.pack_forget()
        extra = sum(1 for v in getattr(self, 'asset_vars', {}).values() if v.get())
        self.count.configure(text=RawText(self.tr('selected') + ': ' + str(len(self.selected) + extra)))
        for role in ('banner', 'avatar'):
            label = getattr(self, role, None)
            if label is not None and hasattr(label, 'configure') and role == 'banner':
                try: label.configure(fg_color=brand.BRAND_BLUE if self.asset_vars[role].get() else 'transparent')
                except Exception: pass

    # ---------- helpers
    def tr(self, key):
        return COPY.get(loc.language, COPY['en']).get(key, COPY['en'].get(key, key))

    def choose_folder(self):
        if self.busy: return
        folder = filedialog.askdirectory(parent=self, initialdir=self.folder)
        if folder: self.folder = folder; self.sync_bar()

    def chosen(self): return list(self.selected.values())

    def mark_tab(self):
        for key, (button, line) in self.tab_buttons.items():
            active = key == self.current_tab
            button.configure(text_color=brand.TEXT_PRIMARY if active else brand.TEXT_SECONDARY)
            line.configure(fg_color=brand.TEXT_PRIMARY if active else 'transparent')

    def card_style(self, row):
        on = row['id'] in self.selected
        row['frame'].configure(border_width=2, border_color=brand.BRAND_BLUE if on else brand.SURFACE)
        if on: row['check'].select()
        else: row['check'].deselect()

    def toggle(self, key):
        row = self.rows.get(key)
        if not row or self.busy or row['live'] or row.get('collection'): return
        if key in self.selected: self.selected.pop(key)
        else: self.selected[key] = {k: v for k, v in row.items() if k not in ('check', 'frame')}
        self.card_style(row); self.sync_bar()

    def count_changed(self):
        for key, row in self.rows.items():
            if row['check'].get() and key not in self.selected and not row['live'] and not row.get('collection'):
                self.selected[key] = {k: v for k, v in row.items() if k not in ('check', 'frame')}
            elif not row['check'].get():
                self.selected.pop(key, None)
            self.card_style(row)
        self.sync_bar()

    def select(self, on):
        if self.busy: return
        for key, row in self.rows.items():
            if on and not row['live'] and not row.get('collection'):
                self.selected[key] = {k: v for k, v in row.items() if k not in ('check', 'frame')}
            else:
                self.selected.pop(key, None)
            self.card_style(row)
        self.sync_bar()

    def change_tab(self, key):
        if self.busy or key == self.current_tab: return
        self.current_tab = key; self.mark_tab(); self.source = ''; self.discover(reset=True)

    def open_collection(self, url):
        if self.busy: return
        self.url.delete(0, 'end'); self.url.insert(0, url); self.current_tab = 'original'; self.mark_tab(); self.discover(reset=True)

    def reflow(self, event=None):
        width = max(1, self.body.winfo_width() - 40)
        columns = max(2, min(6, width // (CARD_WIDTH + 24)))
        if columns != self.columns:
            self.columns = columns; self.place_cards()
        self.description.configure(wraplength=max(300, width - AVATAR - 60))
        self.draw_banner()

    def place_cards(self):
        for n, row in enumerate(self.rows.values()):
            row['frame'].grid(row=n // self.columns, column=n % self.columns, padx=8, pady=8, sticky='n')

    def draw_banner(self):
        data = getattr(self, 'banner_image', None)
        if data is None:
            if self.banner.winfo_manager(): self.banner.pack_forget()
            return
        width = max(300, self.body.winfo_width() - 40)
        if getattr(self, '_banner_width', None) == width: return
        self._banner_width = width
        im = ImageOps.fit(data, (width, max(90, width * 212 // 1280)), Image.Resampling.LANCZOS)
        img = ctk.CTkImage(light_image=im, dark_image=im, size=im.size); self.banner.configure(image=img); self.banner._img = img
        if not self.banner.winfo_manager(): self.banner.pack(fill='x', padx=18, pady=(12, 0), before=self.banner.master.winfo_children()[1])

    # ---------- jobs
    def task(self, fn):
        if self.busy: return
        self.busy = True; self.stop = False
        for w in (self.url, self.inspect, self.start, self.more, self.all_pages): w.configure(state='disabled')
        def work():
            try: fn()
            except Exception as exc: self.events.put(('error', str(exc)))
            finally: self.events.put(('done', None))
        threading.Thread(target=work, daemon=True).start()

    def wait(self, job):
        self.active = job['id']
        while job['state'] in ('queued', 'running'):
            if self.stop: self.client.request('jobs/' + self.active + '/cancel', 'POST')
            time.sleep(.3); job = self.client.request('jobs/' + self.active)
            progress = job.get('progress')
            self.events.put(('status', self.tr(job['state']) + ((' · ' + str(round(progress * 100)) + '%') if progress is not None else '')))
        self.active = ''
        if job['state'] != 'completed': raise ValueError(job.get('error') or job['state'])
        return job

    def fetch_page(self, url, page):
        job = self.wait(self.client.request('channel/inspect', 'POST', {'url': url, 'page': page, 'tab': self.current_tab}))
        previews = {}
        for key in job['metadata'].get('previews', {}):
            try: previews[key] = self.client.channel_preview(job['id'], key)
            except Exception: pass
        job['preview_bytes'] = previews
        return job

    def reset_page(self):
        self.pages = []; self.selected = {}; self.page_index = 0
        for row in self.rows.values(): row['frame'].destroy()
        self.rows = {}; self.banner_image = None; self._banner_width = None; self.draw_banner()
        self.avatar.configure(image=None); self.heading.configure(text=''); self.meta.configure(text=''); self.description.configure(text='')
        for role in ('banner', 'avatar'): self.show_asset_check(role, False)
        for w in (self.more, self.all_pages): w.pack_forget()
        self.sync_bar()

    def discover(self, reset=False):
        """Load the first page (reset) or append the next page of the same link."""
        url = self.url.get().strip()
        if not url or self.busy: return
        same = url == self.source and not reset
        if same and self.pages and not self.pages[-1]['metadata'].get('has_more'): return
        if not same: self.reset_page(); self.source = ''
        page = len(self.pages) + 1 if same else 1
        self.task(lambda: self.events.put(('page', (url, same, self.fetch_page(url, page)))))

    def load_all(self):
        """Keep loading pages of the current link until the source has no more."""
        url = self.url.get().strip()
        if not url or self.busy: return
        same = url == self.source
        if same and self.pages and not self.pages[-1]['metadata'].get('has_more'): return
        if not same: self.reset_page()
        def work():
            page = len(self.pages) + 1 if same else 1; first = not same
            while not self.stop:
                job = self.fetch_page(url, page)
                self.events.put(('page', (url, not first, job))); first = False
                if not job['metadata'].get('has_more') or page >= 500: break
                page += 1
        self.task(work)

    def languages(self):
        import re
        return [x for x in re.split(r'[\s,;]+', self.sub_langs.get().strip()) if re.fullmatch(r'[A-Za-z0-9-]{1,20}', x)][:50]

    def download(self):
        if not self.pages: return
        specs = []; langs = self.languages(); auto = bool(self.sub_auto.get())
        # A card or the avatar/banner must be chosen; nothing selected means nothing to do.
        for row in self.chosen():
            for kind in ('video', 'thumbnail', 'description', 'subtitles'):
                if not self.types[kind].get(): continue
                if kind == 'subtitles':
                    if langs: specs.append((row['title'] + ' · ' + self.tr('subtitles'), dict(page_job=row['page'], item=row['id'], kind=kind, langs=langs, auto=auto)))
                else:
                    specs.append((row['title'], dict(page_job=row['page'], item=row['id'], kind=kind)))
        for kind in ('avatar', 'banner'):
            if self.asset_vars[kind].get() and kind in self.pages[0]['metadata']['assets']:
                specs.append((self.tr(kind), dict(page_job=self.pages[0]['id'], kind=kind)))
        if self.types['channel_description'].get():
            specs.append((self.tr('channel_description'), dict(page_job=self.pages[0]['id'], kind='channel_description')))
        self.run_specs(specs)

    def run_specs(self, specs):
        if not specs or self.busy: return
        folder = self.folder; self.failed = []; self.sync_bar(); total = len(specs)
        def work():
            for n, (name, spec) in enumerate(specs, 1):
                if self.stop: self.failed.append((name, spec)); continue
                try:
                    job = self.wait(self.client.request('channel/start', 'POST', spec)); path = self.client.save_channel_result(job['id'], folder)
                    self.events.put(('result', f'{n}/{total} ✓ {name}'))
                except Exception as exc:
                    self.failed.append((name, spec)); self.events.put(('result', f'{n}/{total} ✗ {name}: {exc}'))
        self.task(work)

    def cancel(self): self.stop = True

    def close(self):
        if self.busy: self.cancel(); self.status.configure(text=RawText(self.tr('cancel'))); return
        self.client.close(); self.destroy()

    # ---------- page rendering
    def add_card(self, item, job):
        card = ctk.CTkFrame(self.grid_frame, fg_color=brand.SURFACE, corner_radius=12, border_width=2, border_color=brand.SURFACE, width=CARD_WIDTH + 8)
        data = job.get('preview_bytes', {}).get(item['id'])
        thumb_holder = ctk.CTkFrame(card, fg_color='#000000', corner_radius=10, width=THUMB[0], height=THUMB[1])
        thumb_holder.pack(padx=4, pady=(4, 0)); thumb_holder.pack_propagate(False)
        if data:
            im = Image.open(BytesIO(data)); im.load(); im = ImageOps.fit(im.convert('RGB'), THUMB, Image.Resampling.LANCZOS)
            img = ctk.CTkImage(light_image=im, dark_image=im, size=THUMB); self.images.append(img)
            picture = ctk.CTkLabel(thumb_holder, text='', image=img, corner_radius=10); picture.place(x=0, y=0, relwidth=1, relheight=1)
        else:
            picture = ctk.CTkLabel(thumb_holder, text='▶', font=ctk.CTkFont(size=28)); picture.place(relx=.5, rely=.5, anchor='center')
        badge_text = self.tr('live') if item['live'] else (self.tr('playlist') if item.get('collection') else duration_text(item.get('duration')))
        if badge_text:
            ctk.CTkLabel(thumb_holder, text=RawText(badge_text), fg_color='#000000', text_color='#FFFFFF', corner_radius=4,
                         font=ctk.CTkFont(size=11, weight='bold'), height=18).place(relx=1, rely=1, x=-6, y=-6, anchor='se')
        check = ctk.CTkCheckBox(thumb_holder, text='', width=22, checkbox_width=20, checkbox_height=20, corner_radius=5, bg_color='#000000',
                                fg_color=brand.BRAND_BLUE, checkmark_color='#FFFFFF', command=lambda k=item['id']: self.toggle_from_check(k))
        if not item['live'] and not item.get('collection'): check.place(x=8, y=8)
        text = item['title'] if len(item['title']) <= 70 else item['title'][:68].rstrip() + '…'   # two lines, like YouTube
        title = ctk.CTkLabel(card, text=RawText(text), wraplength=CARD_WIDTH - 12, justify='left', anchor='nw',
                             font=ctk.CTkFont(size=13, weight='bold'), height=44)
        title.pack(fill='x', padx=8, pady=(6, 0))
        if item.get('collection'):
            ctk.CTkButton(card, text=RawText(self.tr('open')), height=28, corner_radius=14, command=lambda u=item['url']: self.open_collection(u)).pack(anchor='w', padx=8, pady=(2, 8))
        else:
            ctk.CTkLabel(card, text='', height=6).pack()
        for widget in (card, thumb_holder, picture, title):
            widget.bind('<Button-1>', lambda e, k=item['id']: self.toggle(k))
        self.rows[item['id']] = {**item, 'page': job['id'], 'frame': card, 'check': check}

    def toggle_from_check(self, key):
        row = self.rows.get(key)
        if not row: return
        if row['check'].get(): self.selected[key] = {k: v for k, v in row.items() if k not in ('check', 'frame')}
        else: self.selected.pop(key, None)
        self.card_style(row); self.sync_bar()

    def show_identity(self, job):
        meta = job['metadata']; previews = job.get('preview_bytes', {})
        self.heading.configure(text=RawText(meta.get('channel') or ''))
        description = ' '.join(str(meta.get('description') or '').split())
        self.description.configure(text=RawText(description[:260] + ('…' if len(description) > 260 else '')))
        if previews.get('avatar'):
            im = Image.open(BytesIO(previews['avatar'])); im.load(); im = round_image(im, AVATAR)
            img = ctk.CTkImage(light_image=im, dark_image=im, size=(AVATAR, AVATAR)); self.avatar.configure(image=img); self.avatar._img = img
        if previews.get('banner'):
            im = Image.open(BytesIO(previews['banner'])); im.load(); self.banner_image = im.convert('RGB'); self._banner_width = None
        self.draw_banner()
        for role in ('avatar', 'banner'):
            self.show_asset_check(role, role in meta.get('assets', {}) and bool(previews.get(role)))

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == 'page':
                    url, same, job = value
                    if not same: self.reset_page()
                    self.source = url
                    if not any(p['id'] == job['id'] for p in self.pages): self.pages.append(job)
                    if not same: self.show_identity(job)
                    for item in job['metadata']['items']:
                        if item['id'] not in self.rows: self.add_card(item, job)
                    self.place_cards()
                    loaded = len(self.rows); more = job['metadata'].get('has_more')
                    self.meta.configure(text=RawText(f"{loaded} {self.tr('items_loaded')}" + (' · ' + self.tr('more_available') if more else '')))
                    for w in (self.more, self.all_pages):
                        if more and not w.winfo_manager(): w.pack(side='left', padx=6)
                        elif not more: w.pack_forget()
                    self.status.configure(text=RawText(self.tr('empty') if not loaded else self.tr('click_to_select')))
                    self.count_changed()
                elif kind == 'done':
                    self.busy = False
                    for w in (self.url, self.inspect, self.start, self.more, self.all_pages): w.configure(state='normal')
                    self.sync_bar()
                elif kind == 'result':
                    self.result.configure(text=RawText(value)); self.status.configure(text=RawText(value))
                else:
                    self.status.configure(text=RawText(self.tr('service') if value == 'service_unavailable' else self.tr('problem') if value == 'url_download_failed' else value))
        except queue.Empty:
            pass
        if self.winfo_exists(): self.after(100, self.poll)


def open_channel(app):
    previous = getattr(app, 'channel_window', None)
    if previous is not None and previous.winfo_exists(): previous.lift(); return
    app.channel_window = ChannelPanel(app)
