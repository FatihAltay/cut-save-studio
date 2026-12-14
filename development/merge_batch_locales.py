"""Merge the batch conversion strings into locales/*.json and locales/turkic/*.json.

Existing translations are never overwritten; placeholders must match the
Turkish source or the merge stops without writing that catalog.
"""
import json, re, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from development.locale_additions_batch import LANGS, T
from development.locale_additions_batch_turkic import SOURCES as S1, T as T1
from development.locale_additions_batch2_turkic import SOURCES as S2, T as T2
SOURCES = S1 + S2
TURKIC = {code: tuple(T1[code]) + tuple(T2[code]) for code in T1}

PLACEHOLDER = re.compile(r'\{\d+\}')
jobs = [(R / 'locales' / f'{code}.json', {s: v[i] for s, v in T.items()}) for i, code in enumerate(LANGS)]
jobs += [(R / 'locales' / 'turkic' / f'{code}.json', dict(zip(SOURCES, values))) for code, values in TURKIC.items()]
added = {}
for path, entries in jobs:
    text = path.read_text(encoding='utf-8')
    catalog = json.loads(text)
    second = text.splitlines()[1]
    indent = len(second) - len(second.lstrip(' '))  # keep each catalog's own layout
    for source, value in entries.items():
        if not value or sorted(PLACEHOLDER.findall(value)) != sorted(PLACEHOLDER.findall(source)):
            raise SystemExit(f'placeholder/empty mismatch {path.name}: {source!r} -> {value!r}')
    count = 0
    for source, value in entries.items():
        if source not in catalog:
            catalog[source] = value; count += 1
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=indent) + '\n', encoding='utf-8')
    added[path.parent.name + '/' + path.stem] = count
print(json.dumps(added))
