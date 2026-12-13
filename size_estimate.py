"""Conservative decimal-MB planning ranges, never a VBR size guarantee."""
import math
def estimate(duration,video_kbps=None,audio_kbps=0,*,video_codec='',audio_codec='',container='MP4',width=None,height=None,fps=None):
    unknown=any(c in video_codec for c in ('FFV1','ProRes','MJPEG','DNx')) or any(c in audio_codec for c in ('FLAC','ALAC'))
    overhead=.025 if container=='MKV' else .02
    rate=float(video_kbps or 0)+float(audio_kbps or 0)
    valid=duration is not None and math.isfinite(float(duration)) and float(duration)>0 and math.isfinite(rate) and rate>0
    mb=rate*float(duration)*(1+overhead)/8000 if valid and not unknown else None
    return dict(low=mb*.8 if mb is not None else None,high=mb*1.25 if mb is not None else None,duration=duration,width=width,height=height,fps=fps,video_codec=video_codec,audio_codec=audio_codec,container=container,video_kbps=video_kbps,audio_kbps=audio_kbps,overhead=overhead)
def _num(value,digits):
    """Display only: 29.97002997 -> 29.97, 1750.74 kbps -> 1751; '?' when unknown."""
    if not value:return '?'
    try:return f"{float(value):.{digits}f}".rstrip('0').rstrip('.') if digits else str(round(float(value)))
    except (TypeError,ValueError):return str(value)

def describe(value):
    size='Belirsiz / Unknown' if value['low'] is None else f"{value['low']:.2f}–{value['high']:.2f} MB"
    return (f"≈ {size} · {_num(value['duration'],2)} s · {value['width'] or '?'}×{value['height'] or '?'} · {_num(value['fps'],3)} FPS\n"
            f"{value['container']} · {value['video_codec']} / {value['audio_codec']} · {_num(value['video_kbps'],0)} + {_num(value['audio_kbps'],0) if value['audio_kbps'] else 0} kbps · ~{value['overhead']*100:.1f}% kapsayıcı\n"
            'VBR / içerik aralığın dışına çıkabilir; boyut garantisi değildir. Sabit kalite/kayıpsız sonuç içerik ölçümü gerektirir.')
