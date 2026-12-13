"""Local rendering of a validated portable project using existing media engines.

No account tokens, web quotas, protocol handlers or remotely supplied paths are
used. The caller supplies picker-selected sources and an explicit output folder.
"""
from dataclasses import replace
from pathlib import Path
import json
import math
import shutil
import subprocess
import tempfile
import uuid

from edit_engine import EditRenderer, RenderCancelled, capture
from edit_models import EditSource, EditClip, EditOutput, EditPlan
from portable_project import validate_manifest, verify_bindings
from runtime_paths import media_engine
from web.compression import budget


class PortableRenderer(EditRenderer):
    # Keep native execution independent of hosted output limits/watchdogs.
    two_pass = False
    layer_duration_limit = None
    local_capacity_checks = True

    def _start(self, command, **kwargs):
        if (self.two_pass and '-c:v' in command
                and command[command.index('-c:v') + 1] == 'libx264' and '-progress' in command):
            destination = Path(command[-1])
            log = destination.parent / (destination.name + '.pass')
            first = list(command)
            first[first.index('-n')] = '-y'
            first[-3:] = ['-f', 'null', '-']
            first[-3:-3] = ['-pass', '1', '-passlogfile', str(log)]
            with (destination.parent / (destination.name + '.pass1.stderr.log')).open('wb') as errors:
                process = super()._start(first, stdout=subprocess.DEVNULL, stderr=errors)
                code = process.wait()
            if self.cancelled.is_set():
                raise RenderCancelled()
            if code:
                raise ValueError('handoff_first_pass_failed')
            command = list(command)
            command[-3:-3] = ['-pass', '2', '-passlogfile', str(log)]
        return super()._start(command, **kwargs)


