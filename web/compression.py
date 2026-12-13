"""Bounded web encoding with observable progress and validated output limits."""
import math
import json
import re
import subprocess
import threading
import time
import uuid
from pathlib import Path
from edit_engine import EditRenderer, RenderCancelled
from ffmpeg_compat import log_encoder_failure
from web.output_policy import VIDEO_OUTPUT_BYTES, validate_output

OVERHEAD = 0.02
MIN_RATE, MAX_RATE = 100, 20000
CANCEL_GRACE_SECONDS = 5

def budget(duration, audio_kbps, *, target_mb=None, video_kbps=None):
    if not math.isfinite(duration) or not 0 < duration: raise ValueError('compression_duration')
    if audio_kbps not in (0, 48, 96, 128, 192, 256, 320): raise ValueError('compression_audio')
    if (target_mb is None) == (video_kbps is None): raise ValueError('compression_method')
    if target_mb is not None:
        if not math.isfinite(target_mb) or not 0 < target_mb <= 256: raise ValueError('compression_target')
        video_kbps = math.floor(target_mb * 8_000 / duration / (1 + OVERHEAD) - audio_kbps)
    if not math.isfinite(video_kbps) or not MIN_RATE <= video_kbps <= MAX_RATE: raise ValueError('compression_budget')
    return {'video_kbps': int(video_kbps), 'audio_kbps': audio_kbps,
            'estimated_mb': (video_kbps + audio_kbps) * duration * (1 + OVERHEAD) / 8000,
            'target_mb': target_mb, 'overhead_fraction': OVERHEAD, 'duration': duration}


