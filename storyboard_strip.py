"""Instant filmstrip from the site's own storyboard images (no video download).

YouTube (and some other sites through yt-dlp) publish "storyboards": sprite
sheets of small thumbnails covering the whole video. They are a few hundred KB
for an hour of video, so the user can see where things happen right after the
link is inspected, long before any preview video has arrived.

Sprite sheets are fetched lazily over HTTPS from the host yt-dlp reported, kept
in memory only, and cut into tiles. Clicking the strip asks the panel to seek.
"""
import io
import threading
import tkinter as tk
import urllib.request
from urllib.parse import urlsplit

from PIL import Image, ImageTk

TILES = 24
MAX_SHEET_BYTES = 4 * 1024 * 1024


def tile_at(board, seconds):
    """(fragment_index, tile_index) for a time, using fragment durations."""
    start = 0.0
    per = board['rows'] * board['columns']
    for index, fragment in enumerate(board['fragments']):
        duration = fragment['duration'] or (per / board['fps'] if board.get('fps') else 0)
        if seconds < start + duration or index == len(board['fragments']) - 1:
            if duration <= 0:
                return index, 0
            tile = int((seconds - start) / duration * per)
            return index, max(0, min(per - 1, tile))
        start += duration
    return 0, 0


def fetch_sheet(url):
    parts = urlsplit(url)
    if parts.scheme != 'https' or not parts.hostname:
        raise ValueError('storyboard_url')
    from web.network_guard import public_ip
    import socket
    if not all(public_ip(info[4][0]) for info in socket.getaddrinfo(parts.hostname, 443)):
        raise ValueError('storyboard_url')
    request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler())
    with opener.open(request, timeout=15) as response:
        data = response.read(MAX_SHEET_BYTES + 1)
    if len(data) > MAX_SHEET_BYTES:
        raise ValueError('storyboard_too_large')
    image = Image.open(io.BytesIO(data)); image.load()
    return image.convert('RGB')


class StoryboardStrip(tk.Canvas):
    def __init__(self, parent, on_seek, height=64, **kw):
        super().__init__(parent, height=height, highlightthickness=0, bd=0, cursor='hand2', **kw)
        self.on_seek = on_seek
        self.board = None; self.duration = 0.0
        self.sheets = {}; self.loading = set(); self.photos = []
        self.lock = threading.Lock(); self.generation = 0
        self.bind('<Configure>', lambda e: self.draw())
        self.bind('<Button-1>', self.click)

    def set_board(self, board, duration):
        self.generation += 1
        self.board = board if board and board.get('fragments') else None
        self.duration = float(duration or 0)
        self.sheets = {}; self.loading = set(); self.photos = []
        self.draw()

    def _tile(self, fragment, tile):
        sheet = self.sheets.get(fragment)
        if sheet is None:
            return None
        b = self.board; w = sheet.width // b['columns']; h = sheet.height // b['rows']
        row, col = divmod(tile, b['columns'])
        return sheet.crop((col * w, row * h, col * w + w, row * h + h))

    def _load(self, fragment):
        if fragment in self.sheets or fragment in self.loading:
            return
        self.loading.add(fragment); generation = self.generation; url = self.board['fragments'][fragment]['url']

        def work():
            try:
                image = fetch_sheet(url)
            except Exception:
                image = None
            def done():
                if generation != self.generation:
                    return
                self.loading.discard(fragment)
                if image is not None:
                    self.sheets[fragment] = image
                    self.draw()
            try:
                self.after(0, done)
            except (RuntimeError, tk.TclError):
                pass
        threading.Thread(target=work, daemon=True).start()

    def draw(self):
        self.delete('all'); self.photos = []
        if not self.board or self.duration <= 0:
            return
        width = self.winfo_width(); height = self.winfo_height()
        if width < 80 or height < 16:
            return  # not laid out yet; <Configure> draws again
        count = max(4, min(TILES, width // 72)); cell = width / count
        for i in range(count):
            t = (i + .5) / count * self.duration
            fragment, tile = tile_at(self.board, t)
            image = self._tile(fragment, tile)
            if image is None:
                self._load(fragment)
                self.create_rectangle(i * cell, 0, (i + 1) * cell - 2, height, fill='#20242c', outline='')
                continue
            image = image.copy(); image.thumbnail((int(cell) - 2, height))
            photo = ImageTk.PhotoImage(image); self.photos.append(photo)
            self.create_image(i * cell + (cell - image.width) / 2, (height - image.height) / 2, image=photo, anchor='nw')

    def click(self, event):
        if self.duration > 0:
            self.on_seek(max(0.0, min(self.duration, event.x / max(1, self.winfo_width()) * self.duration)))
