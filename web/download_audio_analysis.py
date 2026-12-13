"""Per-segment analysis and decoded-output peak verification, never a live preview."""
import json,math,re
from dataclasses import replace
from edit_engine import capture,RenderCancelled
from runtime_paths import media_engine
from audio_protection import metrics,require_ceiling,AudioCeilingError

def run_analysis(path,start,duration,owner,filter):
    result=capture([media_engine('ffmpeg'),'-hide_banner','-nostdin','-protocol_whitelist','file,pipe',
                    '-i',str(path),'-vn','-af',f'atrim=start={start:.9f}:duration={duration:.9f},asetpts=PTS-STARTPTS,'+filter,
                    '-c:a','pcm_f32le','-f','null','-'],owner)
    if owner.cancelled.is_set():raise RenderCancelled()
    if result.returncode:raise ValueError('audio_analysis_failed')
    return result.stderr.decode(errors='replace')

def public_metrics(values):
    return {k:round(v,3) if isinstance(v,(int,float)) and math.isfinite(v) else None for k,v in values.items()}

def short_true_peak(path,start,duration,owner):
    # EBU integrated windows need more samples than a tiny cut. Measure the
    # oversampled waveform instead of declaring a non-silent cut silent.
    text=run_analysis(path,start,duration,owner,'aresample=192000,astats=metadata=0:reset=0')
    peak=metrics(text)['peak_dbfs']
    if peak is None or math.isnan(peak) or peak==math.inf:raise ValueError('audio_analysis_failed')
    return peak

def analyze(path,start,duration,config,owner):
    settings=config.settings()
    if not config.enabled:return settings,None
    text=run_analysis(path,start,duration,owner,f'astats=metadata=0:reset=0,loudnorm=I={config.lufs}:TP={config.true_peak}:LRA=11:print_format=json')
    chunks=re.findall(r'\{[^{}]*"input_i"[^{}]*\}',text,re.S)
    if not chunks:raise ValueError('audio_analysis_failed')
    raw=json.loads(chunks[-1]);measured={k:float(raw[k]) for k in ('input_i','input_tp','input_lra','input_thresh','target_offset')}
    source=metrics(text);source['true_peak_dbtp']=measured['input_tp'];source['lufs']=measured['input_i']
    if measured['input_tp']==-math.inf and source.get('peak_dbfs') is not None and math.isfinite(source['peak_dbfs']):
        measured['input_tp']=source['true_peak_dbtp']=short_true_peak(path,start,duration,owner)
    silent=measured['input_tp']==-math.inf
    report={'source':public_metrics(source),'silent':silent,'mode':config.mode,'ceiling_dbtp':config.ceiling_db if settings.limiter else None,
            'analysis':'silent' if silent else 'two_pass' if all(math.isfinite(v) for v in measured.values()) else 'short_or_unmeasurable_loudness'}
    if config.mode=='peak':
        gain=0 if silent else max(-30,min(12,config.ceiling_db-measured['input_tp']))
        settings=replace(settings,mode='Gain dB',gain=str(gain));report['applied_gain_db']=gain
    elif config.mode=='lufs' and all(math.isfinite(v) for v in measured.values()):
        settings=replace(settings,loudnorm_measurements=tuple(measured.values()))
    if silent:settings=replace(settings,mode='Gain dB',gain='0')
    return settings,report

def verify_segments(path,segments,owner):
    """segments = (duration, AudioSettings, report). Verify every requested ceiling."""
    offset=0;reports=[];overshoot=0
    for index,(duration,settings,source_report) in enumerate(segments):
        if source_report is not None:
            # Include codec padding at the end; duration validation bounds it below 1s.
            measured_duration=duration+1 if index==len(segments)-1 else duration
            text=run_analysis(path,offset,measured_duration,owner,'astats=metadata=0:reset=0,ebur128=peak=true')
            measured=metrics(text)
            if measured.get('true_peak_dbtp')==-math.inf and measured.get('peak_dbfs') is not None and math.isfinite(measured['peak_dbfs']):
                measured['true_peak_dbtp']=short_true_peak(path,offset,measured_duration,owner)
            ceiling=(settings.peak_ceiling if settings.peak_ceiling is not None else -1.) if settings.limiter else 0.
            # Missing diagnostics fail closed. Silence is represented as null in JSON.
            if any(measured.get(k) is None or math.isnan(measured[k]) or measured[k]==math.inf for k in ('peak_dbfs','true_peak_dbtp')):raise ValueError('audio_analysis_failed')
            # ebur128 prints true peak to 0.1 dB. Reserve its rounding error.
            conservative_peak=max(measured['peak_dbfs'],measured['true_peak_dbtp']+.05)
            if settings.limiter:
                overshoot=max(overshoot,conservative_peak-ceiling)
            reports.append({**source_report,'output':public_metrics(measured),'ceiling_verified':settings.limiter and conservative_peak<=ceiling})
        else:reports.append(None)
        offset+=duration
    return reports,overshoot
