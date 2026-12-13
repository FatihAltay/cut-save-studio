"""Bounded real image encoding; never changes format, geometry or lossless mode."""
from pathlib import Path
import math
from image_convert import convert_image
MAX_ATTEMPTS = 9

def encode_photo(source, destination, fmt, options, target_mb=None, cancelled=lambda:False):
    if target_mb is not None and (not isinstance(target_mb,(int,float)) or not math.isfinite(target_mb)):
        raise ValueError('photo_target_invalid')
    target = None if target_mb is None else int(target_mb * 1_000_000)
    if target is not None and not 1 <= target <= 100_000_000:
        raise ValueError('photo_target_invalid')
    lossy = fmt in ('JPEG', 'JPG / JPEG') or fmt == 'WEBP' and not options.get('lossless', True)
    maximum = int(options.get('quality', 95))
    if not 1 <= maximum <= 100:raise ValueError('photo_quality_invalid')
    minimum = min(40, maximum)  # A deliberately selected lower quality remains explicit.
    destination = Path(destination)
    candidate = destination.with_name(destination.name + '.candidate')
    attempts = 0
    def encode(quality):
        nonlocal attempts
        if cancelled():raise ValueError('cancelled')
        attempts += 1
        candidate.unlink(missing_ok=True)
        warnings = convert_image(source, candidate, 'JPG / JPEG' if fmt == 'JPEG' else fmt,
                                 options={**options, 'quality':quality})
        if cancelled():raise ValueError('cancelled')
        size = candidate.stat().st_size
        return size, warnings
    selected = None
    try:
        # Lossless formats get exactly one encode, with no fictitious quality search.
        low, high = minimum, maximum
        quality = maximum
        while attempts < MAX_ATTEMPTS:
            size, warnings = encode(quality)
            if target is None or size <= target:
                candidate.replace(destination)
                selected = dict(bytes=size, quality=quality if lossy else None, attempts=attempts)
                selected_warnings = warnings
                if target is None or not lossy or quality == maximum:break
                low = quality + 1
            else:
                high = quality - 1
            if not lossy or high < low:break
            # Test the quality floor before bounded binary refinement.
            quality = minimum if selected is None and attempts == 1 else (low + high) // 2
        if selected is None:raise ValueError('photo_target_unreachable')
        selected['attempts'] = attempts
        return selected_warnings, selected
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    finally:
        candidate.unlink(missing_ok=True)
