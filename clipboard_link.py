"""Offer a video link found on the clipboard when the app gets focus.

The clipboard is read only locally, only when the window gains focus, and only
a single http(s) line is considered. Nothing is opened until the user presses
"Aç"; "Yoksay" remembers that link for this session.
"""
import re
import tkinter as tk

import localized_widgets as ctk
from localization import RawText
import localization

URL = re.compile(r'https?://[^\s<>"]{4,2000}')
COPY = {
    'tr': ('Panodaki bağlantı', 'Aç', 'Yoksay'),
    'en': ('Link on the clipboard', 'Open', 'Ignore'),
    'ar': ('رابط في الحافظة', 'فتح', 'تجاهل'),
}


def candidate(text):
    text = (text or '').strip()
    if '\n' in text or not URL.fullmatch(text):
        return None
    return text


def words():
    return tuple(localization.tr(x) for x in COPY['tr'])


def install(app, panel):
    state = {'seen': set(), 'shown': None}
    bar = ctk.CTkFrame(panel, corner_radius=8)
    label = ctk.CTkLabel(bar, text='', anchor='w', justify='left')
    label.pack(side='left', fill='x', expand=True, padx=10, pady=6)
    ignore = ctk.CTkButton(bar, text='', width=90)
    ignore.pack(side='right', padx=(4, 8), pady=6)
    open_button = ctk.CTkButton(bar, text='', width=90)
    open_button.pack(side='right', padx=4, pady=6)

    def hide():
        state['shown'] = None
        if bar.winfo_manager():
            bar.pack_forget()

    def show(link):
        title, open_text, ignore_text = words()
        short = link if len(link) <= 90 else link[:87] + '…'
        label.configure(text=RawText(f'{title}: {short}'))
        open_button.configure(text=RawText(open_text)); ignore.configure(text=RawText(ignore_text))
        state['shown'] = link
        if not bar.winfo_manager():
            children = panel.pack_slaves()
            bar.pack(fill='x', padx=12, pady=(8, 0), **({'before': children[0]} if children else {}))

    def use():
        link = state['shown']
        if link:
            state['seen'].add(link); hide()
            panel.url.set(link)

    def dismiss():
        if state['shown']:
            state['seen'].add(state['shown'])
        hide()

    open_button.configure(command=use); ignore.configure(command=dismiss)

    def check(event=None):
        if event is not None and event.widget is not app:
            return
        try:
            link = candidate(app.clipboard_get())
        except tk.TclError:
            link = None
        current = panel.url.get().strip() if hasattr(panel, 'url') else ''
        if link and link not in state['seen'] and link != current:
            show(link)
        elif not link and state['shown']:
            hide()

    app.bind('<FocusIn>', check, add='+')
    panel.clipboard_offer = {'check': check, 'show': show, 'hide': hide, 'bar': bar}
    return panel.clipboard_offer
