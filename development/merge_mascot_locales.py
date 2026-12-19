"""Merge the cat mascot strings into locales/*.json and locales/turkic/*.json.

Existing translations are never overwritten. Every catalog must get all
strings, the credit text must stay verbatim and balloon strings must stay
short enough for the thought balloon (22 characters).
"""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from development.locale_additions_mascot import BALLOONS, CREDIT, MEOW_CREDIT, SOURCES, T, TURKIC

LIMIT = 22
problems = []
for code, values in T.items():
    if len(values) != len(SOURCES):
        problems.append(f'{code}: {len(values)} values for {len(SOURCES)} sources')
        continue
    entries = dict(zip(SOURCES, values))
    for source in BALLOONS:
        if len(entries[source]) > LIMIT:
            problems.append(f'{code}: balloon too long {entries[source]!r}')
    if CREDIT not in entries[SOURCES[20]] or MEOW_CREDIT not in entries[SOURCES[22]] or MEOW_CREDIT not in entries[SOURCES[26]] or not all(v.strip() for v in values):
        problems.append(f'{code}: credit or empty value')
if problems:
    raise SystemExit('\n'.join(problems))

added = {}
for code, values in T.items():
    path = R / 'locales' / ('turkic' if code in TURKIC else '') / f'{code}.json'
    text = path.read_text(encoding='utf-8')
    catalog = json.loads(text)
    second = text.splitlines()[1]
    indent = len(second) - len(second.lstrip(' '))  # keep each catalog's own layout
    count = 0
    for source, value in zip(SOURCES, values):
        if source not in catalog:
            catalog[source] = value; count += 1
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=indent) + '\n', encoding='utf-8')
    added[f'{path.parent.name}/{code}'] = count
missing = {p.stem for p in (R / 'locales').glob('*.json')} | {p.stem for p in (R / 'locales' / 'turkic').glob('*.json')}
print(json.dumps(added), 'not covered:', sorted(missing - set(T)))
