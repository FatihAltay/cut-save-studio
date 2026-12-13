"""Free, offline subtitle translation (Argos Translate models + CTranslate2).

YouTube's own auto-translated captions are rate-limited (HTTP 429), so the app
downloads captions in the video's own language and translates them on this
computer. Models are the open Argos Translate packages (OPUS-MT based, free),
one per language pair through English; a pair is downloaded once (~50-100 MB)
into the user's cache and then works offline. Text never leaves the computer.

Languages Argos cannot handle use a second free engine: Meta's M2M-100
(418M, MIT licence, 100 languages translated directly into each other), as a
CTranslate2 int8 model pinned to one Hugging Face commit and verified against
the SHA-256 / git hashes listed below (~490 MB, downloaded once).

A third engine, Google's MADLAD-400 3B, was tried and removed (2026-12-12):
on real speech it produced fluent but wrong sentences for small languages
(about half of English -> Tatar lines), also through Turkish, Russian,
Kazakh or Bashkir as an intermediate language. Languages neither engine
covers are reported as untranslatable instead of being translated wrongly.

The Argos index publishes no checksums: packages come over HTTPS from
argos-net.com and their SHA-256 is recorded on first download, so a later
change of a cached model is detected (trust on first use).
"""
import hashlib
import io
import json
import os
import re
import shutil
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

INDEX = 'https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json'
TRUSTED_HOST = 'https://argos-net.com/'
INDEX_MAX_AGE = 7 * 24 * 3600
MAX_MODEL_BYTES = 400 * 1024 * 1024
USER_AGENT = 'CutSaveStudio-Translate'

# YouTube / BCP-47 caption codes -> Argos codes
ALIASES = {'pt-BR': 'pb', 'pt-PT': 'pt', 'zh-Hans': 'zh', 'zh-CN': 'zh', 'zh-Hant': 'zt', 'zh-TW': 'zt',
           'iw': 'he', 'fil': 'tl', 'no': 'nb', 'in': 'id'}

# M2M-100 418M (MIT), CTranslate2 int8, pinned commit of JustFrederik/m2m_100_418m_ct2_int8
M2M_REPO = 'JustFrederik/m2m_100_418m_ct2_int8'
M2M_COMMIT = '1aeed44db4dd61a486bba44acf54c76507082a2c'
M2M_FILES = {  # file: ('sha256', hex) for LFS files, ('git', blob sha1) for small ones
    'model.bin': ('sha256', '6c8ef4e814a02d5947ab80710f93f3d4e776bf4b668ab3bb7996ff050b69d111'),
    'spm.128k.model': ('sha256', 'd8f7c76ed2a5e0822be39f0a4f95a55eb19c78f4593ce609e2edbc2aea4d380a'),
    'shared_vocabulary.txt': ('git', '82313acd71829d2084159679a4429a72d445d6a8'),
    'config.json': ('git', 'd9c1203009908d42a3f92da93e2dd035084dd18c'),
}
M2M_LANGS = set('''af am ar ast az ba be bg bn br bs ca ceb cs cy da de el en es et fa ff fi fr fy ga gd gl gu ha he hi
hr ht hu hy id ig ilo is it ja jv ka kk km kn ko lb lg ln lo lt lv mg mk ml mn mr ms my ne nl no ns oc or pa pl ps pt
ro ru sd si sk sl so sq sr ss su sv sw ta th tl tn tr uk ur uz vi wo xh yi yo zh zu'''.split())
M2M_ALIASES = {'pb': 'pt', 'zt': 'zh', 'nb': 'no', 'fil': 'tl', 'iw': 'he', 'jw': 'jv'}


_lock = threading.RLock()
_translators = {}


def folder():
    if os.environ.get('SCS_COMPONENT_DIR'):
        return Path(os.environ['SCS_COMPONENT_DIR']) / 'translate'
    from platform_compat import user_directory
    return user_directory('cache') / 'components' / 'translate'


def code(value):
    value = str(value or '').strip()
    value = re.sub(r'-orig$', '', value)
    if value in ALIASES:
        return ALIASES[value]
    return value.split('-')[0].lower()