def index_source(path, owner, workspace):
    """Streaming exact indexing in owned scratch, never beside a user's source."""
    from web.media import inspect
    path = Path(path).resolve(strict=True)
    before = path.stat()
    info = inspect(path, owner, enforce_upload_size=False)
    command = [media_engine('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe',
               '-format_whitelist', 'mov,matroska,webm,avi', '-select_streams', 'v:0',
               '-show_frames', '-show_entries',
               'frame=best_effort_timestamp_time,duration_time,pkt_duration_time',
               '-of', 'compact=p=0:nk=0', str(path)]
    pts = []
    final_duration = 0
    with tempfile.TemporaryFile(dir=workspace) as errors:
        process = owner._start(command, stdout=subprocess.PIPE, stderr=errors)
        try:
            while line := process.stdout.readline(8193):
                if owner.cancelled.is_set():
                    raise RenderCancelled()
                # Resource ceilings, never a guessed duration/FPS conversion.
                if len(line) > 8192 or errors.tell() > 4 * 1024**2 or len(pts) >= 2_000_000:
                    raise ValueError('handoff_index_memory_budget')
                fields = dict(part.split('=', 1) for part in line.decode().strip().split('|') if '=' in part)
                if 'best_effort_timestamp_time' not in fields:
                    continue
                value = float(fields['best_effort_timestamp_time'])
                if not math.isfinite(value) or value < 0 or (pts and value <= pts[-1]):
                    raise ValueError('handoff_source_timestamps_invalid')
                pts.append(value)
                final_duration = float(fields.get('duration_time') or fields.get('pkt_duration_time') or 0)
            code = process.wait()
            if owner.cancelled.is_set():
                raise RenderCancelled()
            if code or not pts or not math.isfinite(final_duration) or final_duration <= 0:
                raise ValueError('handoff_source_index_invalid')
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            process.stdout.close()
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('handoff_source_changed')
    return EditSource('local', str(path), tuple(pts), pts[-1] + final_duration,
                      info['width'], info['height'], info['has_audio'], info['video_codec'],
                      info['fps'], after.st_size, after.st_mtime_ns)


def _output(settings, sources, clips, has_music=False):
    return EditOutput(container=settings.get('container', settings.get('format', 'MP4')),
                      video_codec=settings.get('video_codec', 'H.264'),
                      audio_codec=settings.get('audio_codec', 'AAC'),
                      audio_bitrate=settings.get('audio_bitrate', 192),
                      video_bitrate=settings.get('bitrate_kbps', 4000),
                      width=settings.get('width'), height=settings.get('height'),
                      include_audio=has_music or any(source.has_audio and any(clip.source_id == source.id for clip in clips)
                                                    for source in sources))


def apply_compression(plan, settings, owner):
    mode = settings.get('compression', 'none')
    owner.two_pass = False
    if mode == 'target':
        from edit_engine import LOSSLESS_AUDIO
        if (plan.output.video_codec != 'H.264' or plan.output.audio_codec in LOSSLESS_AUDIO
                or not settings.get('target_mb') or not plan.output.audio_bitrate):
            raise ValueError('compression_target_codec')
    if mode != 'none':
        calculation = budget(plan.duration(), plan.output.audio_bitrate if plan.output.include_audio else 0,
                             **({'target_mb': settings['target_mb']} if mode == 'target'
                                else {'video_kbps': settings['bitrate_kbps']}))
        plan = replace(plan, output=replace(plan.output, video_bitrate=calculation['video_kbps']))
        owner.two_pass = mode == 'target'
    return plan


def build_edit_plan(manifest, bindings, owner, workspace):
    manifest = validate_manifest(manifest)
    if manifest['operation'] != 'edit':
        raise ValueError('handoff_expected_edit')
    verify_bindings(manifest, bindings, owner.cancelled)
    project = manifest['project']
    sources = []
    for saved in project['sources']:
        path = Path(bindings['source:' + saved['id']]).resolve(strict=True)
        if 'photo_seconds' in saved:
            from web.photo_sequence import photo_source
            folder = Path(workspace) / uuid.uuid4().hex
            folder.mkdir()
            source, _ = photo_source({'path': path, 'folder': folder}, saved['photo_seconds'], owner)
        else:
            source = index_source(path, owner, workspace)
        if (len(source.pts) != len(saved['pts']) or abs(source.end_pts - source.pts[0] - saved['end']) > .00001
                or any(abs(a - source.pts[0] - b) > .00001 for a, b in zip(source.pts, saved['pts']))):
            raise ValueError('handoff_frame_index_mismatch')
        sources.append(replace(source, id=saved['id']))
    clips = tuple(EditClip(c['source_id'], c['start_frame'], c['end_frame'], c.get('text', ''))
                  for c in project['clips'])
    settings = project['settings']
    layer_config = project.get('layers')
    plan = EditPlan(tuple(sources), clips, _output(settings, sources, clips, bool(layer_config and layer_config.get('music'))))
    if layer_config:
        from native_layer_media import prepare
        config = {'source_gain_db': layer_config['source_gain_db']}
        for key in ('visual', 'music'):
            if layer_config.get(key):
                config[key] = {k: v for k, v in layer_config[key].items() if k != 'asset'}
                config[key]['path'] = bindings['layer:' + key]
        layers = prepare(config, plan.duration(), owner, Path(workspace) / 'layers')
        plan = replace(plan, layers=layers)
    plan = apply_compression(plan, settings, owner)
    plan.validate(layer_duration_limit=None)
    return plan


def _check_space(folder):
    from native_render_capacity import DISK_HEADROOM
    if shutil.disk_usage(folder).free < DISK_HEADROOM:
        raise ValueError('native_output_disk_capacity')


def validate_photo_source(path):
    """Recheck decoded-image safety even for hand-edited portable manifests."""
    from PIL import Image
    from web.limits import MAX_PIXELS
    with Image.open(path) as image:
        if image.width * image.height > MAX_PIXELS or getattr(image, 'n_frames', 1) != 1:
            raise ValueError('handoff_photo_dimensions_or_animation_unsupported')


def _publish(partial, folder, owner):
    from media_publication import publish_reserved
    target = Path(folder) / ('web-conversion-' + uuid.uuid4().hex + partial.suffix)
    with target.open('xb'):
        pass
    identity = target.stat()
    try:
        publish_reserved(partial, target, owner.cancelled, {})
    except BaseException:
        current = target.stat()
        if current.st_size == 0 and (current.st_dev, current.st_ino) == (identity.st_dev, identity.st_ino):
            target.unlink()
        raise
    return {'path': str(target), 'bytes': target.stat().st_size}


def render_conversion(item, path, owner, workspace, output_folder, progress=lambda value: None):
    from web.convert_api import ConvertSpec, validate_selection
    from web.conversion_capabilities import AUDIO, PHOTO, AUDIO_DEMUXERS
    from web.limits import media_kind
    spec = ConvertSpec.model_validate({**item['settings'], 'upload_id': '0' * 32}, strict=True)
    validate_selection(spec)
    kind = media_kind(path)
    if kind != spec.kind and not (kind == 'video' and spec.kind == 'audio'):
        raise ValueError('source_type_mismatch')
    if spec.kind == 'video':
        from media_resize import resolve_resize
        source = index_source(path, owner, workspace)
        clips = (EditClip(source.id, 0, len(source.pts)),)
        output = _output(spec.model_dump(), (source,), clips)
        if spec.resize:
            width, height = resolve_resize(source.width, source.height, spec.resize, video=True)
            output = replace(output, width=width, height=height, resize_mode=spec.resize.get('mode', 'fit'))
        plan = apply_compression(EditPlan((source,), clips, output), spec.model_dump(), owner)
        return owner.render(plan, output_folder, 'web-conversion', progress)
    if spec.compression != 'none' or spec.target_mb is not None:
        raise ValueError('video_compression_only')
    _check_space(output_folder)
    if spec.kind == 'photo':
        from PIL import Image
        from image_convert import convert_image
        validate_photo_source(path)
        partial = Path(workspace) / ('result.' + PHOTO[spec.format])
        warnings = convert_image(path, partial, 'JPG / JPEG' if spec.format == 'JPEG' else spec.format,
                                 options={'quality': spec.quality, 'lossless': spec.lossless, 'metadata': True,
                                          'resize': spec.resize, 'max_edge': spec.photo_max_edge,
                                          'strip_personal_metadata': spec.strip_personal_metadata,
                                          'alpha': {'required': 'Seçim gerekli', 'white': 'Beyaz', 'black': 'Siyah'}[spec.alpha]})
        with Image.open(partial) as image:
            image.load()
        if owner.cancelled.is_set():
            raise RenderCancelled()
        _check_space(output_folder)
        return {**_publish(partial, output_folder, owner), 'warnings': [str(value) for value in warnings]}
    extension, codec = AUDIO[spec.format]
    partial = Path(workspace) / ('result.' + extension)
    command = [media_engine('ffmpeg'), '-v', 'error', '-nostdin', '-n', '-protocol_whitelist', 'file,pipe',
               '-format_whitelist', AUDIO_DEMUXERS, '-i', str(path), '-map', '0:a:0', '-vn', '-c:a', codec]
    if spec.format not in ('WAV', 'FLAC') and spec.audio_bitrate:
        command += ['-b:a', str(spec.audio_bitrate) + 'k']
    command += ['-progress', 'pipe:1', '-nostats', str(partial)]
    with (Path(workspace) / 'encode.log').open('wb') as errors:
        process = owner._start(command, stdout=subprocess.PIPE, stderr=errors)
        try:
            for _ in process.stdout:
                _check_space(output_folder)
            code = process.wait()
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            process.stdout.close()
    if owner.cancelled.is_set():
        raise RenderCancelled()
    if code:
        raise ValueError('audio_encode_failed')
    decoded = capture([media_engine('ffmpeg'), '-v', 'error', '-xerror', '-protocol_whitelist', 'file,pipe',
                       '-i', str(partial), '-f', 'null', '-'], owner)
    if decoded.returncode:
        raise ValueError('audio_decode_failed')
    _check_space(output_folder)
    return _publish(partial, output_folder, owner)


def render_manifest(manifest, bindings, output_folder, owner=None, progress=lambda value: None):
    """Caller must obtain output_folder from an explicit local directory picker."""
    manifest = validate_manifest(manifest)
    if output_folder is None or not str(output_folder).strip():
        raise ValueError('handoff_output_folder_required')
    folder = Path(output_folder).resolve(strict=True)
    if not folder.is_dir():
        raise ValueError('handoff_output_folder_required')
    owner = owner or PortableRenderer()
    verify_bindings(manifest, bindings, owner.cancelled)
    from desktop_quota import accept_source
    for source_path in dict.fromkeys(bindings.values()):
        if owner.cancelled.is_set():raise RenderCancelled()
        accept_source(source_path)
    _check_space(folder)
    # Scratch is exclusively generated by this call; original media is untouched.
    with tempfile.TemporaryDirectory(prefix='.css-handoff-', dir=folder) as scratch:
        workspace = Path(scratch)
        if manifest['operation'] == 'edit':
            plan = build_edit_plan(manifest, bindings, owner, workspace)
            return [owner.render(plan, folder, 'web-project', progress)]
        results = []
        for index, item in enumerate(manifest['items']):
            if owner.cancelled.is_set():
                raise RenderCancelled()
            verify_bindings(manifest, bindings, owner.cancelled)
            item_workspace = workspace / str(index)
            item_workspace.mkdir()
            results.append(render_conversion(item, bindings['item:' + item['id']], owner, item_workspace,
                                             folder, lambda value: progress((index + value) / len(manifest['items']))))
            progress((index + 1) / len(manifest['items']))
        return results
