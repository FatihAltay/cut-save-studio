"""Versioned, metadata-only web-to-native handoff; no network or path adoption.

Only explicitly selected local files can be relinked. Names are display labels;
full-content SHA-256 and size establish identity, including duplicate filenames.
"""
import copy
import hashlib
import json
import math
import os
import re
from pathlib import Path

FORMAT = 'cut-save-studio-project'
VERSION = 1
MAX_BYTES = 16 * 1024**2
PROPERTY_KEYS = {'width', 'height', 'duration', 'fps', 'video_codec', 'audio_codec',
                 'has_audio', 'audio_bitrate_bps', 'video_bitrate_bps', 'format_name',
                 'container', 'photo_seconds'}
CONVERSION_KEYS = {'kind', 'format', 'video_codec', 'audio_codec', 'audio_bitrate',
                   'bitrate_kbps', 'compression', 'target_mb', 'quality', 'lossless',
                   'alpha', 'photo_max_edge', 'strip_personal_metadata', 'resize'}


def _filename(value):
    if (not isinstance(value, str) or len(value) > 4096 or value in ('.', '..')
            or any(ord(char) < 32 for char in value) or '/' in value or '\\' in value):
        raise ValueError('handoff_invalid_filename')


def _properties(raw):
    if not isinstance(raw, dict) or set(raw) - PROPERTY_KEYS:
        raise ValueError('handoff_invalid_source_properties')
    for value in raw.values():
        if isinstance(value, bool):
            continue
        if isinstance(value, str) and len(value) <= 128:
            continue
        if type(value) in (int, float) and math.isfinite(value) and value >= 0:
            continue
        raise ValueError('handoff_invalid_source_properties')


def _settings(raw):
    from web.convert_api import ConvertSpec
    if not isinstance(raw, dict) or set(raw) - CONVERSION_KEYS:
        raise ValueError('handoff_invalid_conversion_settings')
    if not {'kind', 'format'} <= set(raw):
        raise ValueError('handoff_invalid_conversion_settings')
    if any(not isinstance(raw[k], str) or not 1 <= len(raw[k]) <= 64
           for k in ('format', 'video_codec', 'audio_codec') if k in raw):
        raise ValueError('handoff_invalid_conversion_settings')
    ConvertSpec.model_validate({**raw, 'upload_id': '0' * 32}, strict=True)


def validate_manifest(raw):
    """Return a detached validated copy; unsupported versions fail closed."""
    if not isinstance(raw, dict) or raw.get('format') != FORMAT:
        raise ValueError('handoff_invalid_format')
    if type(raw.get('version')) is not int or raw['version'] != VERSION:
        raise ValueError('handoff_unsupported_version')
    base = {'format', 'version', 'operation', 'name', 'media'}
    if (raw.get('media') != 'relink-originals' or not isinstance(raw.get('name'), str)
            or len(raw['name']) > 200):
        raise ValueError('handoff_invalid_project')
    if raw['operation'] == 'edit':
        if set(raw) != base | {'project', 'source_properties'}:
            raise ValueError('handoff_invalid_project')
        from web.project_metadata import project_metadata
        project = project_metadata(raw['project'])
        if project.get('schema') != 1 or not project['clips'] or not project['sources']:
            raise ValueError('handoff_empty_edit')
        if len(project['sources']) > 40 or len(project['clips']) > 200:
            raise ValueError('handoff_project_resource_limit')
        ids = {source['id'] for source in project['sources']}
        if not isinstance(raw['source_properties'], dict) or set(raw['source_properties']) - ids:
            raise ValueError('handoff_invalid_source_properties')
        for value in raw['source_properties'].values():
            _properties(value)
        for source in project['sources']:
            _filename(source['name'])
            if source['relativePath']:
                raise ValueError('handoff_paths_not_allowed')
        for key in ('visual', 'music'):
            layer = project.get('layers', {}).get(key)
            if layer:
                _filename(layer['asset']['name'])
    elif raw['operation'] == 'convert':
        if set(raw) != base | {'settings', 'items'}:
            raise ValueError('handoff_invalid_project')
        _settings(raw['settings'])
        if not isinstance(raw['items'], list) or not 1 <= len(raw['items']) <= 40:
            raise ValueError('handoff_project_resource_limit')
        seen = set()
        for item in raw['items']:
            if not isinstance(item, dict) or set(item) != {'id', 'name', 'size', 'sha256', 'settings', 'source_properties'}:
                raise ValueError('handoff_invalid_item')
            if (not isinstance(item['id'], str) or not re.fullmatch(r'[a-f0-9-]{32,36}', item['id'])
                    or item['id'] in seen or type(item['size']) is not int or item['size'] <= 0
                    or not isinstance(item['sha256'], str) or not re.fullmatch(r'[a-f0-9]{64}', item['sha256'])):
                raise ValueError('handoff_invalid_source_identity')
            seen.add(item['id'])
            _filename(item['name'])
            _properties(item['source_properties'])
            _settings(item['settings'])
    else:
        raise ValueError('handoff_unsupported_operation')
    if len(json.dumps(raw, allow_nan=False).encode('utf-8')) > MAX_BYTES:
        raise ValueError('handoff_metadata_too_large')
    return copy.deepcopy(raw)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('handoff_duplicate_json_key')
        result[key] = value
    return result


