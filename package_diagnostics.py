"""Fixed offline package acceptance probe; no arbitrary script/command input."""
import hashlib
import json
from pathlib import Path
import subprocess


def run(folder):
    root = Path(folder).resolve()
    root.mkdir(parents=True, exist_ok=False)
    from runtime_paths import media_engine
    from edit_engine import EditRenderer, probe
    from edit_models import EditPlan, EditClip, EditOutput
    from web.media import inspect, exact_source
    ff = media_engine('ffmpeg')
    source = root / 'Türkçe örnek [1].mkv'
    # Deterministic generated test material only, never user media.
    p = subprocess.run([ff, '-v', 'error', '-nostdin', '-n', '-f', 'lavfi', '-i',
                        'testsrc2=size=320x180:rate=30000/1001:duration=3',
                        '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000:duration=3',
                        '-c:v', 'ffv1', '-c:a', 'pcm_s16le', '-shortest', str(source)], capture_output=True)
    (root / 'fixture.stderr').write_bytes(p.stderr)
    p.check_returncode()
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    owner = EditRenderer()
    indexed = exact_source(source, owner, inspect(source, owner))
    groups = [(EditClip(indexed.id, 30, 45), EditClip(indexed.id, 0, 15)),
              (EditClip(indexed.id, 60, 75),)]
    rows = []
    for i, clips in enumerate(groups):
        result = owner.render(EditPlan((indexed,), clips, EditOutput()), root, f'output-{i+1}')
        meta = probe(Path(result['path']), owner, count_frames=True)
        video = next(s for s in meta['streams'] if s['codec_type'] == 'video')
        expected = sum(c.end_frame-c.start_frame for c in clips)
        assert int(video['nb_read_frames']) == expected
        assert video['codec_name'] == 'h264'
        assert any(s['codec_type'] == 'audio' for s in meta['streams'])
        p = subprocess.run([ff, '-v', 'error', '-xerror', '-i', result['path'], '-f', 'null', '-'], capture_output=True)
        (root / f'decode-{i}.stderr').write_bytes(p.stderr)
        p.check_returncode()
        rows.append(dict(status='PASS', frames=expected, decode_exit=p.returncode, output=Path(result['path']).name))
    assert hashlib.sha256(source.read_bytes()).hexdigest() == before
    (root / 'results.json').write_text(json.dumps(dict(test='frozen offline three cuts to two files', outputs=rows, source_unchanged=True), indent=2))
