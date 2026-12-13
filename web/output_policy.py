"""Hosted output ceiling and reviewable bitrate proposals; never a size promise."""
import math
from pathlib import Path
from edit_engine import FIXED_QUALITY_VIDEO, LOSSLESS_AUDIO, CONTAINERS, audio_bitrates

VIDEO_OUTPUT_BYTES = 1_000_000_000
SMALL_OUTPUT_BYTES = 100_000_000
MUX_MARGIN = .025
FIT_FRACTION = .90
MIN_VIDEO_KBPS, MAX_VIDEO_KBPS = 100, 20_000


def output_limit(kind='video'):
    return VIDEO_OUTPUT_BYTES if kind == 'video' else SMALL_OUTPUT_BYTES


def validate_output(path, limit=VIDEO_OUTPUT_BYTES):
    if Path(path).stat().st_size > limit:
        raise ValueError('output_limit_exceeded')


def finite_duration(value):
    try: value = float(value)
    except (ValueError, TypeError): return None
    return value if math.isfinite(value) and value > 0 else None


def audio_rate(codec, bitrate, include_audio):
    if not include_audio: return 0
    if codec == 'PCM 16-bit': return 1536
    if codec in LOSSLESS_AUDIO: return 3072
    return bitrate or 320  # Automatic encoder rate is unknown; disclose estimate.


def video_quote(*, duration, video_codec, audio_codec, bitrate_kbps, audio_bitrate,
                include_audio, container, frames=None, pixels=None, target_mb=None,
                available=None):
    duration = finite_duration(duration)
    estimate, basis = None, 'unknown'
    audio = audio_rate(audio_codec, audio_bitrate, include_audio)
    if video_codec in FIXED_QUALITY_VIDEO:
        if frames is not None and pixels and (not include_audio or duration):
            audio_bytes = duration * audio * 125 if duration else 0
            estimate = math.ceil((frames * pixels * 8 + audio_bytes) * (1 + MUX_MARGIN))
            basis = 'raw_frame_upper_bound'
    elif duration:
        estimate = math.ceil(duration * (bitrate_kbps + audio) * 125 * (1 + MUX_MARGIN))
        basis = 'bitrate_estimate'
        if target_mb is not None:
            estimate = math.ceil(target_mb * 1_000_000 * (1 + MUX_MARGIN))
            basis = 'target_estimate'
    result = dict(output_limit_bytes=VIDEO_OUTPUT_BYTES, estimated_output_bytes=estimate,
                  estimated_output_gb=None if estimate is None else estimate/1e9,
                  output_estimate_kind=basis, output_fit='unknown' if estimate is None else 'fits' if estimate<=VIDEO_OUTPUT_BYTES else 'may_exceed',
                  output_size_guaranteed=False, recommended_settings=None,
                  recommendation_feasible=False, recommendation_reason='duration_unknown',
                  recommended_estimated_output_bytes=None, quality_warning=None,
                  mux_margin_fraction=MUX_MARGIN, recommendation_limit_fraction=FIT_FRACTION,
                  effective_audio_kbps=audio, minimum_video_kbps=MIN_VIDEO_KBPS)
    if estimate is not None and estimate <= VIDEO_OUTPUT_BYTES:
        result.update(recommendation_feasible=True, recommendation_reason='already_fits')
        return result
    if not duration: return result
    videos, audios = (available or {}).get('video'), (available or {}).get('audio')
    if videos is None: videos = CONTAINERS[container][1]
    if audios is None: audios = CONTAINERS[container][2]
    proposed_video = video_codec
    proposed_audio, proposed_audio_rate = audio_codec, audio_bitrate
    changes = []
    if proposed_video in FIXED_QUALITY_VIDEO:
        proposed_video = next((v for v in ('H.264','VP9','AV1','H.265','VP8') if v in videos), None)
        if proposed_video is None:
            result['recommendation_reason'] = 'bitrate_codec_unavailable'; return result
        changes.append('video_codec_change')
    if include_audio and (audio_codec in LOSSLESS_AUDIO or not audio_bitrate):
        proposed_audio = next((a for a in ('AAC','Opus','MP3','Vorbis','AC3') if a in audios), None)
        if proposed_audio is None:
            result['recommendation_reason'] = 'bounded_audio_codec_unavailable'; return result
        proposed_audio_rate = 192
        changes.append('audio_codec_or_rate_change')
    audio = audio_rate(proposed_audio, proposed_audio_rate, include_audio)
    total_rate = VIDEO_OUTPUT_BYTES * FIT_FRACTION * 8 / duration / 1000 / (1 + MUX_MARGIN)
    rate = min(MAX_VIDEO_KBPS, math.floor(total_rate - audio))
    if rate < MIN_VIDEO_KBPS and include_audio:
        # A high selected audio rate must not make a feasible video look
        # impossible. Propose the largest supported lower rate that leaves
        # room for video, without muting audio or changing saved settings.
        lower_audio = next((value for value in sorted(audio_bitrates(proposed_audio), reverse=True)
                            if 0 < value < audio and total_rate - value >= MIN_VIDEO_KBPS), None)
        if lower_audio is not None:
            proposed_audio_rate = audio = lower_audio
            rate = min(MAX_VIDEO_KBPS, math.floor(total_rate - audio))
    if rate < MIN_VIDEO_KBPS:
        result.update(recommendation_reason='audio_budget_exceeds_limit' if total_rate <= audio else 'minimum_bitrate_cannot_fit',
                      quality_warning='use_shorter_sequence_or_desktop')
        return result
    proposed = dict(video_codec=proposed_video, audio_codec=proposed_audio,
                    audio_bitrate=proposed_audio_rate, bitrate_kbps=rate, compression='bitrate', target_mb=None)
    result.update(recommended_settings=proposed, recommendation_feasible=True,
                  recommendation_reason='codec_change_required' if changes else 'reduce_bitrate',
                  recommended_estimated_output_bytes=math.ceil(duration * (rate + audio) * 125 * (1 + MUX_MARGIN)),
                  quality_warning='codec_change_may_reduce_quality' if changes else 'low_bitrate_may_reduce_quality' if rate<1000 else 'bitrate_reduction_may_reduce_quality')
    return result


