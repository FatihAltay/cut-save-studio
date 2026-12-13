"""Shared audio semantics; independent of Tk and video frame selection."""
import math
from dataclasses import dataclass

def ses_filtresi_olustur(ayar, *, codec=None, encoding_headroom_db=1.0):
    """Gain is a relative amplitude change; LUFS/true peak are independent targets."""
    mode = ayar.get("audio_mode", "legacy")
    # AAC can overshoot the pre-encode ceiling. Reserve 1 dB at the limiter,
    # not at the user's gain stage; quiet audio below the ceiling is unchanged.
    # This is headroom, not a guarantee: final decoded peaks must still be checked.
    if not math.isfinite(encoding_headroom_db) or not 0<=encoding_headroom_db<=12:
        raise ValueError('Invalid encoding headroom')
    maximum=float(ayar.get('limiter_ceiling_db',-1))
    if not math.isfinite(maximum) or not -30<=maximum<=0:raise ValueError('Invalid audio ceiling')
    custom='limiter_ceiling_db' in ayar
    effective=maximum-(encoding_headroom_db if str(codec).lower() in ('aac','m4a') or custom else 0)
    # alimiter's minimum linear threshold is 0.0625. Lower ceilings use a
    # post-limiter attenuation rather than clamping away the requested ceiling.
    base=max(-20,effective);ceiling=format(10**(base/20),'.12f')
    protection = (f',aresample=192000,alimiter=limit={ceiling}:level=false:latency=true,aresample=48000'
                  +(f',volume={effective-base:.9f}dB' if effective<base else '')) if ayar.get('limiter') else ''
    if mode == "gain":
        gain = float(ayar.get("gain_db", 0))
        if not math.isfinite(gain) or not -30 <= gain <= 12:
            raise ValueError("Ses kazancı -30 ile +12 dB arasında olmalı.")
        return f"volume={gain}dB:precision=double" + protection
    lufs = float(ayar.get("lufs", -14))
    tp = float(ayar.get("db", -1.5))
    if mode == "legacy" and (tp <= -9 or lufs <= -26):
        return f"volume={tp}dB"
    loudnorm=f"loudnorm=I={max(-70, min(-5, lufs))}:TP={max(-9, min(0, tp))}:LRA=11"
    measured=ayar.get('loudnorm_measurements')
    if measured:
        if len(measured)!=5 or not all(math.isfinite(v) for v in measured):raise ValueError('Invalid loudness analysis')
        loudnorm+=':'+':'.join(f'{k}={v}' for k,v in zip(('measured_I','measured_TP','measured_LRA','measured_thresh','offset'),measured))+':linear=true'
    return loudnorm + protection

def audio_snapshot(enabled, mode, gain_text, lufs_text, tp_text, limiter_selected):
    selected_mode = 'lufs' if mode == 'LUFS' else 'gain'
    if not enabled:
        return dict(audio_mode='gain', gain_db='0', norm=False, limiter=False,
                    normalization_enabled=False, manual_gain_db=gain_text,
                    preferred_audio_mode=selected_mode, limiter_selected=bool(limiter_selected),
                    lufs=lufs_text, db=tp_text)
    gain=float(str(gain_text).strip().replace(',', '.') or '0')
    lufs=float(str(lufs_text).strip().replace(',', '.') or '-14')
    tp=float(str(tp_text).strip().replace(',', '.') or '-1.5')
    if not all(math.isfinite(v) for v in (gain,lufs,tp)):
        raise ValueError('Ses değerleri sonlu bir sayı olmalı.')
    if not -30 <= gain <= 12:raise ValueError('Gain -30 ile +12 dB arasında olmalı.')
    if not -70 <= lufs <= -5 or not -9 <= tp <= 0:
        raise ValueError('LUFS -70 … -5; True Peak -9 … 0 aralığında olmalı.')
    limiter=bool(limiter_selected)
    return dict(audio_mode=selected_mode,gain_db=str(gain),manual_gain_db=str(gain),
                preferred_audio_mode=selected_mode,normalization_enabled=True,
                limiter_selected=limiter,limiter=limiter,
                norm=selected_mode=='lufs' or gain!=0 or limiter,lufs=str(lufs),db=str(tp))

@dataclass(frozen=True)
class AudioSettings:
    enabled: bool = False
    mode: str = 'Gain dB'
    gain: str = '0'
    lufs: str = '-14'
    true_peak: str = '-1.5'
    limiter: bool = False
    peak_ceiling: float | None = None
    loudnorm_measurements: tuple[float,...] | None = None

    def snapshot(self):
        result=audio_snapshot(self.enabled,self.mode,self.gain,self.lufs,self.true_peak,self.limiter)
        if self.peak_ceiling is not None:
            if not math.isfinite(self.peak_ceiling) or not -30<=self.peak_ceiling<=0:raise ValueError('Invalid audio ceiling')
            result['limiter_ceiling_db']=self.peak_ceiling
        if self.loudnorm_measurements is not None:result['loudnorm_measurements']=self.loudnorm_measurements
        return result
