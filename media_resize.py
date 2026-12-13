"""Bounded standard resampling shared by conversion frontends; no AI synthesis."""
MAX_SIDE = 8192
MAX_PIXELS = 8_388_608


def validate_resize(value):
    if value is None:
        return None
    if not isinstance(value, dict) or not {'width', 'height'} <= set(value) or set(value) - {'width', 'height', 'mode'}:
        raise ValueError('resize_dimensions_invalid')
    if any(type(value[k]) is not int or not 2 <= value[k] <= MAX_SIDE for k in ('width', 'height')):
        raise ValueError('resize_dimensions_invalid')
    if value.get('mode', 'fit') not in ('fit', 'pad', 'crop', 'stretch'):
        raise ValueError('resize_mode_invalid')
    if value['width'] * value['height'] > MAX_PIXELS:
        raise ValueError('resize_pixel_budget')
    return value


def resolve_resize(width, height, value, *, video=False):
    validate_resize(value)
    if width <= 0 or height <= 0:
        raise ValueError('resize_source_invalid')
    if value is None:
        return (width + width % 2, height + height % 2) if video else (width, height)
    if value.get('mode', 'fit') != 'fit':
        unit = 2 if video else 1
        if value['mode']=='pad' and min(width,height)*min(value['width']/width,value['height']/height)<unit:
            raise ValueError('resize_aspect_too_narrow')
        if value['mode']=='crop' and min(width,height*value['width']/value['height'],height,width*value['height']/value['width'])<unit:
            raise ValueError('resize_aspect_too_narrow')
        return tuple(value[k] // unit * unit for k in ('width', 'height'))
    ratio = min(value['width'] / width, value['height'] / height)
    unit = 2 if video else 1
    if min(width,height)*ratio < unit:
        raise ValueError('resize_aspect_too_narrow')
    result = tuple(max(unit, int(n * ratio / unit + 1e-9) * unit) for n in (width, height))
    if result[0] * result[1] > MAX_PIXELS:
        raise ValueError('resize_pixel_budget')
    return result


def video_resize_filter(width, height, mode='pad'):
    """Bounded intermediates even for extreme source/target aspect ratios."""
    if mode not in ('fit', 'pad', 'crop', 'stretch'):
        raise ValueError('resize_mode_invalid')
    scale = f'scale={width}:{height}:flags=lanczos'
    if mode == 'crop':
        # Crop the source before scaling: never allocate a huge enlarged frame.
        ratio = f'{width}/{height}'
        return f"crop=w='min(iw,ih*{ratio})':h='min(ih,iw/({ratio}))'," + scale + ',setsar=1'
    if mode != 'stretch':
        scale += f':force_original_aspect_ratio=decrease:force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2'
    return scale + ',setsar=1'


def apply_video_resize(command, width, height, value):
    """Insert one scale in the existing encode, never an intermediate encode."""
    w, h = resolve_resize(width, height, value, video=True)
    result = list(command)
    scale = video_resize_filter(w, h, (value or {}).get('mode', 'fit'))
    if '-vf' in result:
        i = result.index('-vf') + 1
        result[i] += ',' + scale
    else:
        result[-1:-1] = ['-vf', scale]
    for flag in ('-c:v', '-vcodec', '-c'):
        if flag in result and result[result.index(flag) + 1] == 'copy':
            # Legacy MKV defaults to copy; scaling necessarily needs an encoder.
            from edit_engine import capabilities
            if 'H.264' not in capabilities().get('MKV',{}).get('video',[]):
                raise ValueError('resize_requires_video_encoder')
            result[result.index(flag) + 1]='libx264'
            result[-1:-1]=['-crf','18','-pix_fmt','yuv420p']
    return result, (w, h)
