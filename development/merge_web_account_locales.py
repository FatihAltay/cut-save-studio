"""Merge the desktop account / web panel strings into locales/*.json.

Existing translations are never overwritten. Every catalog must get all
strings, keep each {n} placeholder of the source, and have no empty value.
"""
import json, re, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from development.locale_additions_web_account import SOURCES, T

problems = []
english = json.loads((R / 'locales' / 'en.json').read_text(encoding='utf-8'))
problems += [f'not in en.json: {s!r}' for s in SOURCES if s not in english]
for code, values in T.items():
    if len(values) != len(SOURCES):
        problems.append(f'{code}: {len(values)} values for {len(SOURCES)} sources')
        continue
    for source, value in zip(SOURCES, values):
        if not value.strip():
            problems.append(f'{code}: empty value for {source!r}')
        if sorted(re.findall(r'\{\d+\}', source)) != sorted(re.findall(r'\{\d+\}', value)):
            problems.append(f'{code}: placeholders differ in {value!r}')
if problems:
    raise SystemExit('\n'.join(problems))

added = {}
for code, values in T.items():
    path = R / 'locales' / f'{code}.json'
    text = path.read_text(encoding='utf-8')
    catalog = json.loads(text)
    second = text.splitlines()[1]
    indent = len(second) - len(second.lstrip(' '))  # keep each catalog's own layout
    count = 0
    for source, value in zip(SOURCES, values):
        if source not in catalog:
            catalog[source] = value; count += 1
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=indent) + '\n', encoding='utf-8')
    added[code] = count
print(json.dumps(added))