def _get(url, limit):
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler())
    with opener.open(request, timeout=60) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError('translate_download_too_large')
    return data


def index(refresh=False):
    root = folder(); root.mkdir(parents=True, exist_ok=True)
    cached = root / 'index.json'
    if not refresh and cached.is_file() and time.time() - cached.stat().st_mtime < INDEX_MAX_AGE:
        return json.loads(cached.read_text(encoding='utf-8'))
    try:
        data = json.loads(_get(INDEX, 5_000_000))
    except Exception:
        if cached.is_file():
            return json.loads(cached.read_text(encoding='utf-8'))
        raise
    cached.write_text(json.dumps(data), encoding='utf-8')
    return data


def m2m_code(value):
    value = code(value)
    value = M2M_ALIASES.get(value, value)
    return value if value in M2M_LANGS else None


def route(source, target, packages=None):
    """Model steps: Argos (from, to) pairs, direct or through English, else one
    ('m2m', from, to) step with M2M-100; None when neither engine has the pair."""
    source, target = code(source), code(target)
    if source == target:
        return []
    try:
        pairs = {(p['from_code'], p['to_code']) for p in (packages if packages is not None else index())}
    except Exception:
        pairs = set()
    if (source, target) in pairs:
        return [(source, target)]
    if (source, 'en') in pairs and ('en', target) in pairs:
        return [(source, 'en'), ('en', target)]
    a, b = m2m_code(source), m2m_code(target)
    if a and b and a != b:
        return [('m2m', a, b)]
    return None


def languages(packages=None):
    """Codes the app can translate into or out of (Argos through English, plus M2M-100)."""
    packages = packages if packages is not None else index()
    return sorted({p['to_code'] for p in packages} | {p['from_code'] for p in packages} | M2M_LANGS)


def _verify(path, kind, expected):
    """SHA-256 (LFS files) or git blob SHA-1 (small files), read in chunks: large model files are not read into memory at once."""
    path = Path(path)
    digest = hashlib.sha256() if kind == 'sha256' else hashlib.sha1(b'blob %d\0' % path.stat().st_size)
    with path.open('rb') as handle:
        while chunk := handle.read(8 * 1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest() == expected


def m2m_dir(progress=None):
    """Directory of the verified M2M-100 model, downloading it once (~490 MB)."""
    return _pinned_dir('m2m100_418m', M2M_REPO, M2M_COMMIT, M2M_FILES, 'M2M-100, ~490 MB', progress)


def _pinned_dir(dirname, repo, commit, files, label, progress=None):
    target = folder() / dirname
    with _lock:
        if all((target / f).is_file() for f in files) and (target / '.verified').is_file():
            return target
        if progress:
            progress(label)
        target.mkdir(parents=True, exist_ok=True)
        for name, (kind, expected) in files.items():
            path = target / name
            if path.is_file() and _verify(path, kind, expected):
                continue
            url = f'https://huggingface.co/{repo}/resolve/{commit}/{name}'
            request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
            opener = urllib.request.build_opener(urllib.request.ProxyHandler())
            partial = path.with_name(name + '.part')
            with opener.open(request, timeout=120) as response, partial.open('wb') as out:
                while chunk := response.read(4 * 1024 * 1024):
                    out.write(chunk)
            if not _verify(partial, kind, expected):
                partial.unlink(missing_ok=True)
                raise ValueError('translate_model_checksum_mismatch')
            os.replace(partial, path)
        (target / '.verified').write_text(commit, encoding='utf-8')
        return target


def _m2m_step(texts, source, target, progress=None, batch=24):
    import ctranslate2, sentencepiece
    path = m2m_dir(progress)
    key = str(path)
    with _lock:
        if key not in _translators:
            _translators[key] = (ctranslate2.Translator(str(path), device='cpu', compute_type='int8', inter_threads=1,
                                                        intra_threads=max(1, (os.cpu_count() or 2) - 1)),
                                 sentencepiece.SentencePieceProcessor(model_file=str(path / 'spm.128k.model')))
        translator, spm = _translators[key]
    out = []
    for i in range(0, len(texts), batch):
        chunk = [[f'__{source}__'] + spm.encode(t.replace('\n', ' '), out_type=str) + ['</s>'] for t in texts[i:i + batch]]
        # Guard against the looping output small multilingual models sometimes produce.
        limit = min(256, 3 * max(len(c) for c in chunk) + 10)
        results = translator.translate_batch(chunk, target_prefix=[[f'__{target}__']] * len(chunk), beam_size=4,
                                             max_batch_size=batch, max_decoding_length=limit,
                                             repetition_penalty=1.3, no_repeat_ngram_size=3)
        for source_text, r in zip(texts[i:i + batch], results):
            text = spm.decode([t for t in r.hypotheses[0] if not (t.startswith('__') and t.endswith('__'))])
            # Runaway output (far longer than the source) is a known failure of
            # small multilingual models: keep the original line instead.
            out.append(source_text if len(text) > 3 * len(source_text) + 20 else text)
    return out


def _manifest():
    path = folder() / 'models.json'
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def _save_manifest(data):
    path = folder() / 'models.json'; temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(data, indent=1), encoding='utf-8'); os.replace(temp, path)


