"""Bounded real-media thumbnails and audio envelopes; no synthetic waveform."""
import array, math, subprocess, threading
from platform_compat import CREATE_NO_WINDOW
from process_guard import adopt
from runtime_paths import media_engine

def clip_assets(source,index,clip,cancel,processes,lock):
    thumb=index.image(clip.start_frame,preview=True);thumb.thumbnail((80,40))
    if not source.has_audio:return thumb,()
    start=source.boundary(clip.start_frame);duration=source.boundary(clip.end_frame)-start
    return thumb,audio_envelope(source.path,start,duration,cancel,processes,lock)

def audio_envelope(path,start,duration,cancel,processes,lock):
    # Stream real PCM peaks; retain high frequency sound rather than low-pass at 500 Hz.
    cmd=[media_engine('ffmpeg'),'-v','error','-nostdin','-ss',str(start),'-i',path,'-t',str(duration),'-vn','-ac','1','-ar','48000','-f','f32le','-']
    p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=CREATE_NO_WINDOW);adopt(p)
    with lock:processes.add(p)
    peaks=[0.]*128;sample=0;expected=max(1,int(duration*48000))
    try:
        while True:
            if cancel.is_set():p.terminate();break
            block=p.stdout.read(4096)
            if not block:break
            values=array.array('f');values.frombytes(block[:len(block)//4*4])
            for value in values:
                bucket=min(127,sample*128//expected);peaks[bucket]=max(peaks[bucket],abs(value));sample+=1
        code=p.wait()
        if code and not cancel.is_set():raise RuntimeError('Waveform decode failed')
        return tuple(peaks)
    finally:
        if p.poll() is None:p.kill();p.wait()
        p.stdout.close()
        with lock:processes.discard(p)
