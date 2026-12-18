"""Shared complete local-media validation for downloads and rendered outputs."""
import json
from pathlib import Path
from runtime_paths import media_engine


SAR_ROUNDING_TOLERANCE = 0.01


def plain_geometry(stream):
    """True for square pixels without rotation metadata.

    Encoders store SARs like 640:639 when 16:9 is rounded to whole pixels
    (426x240). Those are square for display purposes. Real anamorphic
    sources (e.g. 4:3 or 32:27) and any rotation stay rejected.
    """
    sar = stream.get('sample_aspect_ratio') or '1:1'
    if sar not in ('1:1', '0:1', 'N/A'):
        try:
            num, den = (int(x) for x in sar.split(':'))
            if num <= 0 or den <= 0 or abs(num / den - 1) > SAR_ROUNDING_TOLERANCE:
                return False
        except ValueError:
            return False
    return not any(abs(float(x.get('rotation', 0))) > .01 for x in stream.get('side_data_list', []))


def decoded_frames(result):
    """Video frames a counted decode_media pass wrote, or None when it did not finish."""
    import re
    text=(result.stdout or b'').decode(errors='replace')
    counts=re.findall(r'^frame=\s*(\d+)\s*$',text,re.M)
    return int(counts[-1]) if counts and 'progress=end' in text else None


def decode_media(path, owner, *, log_prefix=None, count_frames=False):
    """Decode every frame and sample. With count_frames the same pass also
    reports the decoded video frame count as result.frames, so a render needs
    no separate ffprobe -count_frames decode."""
    # Import lazily: the renderer also calls this function.
    from edit_engine import capture
    base=[media_engine('ffmpeg'),'-v','error','-nostdin','-xerror']
    tail=['-protocol_whitelist','file,pipe','-i',str(path),
          '-map','0:v?','-map','0:a?','-enc_time_base:v','demux',
          *(['-fps_mode','passthrough','-progress','pipe:1','-nostats'] if count_frames else []),'-f','null','-']
    first=capture([*base,*tail],owner)
    first.frames=decoded_frames(first) if count_frames else None
    if (first.returncode==0 and (not count_frames or first.frames is not None)) or owner.cancelled.is_set():return first
    prefix=Path(log_prefix) if log_prefix is not None else Path(path).with_suffix('')
    Path(str(prefix)+'-decoder-primary.stderr.log').write_bytes(first.stderr)
    # One bounded independent full decode. Never skip frames, audio, or -xerror.
    # Failure of both attempts remains a failure; this is not a repair operation.
    second=capture([*base,'-threads','1','-cpuflags','0',*tail],owner)
    Path(str(prefix)+'-decode-attempts.json').write_text(json.dumps(
        {'primary_exit':first.returncode,'portable_cpu_exit':second.returncode}),encoding='utf-8')
    second.frames=decoded_frames(second) if count_frames else None
    if count_frames and second.returncode==0 and second.frames is None:second.returncode=1
    return second