def model_dir(source, target, progress=None):
    """Directory of the installed (source -> target) model, downloading it once."""
    name = f'{source}_{target}'
    root = folder(); target_dir = root / name
    with _lock:
        manifest = _manifest()
        if (target_dir / 'model.bin').is_file() and name in manifest:
            return target_dir
        entry = next((p for p in index() if p['from_code'] == source and p['to_code'] == target), None)
        if not entry:
            raise ValueError('translate_pair_unavailable')
        url = next((l for l in entry.get('links') or [] if str(l).startswith(TRUSTED_HOST)), None)
        if not url:
            raise ValueError('translate_model_link_untrusted')
        if progress:
            progress(f'{source}→{target}, ~100 MB')
        data = _get(url, MAX_MODEL_BYTES)
        digest = hashlib.sha256(data).hexdigest()
        if name in manifest and manifest[name]['sha256'] != digest:
            raise ValueError('translate_model_changed')
        staging = root / (name + '.staging')
        shutil.rmtree(staging, ignore_errors=True); staging.mkdir(parents=True)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for member in archive.namelist():
                resolved = (staging / member).resolve()
                if not resolved.is_relative_to(staging.resolve()):
                    raise ValueError('translate_model_unsafe_archive')
            archive.extractall(staging)
        model_bin = next(staging.rglob('model.bin'), None)
        spm = next(staging.rglob('sentencepiece.model'), None)
        if not model_bin or not spm:
            raise ValueError('translate_model_incomplete')
        shutil.rmtree(target_dir, ignore_errors=True); target_dir.mkdir(parents=True)
        for item in model_bin.parent.iterdir():
            shutil.move(str(item), str(target_dir / item.name))
        shutil.copyfile(spm, target_dir / 'sentencepiece.model')
        shutil.rmtree(staging, ignore_errors=True)
        manifest[name] = {'sha256': digest, 'url': url, 'version': entry.get('package_version'), 'installed_at': time.time()}
        _save_manifest(manifest)
        return target_dir


def _translator(path):
    key = str(path)
    with _lock:
        if key not in _translators:
            import ctranslate2
            import sentencepiece
            _translators[key] = (ctranslate2.Translator(str(path), device='cpu', compute_type='int8', inter_threads=1,
                                                        intra_threads=max(1, (os.cpu_count() or 2) - 1)),
                                 sentencepiece.SentencePieceProcessor(model_file=str(Path(path) / 'sentencepiece.model')))
        return _translators[key]


def _step(texts, path, batch=32):
    translator, spm = _translator(path)
    out = []
    for i in range(0, len(texts), batch):
        chunk = [spm.encode(t.replace('\n', ' '), out_type=str) for t in texts[i:i + batch]]
        results = translator.translate_batch(chunk, beam_size=2, max_batch_size=batch, max_decoding_length=256)
        out += [spm.decode(r.hypotheses[0]) for r in results]
    return out


