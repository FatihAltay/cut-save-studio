"""Whole-video conversion on the desktop: one FFmpeg pass, live progress.

A downloaded 4K AV1 video converted to H.264 used to go through the exact
cutting path: every frame was first decoded once only to index timestamps
(6-8 minutes for 10-minute 4K60, single-threaded) and only then encoded. A
whole video without cuts or audio processing needs no frame index: this pass
decodes and encodes once, reports progress from FFmpeg's own -progress
output, and is checked like a stream copy plus codec and duration.

Encoder settings follow edit_engine.render_command (codec, bitrate, quality,
preset, hardware encoder), so both paths give the same kind of file.
"""
import subprocess
import time
from pathlib import Path

EXTENSIONS = {'MP4': 'mp4', 'MKV': 'mkv', 'MOV': 'mov', 'WebM': 'webm'}


def command(source, destination, container, video_codec, audio_codec, metadata):
    from edit_engine import AUDIO, CONTAINERS, video_format, video_encoder
    from edit_models import EditOutput
    from runtime_paths import media_engine
    out = EditOutput(container=container, video_codec=video_codec, audio_codec=audio_codec,
                     include_audio=bool(metadata.get('has_audio')))
    cmd = [media_engine('ffmpeg'), '-v', 'error', '-nostdin', '-n', '-protocol_whitelist', 'file,pipe',
           '-threads', '0', '-i', str(source), '-map', '0:v:0']
    cmd += ['-map', '0:a:0'] if out.include_audio else ['-an']
    cmd += ['-c:v', video_encoder(video_codec), '-threads', '0', '-pix_fmt', video_format(video_codec)]
    # Rate, quality and speed: the same function edit_engine.render_command uses.
    # No bitrate is chosen for a whole download: H.264/H.265 get constant
    # quality (crf 18 / 22, or the GPU encoder's equivalent).
    from edit_engine import encoder_arguments
    cmd += encoder_arguments(video_codec, None, int(metadata.get('width') or 0))
    if out.include_audio:
        if AUDIO[audio_codec][1] == metadata.get('audio_codec'):
            cmd += ['-c:a', 'copy']        # same audio codec: no second encode
        else:
            cmd += ['-c:a', AUDIO[audio_codec][0]]
            if out.audio_bitrate:
                cmd += ['-b:a', str(out.audio_bitrate) + 'k']
    if container in ('MP4', 'MOV'):
        cmd += ['-movflags', '+faststart']
    cmd += ['-progress', 'pipe:1', '-nostats', '-f', CONTAINERS[container][0], str(destination)]
    try:
        import hardware_encoding
        return hardware_encoding.apply(cmd, video_codec)
    except Exception:
        return cmd


def transcode(source, folder, container, video_codec, audio_codec, metadata, owner, progress):
    """Converted file path in ``folder``; progress(0..1) while FFmpeg runs."""
    destination = Path(folder) / ('result.' + EXTENSIONS[container])
    cmd = command(source, destination, container, video_codec, audio_codec, metadata)
    try:
        return _run(cmd, destination, folder, video_codec, metadata, owner, progress)
    except ValueError as error:
        import hardware_encoding
        gpu = hardware_encoding.encoder_in(cmd)
        if str(error) != 'download_transcode_failed' or not gpu or owner.cancelled.is_set():
            raise
        # The GPU encoder failed: once more on the CPU, GPU off for this session.
        hardware_encoding.mark_broken(gpu)
        progress(0.0)
        cmd = command(source, destination, container, video_codec, audio_codec, metadata)
        return _run(cmd, destination, folder, video_codec, metadata, owner, progress)


def _run(cmd, destination, folder, video_codec, metadata, owner, progress):
    from edit_engine import RenderCancelled, VIDEO, probe
    duration = float(metadata.get('duration') or 0)
    log = Path(folder) / 'direct-transcode.stderr.log'
    with log.open('wb') as errors:
        process = owner._start(cmd, stdout=subprocess.PIPE, stderr=errors)
        try:
            for line in process.stdout:
                if owner.cancelled.is_set():
                    process.terminate(); break
                if line.startswith(b'out_time_us=') and duration > 0:
                    try:
                        progress(min(0.99, max(0.0, int(line.split(b'=', 1)[1]) / 1e6 / duration)))
                    except ValueError:
                        pass
            process.wait()
        except BaseException:
            process.kill(); process.wait(); destination.unlink(missing_ok=True); raise
    if owner.cancelled.is_set():
        destination.unlink(missing_ok=True)
        raise RenderCancelled()
    if process.returncode or not destination.is_file():
        destination.unlink(missing_ok=True)
        raise ValueError('download_transcode_failed')
    meta = probe(destination, owner)
    video = next((s for s in meta['streams'] if s.get('codec_type') == 'video'), None)
    if video is None or video.get('codec_name') != VIDEO[video_codec][1]:
        raise ValueError('download_codec_mismatch')
    if duration and abs(float(meta['format'].get('duration') or 0) - duration) > 1.0:
        raise ValueError('download_duration_mismatch')
    progress(1.0)
    return destination
