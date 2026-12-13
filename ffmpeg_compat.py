"""Probe the actual executable, not a vendor/version string, for file graphs."""
from functools import lru_cache
from pathlib import Path
import logging
import os
import subprocess
import tempfile

FLAGS = 0x08000000 if os.name == 'nt' else 0


def log_encoder_failure(stderr_path, exit_code):
    # Only an allowlisted category and numeric exit status reach server logs.
    # Never interpolate raw stderr, command lines, media names or local paths.
    try:
        with Path(stderr_path).open('rb') as stream:
            stderr = stream.read(65536).lower()
    except OSError:
        stderr = b''
    from media_failure import classify
    category = classify(stderr)
    logging.getLogger(__name__).error('ffmpeg_failure category=%s exit_code=%d', category, exit_code)
    return category


@lru_cache(maxsize=8)
def _probe(executable, size, modified_ns):
    # A tiny generated frame proves parsing AND execution. No owner media is read.
    # Cache by executable identity; a binary upgrade invalidates this result.
    with tempfile.TemporaryDirectory(prefix='scs-ffmpeg-probe-') as folder:
        graph = Path(folder) / 'probe.filters'
        graph.write_text('color=c=black:s=16x16:r=25:d=0.04[v]', encoding='utf-8')
        for option, time_base in (
            ('-/filter_complex', 'filter'),
            ('-filter_complex_script', 'filter'),
            # FFmpeg 5.x also predates the named encoder time base "filter".
            # concat uses AV_TIME_BASE (microseconds); retain that precision.
            ('-filter_complex_script', '1:1000000'),
            ('-/filter_complex', '1:1000000'),
        ):
            command = [executable, '-hide_banner', '-loglevel', 'error', '-nostdin',
                       option, str(graph), '-map', '[v]', '-frames:v', '1',
                       '-c:v', 'wrapped_avframe', '-enc_time_base:v', time_base,
                       '-fps_mode', 'passthrough', '-f', 'null', '-']
            try:
                result = subprocess.run(command, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.PIPE, timeout=10, creationflags=FLAGS)
            except subprocess.TimeoutExpired:
                continue
            if result.returncode == 0:
                return option, time_base
    logging.getLogger(__name__).error('ffmpeg_failure category=filter_graph_compatibility_unavailable')
    raise RuntimeError('FFmpeg file filtergraph support could not be verified')


def file_graph_options(executable):
    path = Path(executable).resolve()
    stat = path.stat()
    return _probe(str(path), stat.st_size, stat.st_mtime_ns)
