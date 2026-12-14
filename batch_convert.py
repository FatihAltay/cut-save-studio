"""Rule-based batch conversion plan (no Tk; Modern only).

Every file gets its targets from the rule for its kind (video / audio / photo),
unless a per-file choice says otherwise:
  skip  -> no output ("all photos to GIF, except these")
  only  -> these formats instead of the rule
  add   -> the rule's format and these as well ("some photos also to JPEG")
Jobs are (path, category, format) in list order; the existing single-file
converter runs them one after another.
"""
from dataclasses import dataclass, field
from desktop_conversion_filter import VIDEO, AUDIO, EXTRACT, IMAGE

KINDS = ('video', 'audio', 'photo')
KIND_LABELS = {'video': 'Video', 'audio': 'Ses', 'photo': 'Fotoğraf'}
MODES = ('skip', 'only', 'add')
SUPPORTED_SUFFIXES = {
    '.mp4', '.mov', '.mkv', '.avi', '.webm', '.m4v', '.wmv', '.flv', '.mpg', '.mpeg', '.ts', '.mts', '.m2ts',
    '.3gp', '.ogv', '.gif', '.mp3', '.wav', '.flac', '.aac', '.m4a', '.ogg', '.opus', '.wma', '.aiff', '.aif',
    '.alac', '.ac3', '.amr', '.png', '.jpg', '.jpeg', '.webp', '.bmp', '.tif', '.tiff', '.heic', '.heif',
    '.avif', '.ico', '.tga', '.jxl', '.jp2', '.dds', '.qoi', '.apng'}


def safe_folder_name(fmt):
    """'MP4 (Evrensel)' -> 'MP4', 'JPG / JPEG' -> 'JPG', 'Apple ProRes 422 HQ' -> 'Apple-ProRes-422-HQ'."""
    import re
    name = fmt.split('(')[0].split(' / ')[0].strip().replace(' ', '-')
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', name).strip(' .')
    return name or 'Cikti'


def kind_of(source):
    """'video', 'audio', 'photo' or None from an inspected desktop_conversion_filter.Source."""
    categories = source.categories
    if VIDEO in categories:
        return 'video'
    if IMAGE in categories:
        return 'photo'
    if AUDIO in categories:
        return 'audio'
    return None


def category_for(source, kind, fmt):
    """Converter category that produces fmt from this source, or None when unsupported."""
    targets = source.targets or {}
    if fmt in targets.get('video', []) and kind == 'video':
        return VIDEO
    if fmt in targets.get('photo', []) and kind == 'photo':
        return IMAGE
    if fmt in targets.get('audio', []):
        return EXTRACT if kind == 'video' else AUDIO if kind == 'audio' else None
    return None


@dataclass
class Item:
    path: str
    source: object = None          # desktop_conversion_filter.Source once inspected
    kind: str | None = None
    error: str | None = None       # inspection failure
    status: dict = field(default_factory=dict)  # fmt -> 'queued'/'running'/'done'/'failed'/...


@dataclass
class Plan:
    rules: dict = field(default_factory=dict)      # kind -> fmt or None
    overrides: dict = field(default_factory=dict)  # path -> (mode, [fmt, ...])
    folders: dict = field(default_factory=dict)    # kind -> output folder (else the main one)
    path_folders: dict = field(default_factory=dict)  # path -> output folder for chosen files
    split_by_format: bool = False                  # put each format in its own subfolder

    def set_folder(self, kind, folder):
        if kind not in KINDS:
            raise ValueError('batch_kind_invalid')
        if folder:self.folders[kind] = str(folder)
        else:self.folders.pop(kind, None)

    def set_path_folder(self, paths, folder):
        for path in paths:
            if folder:self.path_folders[path] = str(folder)
            else:self.path_folders.pop(path, None)

    def folder_for(self, item, fmt, base):
        """Where this output goes: chosen-file folder, else the kind's folder, else base."""
        import os
        folder = self.path_folders.get(item.path) or self.folders.get(item.kind) or str(base)
        if self.split_by_format:
            folder = os.path.join(folder, safe_folder_name(fmt))
        return folder

    def set_rule(self, kind, fmt):
        if kind not in KINDS:
            raise ValueError('batch_kind_invalid')
        self.rules[kind] = fmt or None

    def override(self, paths, mode, formats=()):
        if mode not in MODES:
            raise ValueError('batch_mode_invalid')
        formats = [f for f in dict.fromkeys(formats) if f]
        if mode in ('only', 'add') and not formats:
            raise ValueError('batch_format_required')
        for path in paths:
            if mode == 'add' and self.overrides.get(path, ('', []))[0] == 'add':
                formats_now = list(dict.fromkeys(self.overrides[path][1] + formats))
                self.overrides[path] = ('add', formats_now)
            else:
                self.overrides[path] = (mode, list(formats))

    def reset(self, paths):
        for path in paths:
            self.overrides.pop(path, None)
            self.path_folders.pop(path, None)

    def formats_for(self, item):
        """Requested formats for one item, before checking support."""
        rule = self.rules.get(item.kind)
        base = [rule] if rule else []
        mode, extra = self.overrides.get(item.path, (None, []))
        if mode == 'skip':
            return []
        if mode == 'only':
            return list(extra)
        if mode == 'add':
            return list(dict.fromkeys(base + extra))
        return base

    def jobs(self, items):
        """[(item, category, fmt)] for supported targets; unsupported ones are reported apart."""
        jobs, unsupported = [], []
        for item in items:
            if item.source is None or item.kind is None:
                continue
            for fmt in self.formats_for(item):
                category = category_for(item.source, item.kind, fmt)
                (jobs if category else unsupported).append((item, category, fmt))
        return jobs, unsupported


def formats_by_kind(items):
    """Target formats offered for each kind present (union over its files, list order kept)."""
    result = {kind: [] for kind in KINDS}
    for item in items:
        if item.source is None or item.kind is None:
            continue
        targets = item.source.targets or {}
        keys = {'video': ('video', 'audio'), 'audio': ('audio',), 'photo': ('photo',)}[item.kind]
        for key in keys:
            for fmt in targets.get(key, []):
                if fmt not in result[item.kind]:
                    result[item.kind].append(fmt)
    return result


def image_options():
    """Defaults the single-file image panel would send; transparency goes on white."""
    return {'quality': 95, 'size': None, 'metadata': True, 'orientation': True, 'lossless': True, 'alpha': 'Beyaz'}