def translate(texts, source, target, progress=None):
    steps = route(source, target)
    if steps is None:
        raise ValueError('translate_pair_unavailable')
    texts = list(texts)
    for step in steps:
        if step[0] == 'm2m':
            texts = _m2m_step(texts, step[1], step[2], progress)
        else:
            texts = _step(texts, model_dir(step[0], step[1], progress))
    return texts


SENTENCE_END = re.compile(r'[.!?…。！？]["\')\]]*$')
MAX_GAP = 1.2          # seconds of silence that end a sentence
MAX_CHARS = 300        # keep units within what the model translates well
LINE_CHARS = 42        # readable subtitle line length


PUNCTUATED_GAP = 4.0   # punctuated captions: a pause inside a sentence is not its end


def punctuated(cues):
    """Uploaded captions are punctuated; automatic speech captions are not."""
    marked = sum(1 for _, _, text in cues if re.search(r'[.,!?;:…。，！？]', text))
    return bool(cues) and marked / len(cues) >= 0.3


def sentences(cues):
    """Group consecutive cues into sentence units: [(first_index, last_index, text)].

    Automatic captions cut speech at arbitrary points ("the rabbit walks" /
    "out of his burrow"). Translating such fragments one by one loses the word
    sense; the model needs the whole sentence. Without punctuation a pause is
    the only boundary; with punctuation a pause mid-sentence ("So in college,"
    ... "I was a government major") must not split it.
    """
    gap = PUNCTUATED_GAP if punctuated(cues) else MAX_GAP
    units, start, buffer = [], 0, []
    for i, (s, e, text) in enumerate(cues):
        if buffer and (s - cues[i - 1][1] > gap or len(' '.join(buffer)) + len(text) > MAX_CHARS):
            units.append((start, i - 1, ' '.join(buffer))); start, buffer = i, []
        buffer.append(' '.join(text.split()))
        if SENTENCE_END.search(text.strip()) and len(' '.join(buffer)) > MAX_CHARS // 2:
            units.append((start, i, ' '.join(buffer))); start, buffer = i + 1, []
    if buffer:
        units.append((start, len(cues) - 1, ' '.join(buffer)))
    return units


def wrap(text, width=LINE_CHARS):
    lines, line = [], ''
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(line); line = word
        else:
            line = (line + ' ' + word).strip()
    if line:
        lines.append(line)
    return lines


SPLIT = re.compile(r'(?<=[.!?…。！？])["\')\]]*\s+')
BLOCK_CHARS = 2 * LINE_CHARS   # at most two lines on screen


def _time_at(cues, offsets, position):
    """Time of a character position inside the joined text of ``cues``."""
    for (s, e, _), (a, b) in zip(cues, offsets):
        if position <= b:
            return s + (e - s) * max(0.0, min(1.0, (position - a) / max(1, b - a)))
    return cues[-1][1]