def loads(data):
    if len(data.encode('utf-8') if isinstance(data, str) else data) > MAX_BYTES:
        raise ValueError('handoff_metadata_too_large')
    try:
        return validate_manifest(json.loads(data, object_pairs_hook=_unique_object,
                                            parse_constant=lambda _: (_ for _ in ()).throw(ValueError('handoff_nonfinite'))))
    except (KeyError, TypeError, OverflowError, RecursionError) as exc:
        raise ValueError('handoff_invalid_project') from exc


def load(path):
    with Path(path).open('rb') as stream:
        return loads(stream.read(MAX_BYTES + 1))


def dumps(manifest):
    return json.dumps(validate_manifest(manifest), ensure_ascii=False, indent=2, allow_nan=False)


def source_references(manifest):
    if manifest['operation'] == 'convert':
        return [('item:' + item['id'], item) for item in manifest['items']]
    project = manifest['project']
    refs = [('source:' + source['id'], source) for source in project['sources']]
    refs += [('layer:' + key, project['layers'][key]['asset']) for key in ('visual', 'music')
             if project.get('layers', {}).get(key)]
    return refs


def digest(path, cancelled=None):
    path = Path(path).resolve(strict=True)
    before = path.stat()
    if not path.is_file():
        raise ValueError('handoff_source_not_file')
    hasher = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            if cancelled is not None and cancelled.is_set():
                from edit_engine import RenderCancelled
                raise RenderCancelled()
            hasher.update(chunk)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ino):
        raise ValueError('handoff_source_changed')
    return before.st_size, hasher.hexdigest()


def relink(manifest, selected_paths, cancelled=None):
    """Never search saved paths, names or URLs; inspect only picker selections."""
    manifest = validate_manifest(manifest)
    if len(selected_paths) > 4096:
        raise ValueError('handoff_selection_limit')
    refs = source_references(manifest)
    wanted_sizes = {ref['size'] for _, ref in refs}
    found = {}
    for candidate in selected_paths:
        if cancelled is not None and cancelled.is_set():
            from edit_engine import RenderCancelled
            raise RenderCancelled()
        path = Path(candidate).resolve(strict=True)
        if path.is_file() and path.stat().st_size in wanted_sizes:
            found.setdefault(digest(path, cancelled), str(path))
    bindings = {key: found[(ref['size'], ref['sha256'])] for key, ref in refs
                if (ref['size'], ref['sha256']) in found}
    return bindings, [key for key, _ in refs if key not in bindings]


def relink_near_selection(manifest, selected_paths, cancelled=None, *, previous_bindings=None):
    """A picker selection authorizes a bounded, nonrecursive sibling search.

    Skip symlinks and subdirectories. No remembered path, drive-wide lookup,
    filename-only match, or external URL is ever used. Failures/cancellation do
    not mutate the project or a previous binding map.
    """
    manifest = validate_manifest(manifest)
    if not 1 <= len(selected_paths) <= 256:
        raise ValueError('handoff_selection_limit')
    candidates = set()
    folders = set()
    for selected in selected_paths:
        selected = Path(selected)
        if selected.is_symlink():
            raise ValueError('handoff_symlink_selection_not_allowed')
        path = selected.resolve(strict=True)
        if not path.is_file():
            raise ValueError('handoff_select_one_original_file')
        candidates.add(str(path))
        folders.add(path.parent)
    for folder in sorted(folders):
        with os.scandir(folder) as entries:
            for count, entry in enumerate(entries, 1):
                if cancelled is not None and cancelled.is_set():
                    from edit_engine import RenderCancelled
                    raise RenderCancelled()
                if count > 4096 or len(candidates) > 4096:
                    raise ValueError('handoff_folder_scan_limit_4096')
                if entry.is_file(follow_symlinks=False):
                    candidates.add(entry.path)
    # Earlier picker-approved files remain candidates, but must still match.
    for path in (previous_bindings or {}).values():
        if Path(path).is_file() and not Path(path).is_symlink():
            candidates.add(str(path))
    return relink(manifest, sorted(candidates), cancelled)


def verify_bindings(manifest, bindings, cancelled=None):
    """Rehash before every render, even when timestamps and names still match."""
    cache = {}
    for key, ref in source_references(manifest):
        if key not in bindings:
            raise ValueError('handoff_relink_required:' + key)
        path = str(Path(bindings[key]).resolve(strict=True))
        if path not in cache:
            cache[path] = digest(path, cancelled)
        if cache[path] != (ref['size'], ref['sha256']):
            raise ValueError('handoff_source_changed:' + key)