def conversion_quote(spec, item, available=None):
    meta = item.get('metadata', {})
    duration = finite_duration(meta.get('duration'))
    width, height = int(meta.get('width') or 0), int(meta.get('height') or 0)
    if width and height and spec.kind in ('video','photo'):
        from media_resize import resolve_resize
        width, height = resolve_resize(width, height, spec.resize, video=spec.kind=='video')
    if spec.kind == 'video':
        indexed = item.get('index')
        frames = len(indexed.pts) if indexed is not None else None
        if indexed is not None: duration = indexed.end_pts-indexed.pts[0]
        if frames is None and duration:
            from fractions import Fraction
            try:
                fps = float(Fraction(str(meta.get('fps') or 0)))
                frames = math.ceil(duration * fps) if math.isfinite(fps) and fps > 0 else None
            except (ValueError,ZeroDivisionError,OverflowError): pass
        return video_quote(duration=duration, video_codec=spec.video_codec, audio_codec=spec.audio_codec,
                           bitrate_kbps=spec.bitrate_kbps, audio_bitrate=spec.audio_bitrate,
                           include_audio=bool(meta.get('has_audio')), container=spec.format,
                           frames=frames, pixels=width*height,
                           target_mb=spec.target_mb if spec.compression=='target' else None, available=available)
    estimate = None
    if spec.kind == 'photo':
        pixels = width * height
        if pixels: estimate = math.ceil(pixels * 4 * (1+MUX_MARGIN))
    elif duration:
        if spec.format in ('WAV','FLAC','AIFF','ALAC'):
            bits = 16 if spec.format in ('WAV','AIFF') else 32
            rate = int(meta.get('sample_rate') or 48000)*int(meta.get('channels') or 2)*bits/1000
        else: rate = spec.audio_bitrate or 320
        estimate = math.ceil(duration*rate*125*(1+MUX_MARGIN))
    audio_calculation = None
    if spec.kind == 'audio' and spec.compression == 'target':
        from web.audio_target import audio_target_budget
        audio_calculation = audio_target_budget(spec.format, duration, spec.target_mb, meta.get('channels', 0))
        estimate = math.ceil(audio_calculation['estimated_mb'] * 1e6)
    result = dict(output_limit_bytes=SMALL_OUTPUT_BYTES, estimated_output_bytes=estimate,
                  estimated_output_gb=None if estimate is None else estimate/1e9,
                  output_estimate_kind='raw_media_envelope' if spec.kind=='photo' or spec.format in ('WAV','FLAC','AIFF','ALAC') else 'bitrate_estimate',
                  output_fit='unknown' if estimate is None else 'fits' if estimate<=SMALL_OUTPUT_BYTES else 'may_exceed',
                  output_size_guaranteed=False, recommended_settings=None, recommendation_feasible=False,
                  recommendation_reason='no_bitrate_recommendation' if spec.kind=='photo' else 'duration_unknown',
                  recommended_estimated_output_bytes=None, quality_warning=None,
                  mux_margin_fraction=MUX_MARGIN, recommendation_limit_fraction=FIT_FRACTION)
    if audio_calculation:result.update(output_estimate_kind='target_estimate', effective_audio_kbps=audio_calculation['audio_kbps'])
    if estimate is not None and estimate<=SMALL_OUTPUT_BYTES:
        result.update(recommendation_feasible=True, recommendation_reason='already_fits')
    elif spec.kind=='audio' and duration:
        maximum = SMALL_OUTPUT_BYTES*FIT_FRACTION*8/duration/1000/(1+MUX_MARGIN)
        rate = next((n for n in (320,256,192,128,96,48) if n<=maximum), None)
        if rate is None:
            result.update(recommendation_reason='minimum_bitrate_cannot_fit',quality_warning='use_shorter_source_or_desktop')
        elif spec.format in ('WAV','FLAC','AIFF','ALAC') and available is not None and 'MP3' not in available:
            result['recommendation_reason']='bitrate_codec_unavailable'
        else:
            fmt='MP3' if spec.format in ('WAV','FLAC','AIFF','ALAC') else spec.format
            result.update(recommended_settings=dict(format=fmt,audio_bitrate=rate,compression='none',target_mb=None),
                          recommendation_feasible=True, recommendation_reason='codec_change_required' if fmt!=spec.format else 'reduce_bitrate',
                          recommended_estimated_output_bytes=math.ceil(duration*rate*125*(1+MUX_MARGIN)),
                          quality_warning='audio_compression_may_reduce_quality')
    return result
