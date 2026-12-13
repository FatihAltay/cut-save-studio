"""Duration probing shared by both presentations; ADTS estimates are not clocks."""
import json
import os
import subprocess
from runtime_paths import media_engine

def source_duration(path):
    flags = 0x08000000 if os.name == 'nt' else 0
    base = [media_engine('ffprobe'), '-v', 'error']
    def read(args):
        return json.loads(subprocess.check_output(base + args + ['-of', 'json', str(path)],
            creationflags=flags, timeout=300))
    info = read(['-show_entries', 'format=format_name,duration'])['format']
    if info.get('format_name') == 'aac':
        # Raw ADTS has no reliable overall-duration header. Count actual decoded
        # samples, including encoder padding, rather than extrapolating bitrate.
        data = read(['-select_streams', 'a:0', '-show_frames', '-show_streams',
                     '-show_entries', 'frame=nb_samples:stream=sample_rate'])
        return sum(int(f['nb_samples']) for f in data['frames']) / int(data['streams'][0]['sample_rate'])
    return float(info['duration'])
