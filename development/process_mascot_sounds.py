"""Make the cat's sounds quieter and even, less like a raw microphone take.

    python development/process_mascot_sounds.py SOURCE_DIR

SOURCE_DIR holds the original downloads (kept outside the repository, in the
delivery evidence folder kanitlar/kedi_maskotu_20261218/kaynak):
  cat_mewfood.wav, cat_mewpurr.wav, cat_mewpurr2.wav, cat_softmew.wav,
  cat_purractive_loop.wav, cat_purrsleepy_loop.wav (Kerzoven, CC0)
  790281__dudeawesome__original.flac (DudeAwesome, CC BY 4.0)

Owner's request (18 Dec 2026): the sounds were too loud and too obviously a
microphone recording; make them quieter and more uniform. Every sound goes
through the same chain:
  1. noise reduction (afftdn) - room hiss and handling noise
  2. high-pass and low-pass - rumble below, harsh mic air above
  3. compressor - loud and soft parts closer together (more even)
  4. loudness normalisation to a quiet target, peaks well below full scale
  5. short fades - no clicks at the start or the end
Output: 44.1 kHz mono 16-bit WAV, written over assets/shared/mascot/sounds.
"""
import subprocess
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R))
from runtime_paths import media_engine  # noqa: E402

OUT = R / 'assets' / 'shared' / 'mascot' / 'sounds'

# (source, start, length or None, output, high-pass Hz, low-pass Hz, loudness LUFS)
JOBS = [
    ('cat_mewfood.wav', None, None, 'cat-mewfood.wav', 220, 6500, -32),
    ('cat_mewpurr.wav', None, None, 'cat-mewpurr.wav', 220, 6500, -32),
    ('cat_mewpurr2.wav', None, None, 'cat-mewpurr2.wav', 220, 6500, -32),
    ('cat_softmew.wav', None, None, 'cat-softmew.wav', 220, 6500, -32),
    ('cat_purractive_loop.wav', None, None, 'purr/cat-purractive-loop.wav', 45, 3500, -36),
    ('cat_purrsleepy_loop.wav', None, None, 'purr/cat-purrsleepy-loop.wav', 45, 3500, -36),
    ('790281__dudeawesome__original.flac', 18, 6, 'snore/snore-1.wav', 45, 3000, -38),
    ('790281__dudeawesome__original.flac', 27, 6, 'snore/snore-2.wav', 45, 3000, -38),
    ('790281__dudeawesome__original.flac', 38, 6, 'snore/snore-3.wav', 45, 3000, -38),
]


def duration(path):
    out = subprocess.run([media_engine('ffprobe'), '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'csv=p=0', str(path)], capture_output=True, text=True).stdout
    return float(out.strip())


def process(src, start, length, out, hp, lp, lufs):
    n = length or duration(src)
    chain = ','.join([
        'aformat=channel_layouts=mono',
        'afftdn=nf=-30:nr=12',
        f'highpass=f={hp}:poles=2',
        f'lowpass=f={lp}:poles=2',
        'acompressor=threshold=-28dB:ratio=4:attack=8:release=120:makeup=2',
        f'loudnorm=I={lufs}:TP=-9:LRA=5',
        'alimiter=limit=0.2:level=disabled:attack=5:release=60',   # peaks at most -14 dBFS
        'afade=t=in:d=0.08',
        f'afade=t=out:st={max(0.0, n - 0.25):.2f}:d=0.25',
    ])
    cmd = [media_engine('ffmpeg'), '-v', 'error', '-y']
    if start is not None:
        cmd += ['-ss', str(start), '-t', str(length)]
    cmd += ['-i', str(src), '-af', chain, '-ar', '44100', '-ac', '1', '-c:a', 'pcm_s16le', str(out)]
    subprocess.run(cmd, check=True)


def main():
    source = Path(sys.argv[1])
    for src, start, length, out, hp, lp, lufs in JOBS:
        target = OUT / out
        target.parent.mkdir(parents=True, exist_ok=True)
        process(source / src, start, length, target, hp, lp, lufs)
        print('written', out)


if __name__ == '__main__':
    main()
