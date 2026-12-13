"""Local output admission and free-space guard, independent of web quotas."""
import math
import shutil

# Leave space for logs/checkpoints and a clean failure, not a fixed media limit.
DISK_HEADROOM = 128 * 1024**2


def check_output_capacity(plan, folder, *, estimate=False):
    required = DISK_HEADROOM
    if estimate:
        from edit_engine import FIXED_QUALITY_VIDEO, LOSSLESS_AUDIO
        output = plan.output
        # Rate-controlled encoders have a useful estimate, not a byte guarantee.
        # Fixed-quality/lossless video can vary greatly; guard actual free space
        # during encoding instead of rejecting it on a misleading bitrate.
        if output.video_codec not in FIXED_QUALITY_VIDEO:
            audio_kbps = 0
            if output.include_audio:
                audio_kbps = (3072 if output.audio_codec in LOSSLESS_AUDIO
                              else output.audio_bitrate or 320)
            expected = plan.duration() * (output.video_bitrate + audio_kbps) * 125
            if not math.isfinite(expected) or expected < 0:
                raise ValueError('native_output_estimate_invalid')
            required += math.ceil(expected * 1.25)
    if shutil.disk_usage(folder).free < required:
        raise ValueError('native_output_disk_capacity')
    return required