def blocks(text, start, end):
    """Readable cues (<= 2 x 42 chars) for one translated sentence over [start, end]."""
    # Balanced blocks: filling two lines at a time left a lone word for a
    # fraction of a second at the end ("geliyordu." for 0.4 s).
    def split(words, count):
        words, chunks = list(words), []
        while count > 1 and words:
            aim = len(' '.join(words)) / count; part = []
            while words and (not part or len(' '.join(part + [words[0]])) <= min(aim + 6, BLOCK_CHARS)):
                part.append(words.pop(0))
            chunks.append(wrap(' '.join(part))); count -= 1
        chunks.append(wrap(' '.join(words)))
        return [c for c in chunks if c]
    words = text.split()
    count = max(1, -(-len(' '.join(words)) // BLOCK_CHARS))
    # 84 characters do not always wrap into two 42-character lines (word
    # boundaries): add a block until every block fits on two lines.
    for extra in range(len(words) + 1):
        lined = split(words, count + extra)
        if all(len(lines) <= 2 for lines in lined):
            break
    chunks = ['\n'.join(lines) for lines in lined] or ['']
    total = sum(len(c) for c in chunks) or 1; out = []; t = start
    for n, chunk in enumerate(chunks):
        u = end if n == len(chunks) - 1 else t + (end - start) * len(chunk) / total
        out.append((t, u, chunk)); t = u
    return out


def distribute(text, cues):
    """Backwards-compatible: one translated text over the time span of ``cues``."""
    return blocks(text, cues[0][0], cues[-1][1])


def translate_cues(cues, source, target, progress=None):
    """Context-aware translation of caption cues.

    Cues are joined into speech runs (pauses and length limits), each run is
    split into real sentences, and every sentence is translated as a whole, so
    the model chooses word senses from the full sentence instead of from the
    arbitrary fragments automatic captions are cut into. Timing comes from the
    character position of each sentence inside the original cues.
    """
    plan = []   # (sentence, start_time, end_time)
    for first, last, _ in sentences(cues):
        part = cues[first:last + 1]
        texts = [' '.join(t.split()) for _, _, t in part]
        offsets, position = [], 0
        for t in texts:
            offsets.append((position, position + len(t))); position += len(t) + 1
        joined = ' '.join(texts); cursor = 0
        # Sound tags ([Music], [Applause], ♪) are not speech. Blank them out
        # (same length, so positions stay valid) before finding sentences: a
        # tag between sentences becomes its own cue, one inside a sentence is
        # dropped so it neither splits the sentence nor leaks into the text.
        tag_spans = [(m.start(), m.end(), m.group().strip()) for m in TAG.finditer(joined)]
        blank = TAG.sub(lambda m: ' ' * len(m.group()), joined)
        spans = []
        for sentence in [x for x in SPLIT.split(blank) if x.strip()]:
            begin = blank.find(sentence, cursor); cursor = begin + len(sentence)
            lead = len(sentence) - len(sentence.lstrip()); trail = len(sentence) - len(sentence.rstrip())
            spans.append((begin + lead, cursor - trail))
        for begin, finish in spans:
            plan.append((' '.join(blank[begin:finish].split()), _time_at(part, offsets, begin), _time_at(part, offsets, finish), False))
        for begin, finish, tag in tag_spans:
            if not any(b < begin < f for b, f in spans):
                plan.append((tag, _time_at(part, offsets, begin), _time_at(part, offsets, finish), True))
    plan.sort(key=lambda item: item[1])
    speech = [p for p in plan if not p[3]]
    translated = iter(translate([p[0] for p in speech], source, target, progress))
    tags = sorted({p[0] for p in plan if p[3]})
    tag_text = dict(zip(tags, translate_tags(tags, source, target, progress)))
    out = []
    for text, start, end, is_tag in plan:
        text = tag_text[text] if is_tag else next(translated)
        if end - start < 0.3:
            end = start + 0.3
        out += blocks(text, start, end)
    return out


TAG = re.compile(r'(\[[^\[\]]{1,40}\]|♪+)')


def translate_tags(tags, source, target, progress=None):
    """'[Music]' -> '[Musik]': the words inside the brackets, translated on their own."""
    words = [t[1:-1].strip() for t in tags if t.startswith('[')]
    try:
        done = iter(translate(words, source, target, progress)) if words else iter(())
    except Exception:
        done = iter(words)
    out = []
    for t in tags:
        if t.startswith('['):
            word = next(done).strip().strip('[]().').strip() or t[1:-1]
            out.append(f'[{word}]')
        else:
            out.append(t)
    return out

def auto_subtitles(fetch_original, original, wanted, progress=None):
    """Caption cue sets for ``wanted`` languages from ONE download in ``original``.

    ``fetch_original()`` returns the cues of the video's own automatic captions.
    Returns ({lang: cues}, {lang: error_code}).
    """
    cues = fetch_original()
    results, failed = {}, {}
    for lang in wanted:
        try:
            results[lang] = cues if code(lang) == code(original) else translate_cues(cues, original, lang, progress)
        except Exception as exc:
            failed[lang] = str(exc) if str(exc).startswith('translate_') else type(exc).__name__
    return results, failed
