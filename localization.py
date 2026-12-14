"""Source-text catalogs with safe fallback and live widget subscriptions."""
import json
from pathlib import Path
import weakref
from runtime_paths import asset

language = 'tr'
widgets = weakref.WeakSet()
catalogs = {}
fallbacks = {}
LANGUAGES = {'tr':'TR', 'en':'ENG', 'de':'DE', 'es':'ES', 'pt':'PT', 'nl':'NL', 'fr':'FR', 'it':'IT', 'ru':'RU', 'ar':'AR', 'uk':'UK'}
for code in LANGUAGES:
    try:
        catalogs[code] = json.loads((asset('locales') / (code + '.json')).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        catalogs[code] = {}


MODERN_ONLY = {'ja': 'JA'}


def enable_modern_languages():
    """Opt-in at modern construction; importing shared engines leaves Classic alone."""
    from turkic_locales import LANGUAGES as additions, catalog
    # Modern-only full catalogs outside the Turkic registry (AI drafts, native review needed).
    for code, label in MODERN_ONLY.items():
        LANGUAGES[code] = label
        try:
            catalogs[code] = json.loads((asset('locales') / (code + '.json')).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            catalogs[code] = {}
        fallbacks[code] = 'en'
    for code, (label, native, english, script) in additions.items():
        LANGUAGES[code] = label
        catalogs[code] = catalog(code)
        fallbacks[code] = 'en'


class Message(str):
    """Keep runtime values separate so live language changes never edit file paths."""
    def __new__(cls, source, *values):
        instance = super().__new__(cls, source.format(*values) if values else source)
        instance.source = source
        instance.values = values
        return instance


class RawText(str):
    """User titles and paths must never be interpreted as translation keys."""
    pass


class LocalizedError(ValueError):
    """Retain a validation template for both immediate and live error display."""
    def __init__(self, source, *values):
        self.message = Message(source, *values)
        super().__init__(self.message)

    def __str__(self):
        return tr(self.message)


def tr(source):
    if isinstance(source, RawText): return str(source)
    if isinstance(source, Message):
        template = (catalogs.get(language, {}).get(source.source)
                    or catalogs.get(fallbacks.get(language), {}).get(source.source)
                    or source.source)
        if not source.values: return template
        try:
            return template.format(*(tr(value) if isinstance(value, Message) else value for value in source.values))
        except (ValueError, IndexError, KeyError):
            return source.source.format(*source.values)
    if not isinstance(source, str) or not source:
        return source
    return (catalogs.get(language, {}).get(source)
            or catalogs.get(fallbacks.get(language), {}).get(source)
            or catalogs['tr'].get(source) or source)


def set_language(code):
    global language
    # Headless media conversion uses Message without requiring Tk libraries.
    if widgets:
        from tkinter import TclError
    # Complete the current color transaction before locale geometry changes.
    for widget in list(widgets):
        transition=getattr(widget,'theme_transition',None)
        if transition is not None and transition.running:
            transition.start(transition.value,reduced=True)
    language = code if code in catalogs else 'tr'
    for widget in list(widgets):
        try:
            exists = widget.winfo_exists()
        except TclError:
            exists = False
        if exists:
            widget.refresh_language()
        else:
            widgets.discard(widget)
