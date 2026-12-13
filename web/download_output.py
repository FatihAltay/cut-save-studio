"""Hosted download estimates; byte checks remain authoritative at publication."""
import math
from web.output_policy import VIDEO_OUTPUT_BYTES, video_quote, finite_duration
from web.download_quality import candidates, source_codec
from edit_engine import VIDEO, AUDIO, CONTAINERS


def download_quote(metadata, spec, *, premium=False):
    if getattr(spec,'media_kind','video')=='audio':
        from web.output_policy import SMALL_OUTPUT_BYTES
        duration=sum(c.end_seconds-c.start_seconds for c in spec.time_cuts) if spec.time_cuts else finite_duration(metadata.get('duration'))
        rate=spec.audio_bitrate if spec.audio_format in ('MP3','AAC') else spec.audio_sample_rate*2*({'pcm_s16le':16,'pcm_s24le':24,'pcm_f32le':32}[spec.audio_pcm] if spec.audio_format=='WAV' else 24)/1000
        estimate=math.ceil(duration*rate*125*1.025) if duration and spec.audio_format!='FLAC' else None
        return dict(output_limit_bytes=SMALL_OUTPUT_BYTES,estimated_output_bytes=estimate,
                    output_fit='unknown' if estimate is None else 'fits' if estimate<=SMALL_OUTPUT_BYTES else 'may_exceed',
                    recommended_settings=None,recommendation_feasible=False,output_size_guaranteed=False)
    formats = candidates(metadata, spec.resolution, spec.fps, spec.format_id, spec.container,premium=premium)
    duration = finite_duration(metadata.get('duration'))
    if spec.time_cuts:
        duration = sum(c.end_seconds-c.start_seconds for c in spec.time_cuts)
    selected=formats[0]
    container=spec.container if spec.container!='Auto' else {'mp4':'MP4','webm':'WebM','mov':'MOV','mkv':'MKV'}.get(selected.get('extension'),'MKV')
    video_names,audio_names=CONTAINERS[container][1:]
    source_video,source_audio=source_codec(selected.get('vcodec')),source_codec(selected.get('acodec'))
    compatible=source_video in [VIDEO[n][1] for n in video_names] and (metadata.get('has_audio') is False or source_audio in [AUDIO[n][1] for n in audio_names])
    if spec.time_cuts or getattr(getattr(spec,'whole_audio',None),'enabled',False) or spec.video_codec != 'Auto' or spec.audio_codec != 'Auto' or spec.container!='Auto' and not compatible:
        # Match EditOutput defaults used by download_finish. Fixed quality codecs
        # cannot be budgeted from a bitrate; their result remains unknown.
        video=spec.video_codec if spec.video_codec!='Auto' else next((n for n in video_names if VIDEO[n][1]==source_video),video_names[0])
        audio=spec.audio_codec if spec.audio_codec!='Auto' else next((n for n in audio_names if AUDIO[n][1]==source_audio),audio_names[0])
        quote = video_quote(duration=duration, video_codec=video,
                            audio_codec=audio,
                            bitrate_kbps=8000, audio_bitrate=192,
                            include_audio=metadata.get('has_audio') is not False,
                            container=container)
        # Download does not expose bitrate settings. Never offer an inapplicable proposal.
        quote.update(recommended_settings=None, recommendation_feasible=False)
        return quote
    sizes = [finite_duration(f.get('bytes') or f.get('estimated_bytes')) for f in formats]
    known=max((s for s in sizes if s is not None),default=0)
    unknown=any(f.get('separate_audio') for f in formats) or any(s is None for s in sizes)
    estimate = math.ceil(known) if known>VIDEO_OUTPUT_BYTES or not unknown else None
    if estimate is not None and spec.container!='Auto': estimate=math.ceil(estimate*1.025)
    return dict(output_limit_bytes=VIDEO_OUTPUT_BYTES, estimated_output_bytes=estimate,
                output_fit='unknown' if estimate is None else 'may_exceed' if estimate>VIDEO_OUTPUT_BYTES else 'fits',
                recommended_settings=None, recommendation_feasible=False, output_size_guaranteed=False)