class WebRenderer(EditRenderer):
    two_pass = False
    layer_duration_limit = None
    local_capacity_checks = False
    capacity_check = None
    workspace_folder = None
    output_limit_bytes = VIDEO_OUTPUT_BYTES

    def __init__(self):
        super().__init__()
        self.activity_lock = threading.Lock()
        self.progress_generation = 0
        self.progress_paths = []
        self.output_paths = set()
        self.cancel_escalation_started = threading.Event()

    def cancel(self):
        super().cancel()
        with self.lock: process = self.process
        if process is None or process.poll() is not None or self.cancel_escalation_started.is_set(): return
        self.cancel_escalation_started.set()
        def stop_owned_process():
            try:
                process.wait(timeout=CANCEL_GRACE_SECONDS)
            except subprocess.TimeoutExpired:
                try:
                    process.kill()
                    process.wait(timeout=CANCEL_GRACE_SECONDS)
                except (OSError, subprocess.TimeoutExpired):
                    import logging
                    logging.getLogger(__name__).error('Owned media process did not settle after cancellation')
        threading.Thread(target=stop_owned_process, name='web-media-cancel', daemon=True).start()

    def mark_progress(self):
        with self.activity_lock: self.progress_generation += 1

    def activity(self):
        with self.activity_lock:
            generation = self.progress_generation
            paths = tuple(self.progress_paths)
            outputs = tuple(self.output_paths)
        samples = []
        for path in paths:
            try:
                with path.open('rb') as stream:
                    stream.seek(max(0, path.stat().st_size-4096))
                    data = stream.read().decode(errors='replace')
                frames = re.findall(r'^frame=(\d+)\s*$', data, re.M)
                times = re.findall(r'^out_time_us=(\d+)\s*$', data, re.M)
                samples.append((str(path), frames[-1] if frames else None, times[-1] if times else None))
            except FileNotFoundError: pass
        for path in outputs:
            try: samples.append((str(path), path.stat().st_size))
            except FileNotFoundError: pass
        return generation, tuple(sorted(samples, key=lambda row: row[0]))

    def check_output_limits(self):
        with self.activity_lock: paths = tuple(self.output_paths)
        if self.workspace_folder is not None:
            # yt-dlp files (including .part) do not pass through _start(ffmpeg).
            paths += tuple(p for pattern in ('download.*','audio.*')
                           for p in Path(self.workspace_folder).glob(pattern)
                           if p.suffix not in ('.log','.json'))
        for path in paths:
            try: validate_output(path, self.output_limit_bytes)
            except FileNotFoundError: pass

    def _activity_command(self, command, *, consumes_progress=False):
        command = list(command)
        self.mark_progress()  # A real process/phase transition, not a timer tick.
        if self.workspace_folder is None: return command, None
        folder = Path(self.workspace_folder)
        if Path(command[0]).stem.lower() != 'ffmpeg': return command, None
        # Only externally downloadable output candidates, never source-side
        # photo caches or null sinks, are charged against the 1 GB video limit.
        destination = Path(command[-1])
        if destination.parent == folder and command[-1] not in ('-', 'pipe:1'):
            with self.activity_lock: self.output_paths.add(destination)
        progress = None
        if '-progress' not in command or not consumes_progress:
            progress = folder / ('.scs-progress-'+uuid.uuid4().hex+'.log')
            if '-progress' in command: command[command.index('-progress')+1] = str(progress)
            else: command[1:1] = ['-progress', str(progress)]
            with self.activity_lock: self.progress_paths.append(progress)
        return command, progress

    def render(self, plan, folder, name='edit', progress=lambda value: None, **kwargs):
        plan.validate()
        if self.workspace_folder is None: self.workspace_folder = Path(folder)
        last = [None]
        def advanced(value):
            if value != last[0]: self.mark_progress(); last[0] = value
            progress(value)
        result = super().render(plan, folder, name, advanced, **kwargs)
        validate_output(result['path'], self.output_limit_bytes)
        return result

    def probe_with_progress(self, path):
        # FFprobe's count_frames mode is silent until completion. A full video
        # decode exposes frame/time progress without relaxing frame validation.
        from edit_engine import probe, capture
        from runtime_paths import media_engine
        data = probe(path, self, count_frames=False)
        command = [media_engine('ffmpeg'), '-v', 'error', '-nostdin', '-xerror', '-i', str(path),
                   '-map','0:v:0','-an','-fps_mode','passthrough','-f','null','-']
        result = capture(command, self)
        if self.cancelled.is_set(): raise RenderCancelled()
        if result.returncode: raise ValueError('output_frame_decode_failed')
        with self.activity_lock: progress = self.progress_paths[-1] if self.progress_paths else None
        if progress is None: raise ValueError('output_frame_progress_missing')
        with progress.open('rb') as stream:
            stream.seek(max(0, progress.stat().st_size-4096))
            text = stream.read().decode(errors='replace')
        counts = re.findall(r'^frame=(\d+)\s*$', text, re.M)
        if not counts or 'progress=end' not in text: raise ValueError('output_frame_progress_incomplete')
        video = next(s for s in data['streams'] if s['codec_type']=='video')
        video['nb_read_frames'] = counts[-1]
        return data

    def _start(self, command, **kwargs):
        if self.capacity_check: self.capacity_check()
        if self.two_pass and '-c:v' in command and command[command.index('-c:v')+1] == 'libx264' and '-progress' in command:
            destination = Path(command[-1]); log = destination.parent / (destination.name + '.pass')
            first = list(command); first[first.index('-n')] = '-y'
            first[-3:] = ['-f', 'null', '-']; first[-3:-3] = ['-pass', '1', '-passlogfile', str(log)]
            first, _ = self._activity_command(first, consumes_progress=False)
            with (destination.parent/(destination.name+'.pass1.stderr.log')).open('wb') as err:
                p = super()._start(first, stdout=subprocess.DEVNULL, stderr=err); code = p.wait()
            (destination.parent/(destination.name+'.pass1.json')).write_text(json.dumps({'command':first,'exit':code}),encoding='utf-8')
            if self.cancelled.is_set(): raise RenderCancelled()
            if code:
                log_encoder_failure(destination.parent/(destination.name+'.pass1.stderr.log'),code)
                raise RuntimeError('First encoding pass failed')
            command = list(command); command[-3:-3] = ['-pass', '2', '-passlogfile', str(log)]
        if self.capacity_check: self.capacity_check()
        command, _ = self._activity_command(command, consumes_progress='-progress' in command and kwargs.get('stdout') == subprocess.PIPE)
        return super()._start(command, **kwargs)
