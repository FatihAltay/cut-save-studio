"""Local, lossless repair of HLS downloads saved as MPEG-TS.

yt-dlp's native HLS downloader writes raw MPEG-TS segments into a file named
by the format extension (often .mp4). yt-dlp would normally fix this with
FFmpeg, but the URL worker deliberately cannot start FFmpeg (network guard).
The parent repairs it here instead: file-only protocol, stream copy, then the
caller's unchanged strict container validation runs on the result.
"""
from pathlib import Path
from edit_engine import capture
from runtime_paths import media_engine

TS_PACKET = 188


def is_transport_stream(path):
    """MPEG-TS sync byte at three consecutive packet boundaries."""
    try:
        with Path(path).open('rb') as stream:
            head = stream.read(TS_PACKET * 3)
    except OSError:
        return False
    return len(head) == TS_PACKET * 3 and all(head[i * TS_PACKET] == 0x47 for i in range(3))


def repair(path, owner, *, kind='video'):
    """Return a validated-container path; non-TS inputs are returned unchanged.

    MP4/M4A is tried first so Auto keeps a widely compatible container;
    codecs MP4 cannot hold fall back to Matroska. Partial outputs are removed.
    """
    path = Path(path)
    if not is_transport_stream(path):
        return path
    targets = [('.mp4', 'mp4'), ('.mkv', 'matroska')] if kind == 'video' else [('.m4a', 'mp4'), ('.mka', 'matroska')]
    maps = ['-map', '0:v:0', '-map', '0:a:0?'] if kind == 'video' else ['-map', '0:a:0']
    for suffix, muxer in targets:
        output = path.with_name(path.stem + '-remux' + suffix)
        if output.exists():
            raise ValueError('download_remux_failed')
        command = [media_engine('ffmpeg'), '-v', 'error', '-nostdin', '-n',
                   '-protocol_whitelist', 'file,pipe', '-f', 'mpegts', '-i', str(path),
                   *maps, '-c', 'copy', '-f', muxer, str(output)]
        result = capture(command, owner)
        if getattr(owner, 'cancelled', None) is not None and owner.cancelled.is_set():
            output.unlink(missing_ok=True)
            from edit_engine import RenderCancelled
            raise RenderCancelled()
        if result.returncode == 0 and output.is_file() and output.stat().st_size > 0:
            (path.parent / 'transport-remux.json').write_text(
                '{"input":"mpegts","output":"%s"}' % muxer, encoding='utf-8')
            path.unlink(missing_ok=True)
            return output
        output.unlink(missing_ok=True)
    raise ValueError('download_remux_failed')
