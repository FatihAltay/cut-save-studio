"""Source-stream compatibility shared by desktop and web; no I/O or UI imports."""


def allowed_targets(*, has_video: bool, has_audio: bool, is_image: bool,
                    runtime_targets: dict[str, list[str]]) -> dict[str, list[str]]:
    """Intersect verified source streams with runtime-supported output formats.

    Callers exclude attached pictures from has_video and positively identify images.
    Conflicting image/audio metadata fails closed. Returned lists are independent.
    """
    if any(type(value) is not bool for value in (has_video, has_audio, is_image)):
        return {}
    if is_image:
        kinds = ('photo',) if not has_audio else ()
    elif has_video:
        kinds = ('video', 'audio') if has_audio else ('video',)
    else:
        kinds = ('audio',) if has_audio else ()
    return {kind: list(dict.fromkeys(runtime_targets.get(kind, [])))
            for kind in kinds if runtime_targets.get(kind)}


def targets_for_metadata(metadata, runtime_targets):
    """Use server/native probe metadata, never filenames or client MIME hints."""
    m = metadata or {}
    return allowed_targets(has_video=m.get('kind') == 'video',
                           has_audio=m.get('has_audio') is True,
                           is_image=m.get('kind') == 'photo',
                           runtime_targets=runtime_targets)
