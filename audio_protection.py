"""Bounded final AAC verification; retry original input, never decoded AAC."""
import json,math,os,re,uuid
from pathlib import Path

class AudioCeilingError(RuntimeError):
    """The selected output cannot safely publish the measured audio."""


def require_ceiling(measured, ceiling=0.0):
    """Fail closed on missing diagnostics; silence (-inf) is valid."""
    peaks = [measured.get(key) for key in ('peak_dbfs', 'true_peak_dbtp')]
    if any(p is None or math.isnan(p) or p == math.inf for p in peaks):
        raise AudioCeilingError('Ses çıkış tavanı doğrulanamadı; çıktı yayımlanmadı. İş günlüğünü kontrol edin.')
    if max(peaks) > ceiling:
        raise AudioCeilingError(
            f'Ses çıkış tavanını aşıyor ({max(peaks):.2f} dB; sınır {ceiling:g} dB). '
            'Çıktı yayımlanmadı. Gain sessizce azaltılmadı. Clipping korumasını açıkça '
            'seçin, gain değerini değiştirin veya uygun float PCM çıktısını kullanın.')


def metrics(stderr):
    overall=stderr.rsplit('Overall',1)[-1]
    def last(pattern,text):
        found=re.findall(pattern,text);return float(found[-1]) if found else None
    return {'peak_dbfs':last(r'Peak level dB:\s*([-+0-9.inf]+)',overall),
            'rms_dbfs':last(r'RMS level dB:\s*([-+0-9.inf]+)',overall),
            'true_peak_dbtp':last(r'Peak:\s*([-+0-9.inf]+) dBFS',stderr),
            'lufs':last(r'I:\s*([-+0-9.inf]+) LUFS',stderr)}

def run_protected(command,runner,*,enabled=False,label='Audio render'):
    """runner must raise on nonzero exit; only explicit limiter ceilings change."""
    if '-c:a' not in command or command[command.index('-c:a')+1].lower()!='aac':
        return runner(command,debug_label=label)
    filters=' '.join(command[i+1] for i, arg in enumerate(command[:-1]) if arg in ('-af','-filter_complex'))
    positive_gain=any(float(g)>0 for g in re.findall(r'volume=([-+0-9.]+)dB',filters))
    if not enabled and not positive_gain:
        return runner(command,debug_label=label)
    output=Path(command[-1])
    if output.exists():raise FileExistsError(str(output))
    logs=output.parent/'.audio-protection';logs.mkdir(exist_ok=True)
    token=uuid.uuid4().hex;attempts=[];current=list(command)
    def quarantine(rejected):
        try:
            os.replace(output,rejected)
        except PermissionError as error:
            # Diagnose the failing move while the lock may still be present.
            # Do not retry, kill a process or change the selected gain.
            from file_diagnostics import locking_processes
            attempts[-1]['quarantine_error']={'winerror':getattr(error,'winerror',None),
                'source':str(output),'destination':str(rejected)}
            try: attempts[-1]['quarantine_locks']=locking_processes([output,rejected])
            except Exception as diagnostic_error:
                attempts[-1]['quarantine_locks']={'error':repr(diagnostic_error)}
            raise
        attempts[-1]['rejected_output']=str(rejected)
    try:
        for attempt in range(3):
            result=runner(list(current),debug_label=f'{label} attempt {attempt}')
            _,stderr=runner([current[0],'-hide_banner','-nostdin','-i',str(output),'-vn',
                '-af','astats=metadata=0:reset=0,ebur128=peak=true','-c:a','pcm_f32le','-f','null','-'],
                debug_label=f'{label} final peak {attempt}')
            measured=metrics(stderr);attempts.append({'command':current,'metrics':measured})
            if not enabled:
                try: require_ceiling(measured)
                except AudioCeilingError:
                    rejected=logs/(token+'-unsafe'+output.suffix)
                    quarantine(rejected)
                    raise
                return result
            peak=measured['peak_dbfs'];truepeak=measured['true_peak_dbtp']
            if peak is not None and truepeak is not None and peak<=-1 and truepeak<=-1:return result
            rejected=logs/(token+f'-attempt-{attempt}'+output.suffix)
            quarantine(rejected)
            if peak is None or truepeak is None or attempt==2:
                raise RuntimeError('Limiter koruma hedefine ulaşılamadı; kodlama sonrası peak sınırı aşıyor. Ölçümler iş günlüğünde.')
            worst=max(peak,truepeak)
            if not math.isfinite(worst):raise RuntimeError('Final AAC peak is not finite')
            factor=10**(-(worst+1+.25)/20);changed=False;next_command=list(current)
            for option in ('-af','-filter_complex'):
                if option not in next_command:continue
                i=next_command.index(option)+1
                def ceiling(match):
                    nonlocal changed
                    changed=True
                    return 'alimiter=limit='+format(max(.0625,float(match.group(1))*factor),'.12f')
                next_command[i]=re.sub(r'alimiter=limit=([0-9.]+)',ceiling,next_command[i])
            if not changed:raise RuntimeError('AAC protection requires an explicit limiter filter')
            current=next_command
    finally:
        (logs/(token+'.json')).write_text(json.dumps({'target_sample_peak_dbfs':-1 if enabled else 0,
            'target_true_peak_dbtp':-1 if enabled else 0,'limiter_selected':enabled,
            'attempts':attempts,'output':str(output)},indent=2),encoding='utf-8')
