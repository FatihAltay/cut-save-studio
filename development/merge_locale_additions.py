"""Merge development/locale_additions_free_edition.py into locales/*.json.

Existing translations are never overwritten; placeholders ({0}, {1}) must
match the Turkish source or the entry is rejected.
"""
import json, re, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from development.locale_additions_free_edition import LANGS, T

PLACEHOLDER = re.compile(r'\{\d+\}')
added = {code: 0 for code in LANGS}
for code_index, code in enumerate(LANGS):
    path = R / 'locales' / f'{code}.json'
    catalog = json.loads(path.read_text(encoding='utf-8'))
    for source, values in T.items():
        value = values[code_index]
        if sorted(PLACEHOLDER.findall(value)) != sorted(PLACEHOLDER.findall(source)):
            raise SystemExit(f'placeholder mismatch {code}: {source!r} -> {value!r}')
        if source not in catalog:
            catalog[source] = value; added[code] += 1
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps(added))
