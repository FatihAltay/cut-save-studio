"""Generate assets/shared/sites (logo masks + sites.json) for the "Siteler" tab.

Usage: python development/make_site_catalog.py <node_modules dir>
The node_modules dir must hold simple-icons and @resvg/resvg-js (dev only;
the generated files are committed, the build does not need Node).

- popular: supported_sites.POPULAR in its order, with Simple Icons colours.
- others: every other site with a working yt-dlp extractor, one entry per
  site, sorted A-Z. Adult sites are left out (class age_limit 18, every test
  marked 18+, or an adult word in the name).
"""
import json, re, subprocess, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from supported_sites import POPULAR, FOLDER

ADULT_WORDS = re.compile(r'porn|xxx|sex|hentai|nsfw|xvideo|xhamster|youjizz|redtube|tube8|spankbang|'
                         r'erotic|fap|nude|camsoda|chaturbate|stripchat|onlyfans|fansly|eporner|motherless|'
                         r'tnaflix|empflix|xnxx|beeg|vporn|peekvids|playvids|txxx|hclips|hotmovs|tubepornclassic|'
                         r'drtuber|sunporno|pornhub|youporn|cam4|camtube|camfm|bongacams|myfreecams|lovehomeporn|'
                         r'eroprofile|manyvids|noodlemagazine|rule34|e621|iwara|javhd|jav|fc2|dlive|'
                         r'cammodels|redgifs|soundgasm|thisvid', re.I)
# yt-dlp internals, and the detectors that *refuse* known DRM and piracy sites.
NOT_SITES = {'generic', 'testurl', 'unicodebom', 'html5', 'rtmp', 'piracy', 'drm', 'href.li', 'viewsource',
             'commonmistakes', 'embedly', 'liability'}
# "NRKTVSeries", "AcFunBangumi" -> one entry per site.
VARIANT = re.compile(r'(Playlists?|Series|Season|Show|Live|Recordings?|Channel|Courses?|User|Users|Profile|Article|'
                     r'Embeds?|Episodes?|Album|Podcasts?|Collection|Search|Tab|Program(?:List)?|Video|VOD|Clip|'
                     r'Bangumi|Section|Moment|Post|Details|Prefix|Feed|Lesson|Story|Stories|Page)$')


def site_name(ie_name):
    name = ie_name.split(':')[0]
    while True:
        shorter = VARIANT.sub('', name)
        if shorter == name or len(shorter) < 2:
            return name
        name = shorter


def adult(cls):
    if getattr(cls, 'age_limit', 0) >= 18:
        return True
    tests = list(cls.get_testcases(include_onlymatching=False)) if hasattr(cls, 'get_testcases') else []
    ages = [((t.get('info_dict') or {}).get('age_limit')) for t in tests]
    if ages and all(a == 18 for a in ages):
        return True
    return bool(ADULT_WORDS.search(cls.IE_NAME))


def others(popular_keys):
    from yt_dlp.extractor import gen_extractor_classes
    names = {}
    for cls in gen_extractor_classes():
        if not cls.working() or adult(cls):
            continue
        site = site_name(cls.IE_NAME)
        key = site.lower()
        if key in NOT_SITES or cls.IE_NAME.split(':')[0].lower() in NOT_SITES:
            continue
        if any(key == p or key.startswith(p) for p in popular_keys):
            continue
        best = names.get(key)
        # Prefer the spelling with capitals ("BiliBili" over "bilibili").
        if best is None or sum(c.isupper() for c in site) > sum(c.isupper() for c in best):
            names[key] = site
    return sorted(names.values(), key=str.casefold)


def main():
    modules = Path(sys.argv[1]).resolve()
    out = R / FOLDER; out.mkdir(parents=True, exist_ok=True)
    slugs = [slug for _n, slug, _k in POPULAR if slug]
    run = subprocess.run(['node', str(R / 'development' / 'make_site_logos.js'), str(modules), str(out), *slugs],
                         capture_output=True, text=True, check=True)
    meta = {row['slug']: row for row in map(json.loads, run.stdout.splitlines())}
    missing = [s for s, row in meta.items() if row.get('missing')]
    if missing:
        raise SystemExit(f'no Simple Icons glyph: {missing}')
    popular = [{'name': name, 'slug': slug, 'hex': meta[slug]['hex'] if slug else None} for name, slug, _k in POPULAR]
    rest = others([key.lower() for _n, _s, key in POPULAR])
    data = {'source': 'Simple Icons (CC0-1.0); logos are trademarks of their owners. Site list: yt-dlp extractors.',
            'popular': popular, 'others': rest}
    (out / 'sites.json').write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'popular {len(popular)} ({len(slugs)} logos), others {len(rest)}')


if __name__ == '__main__':
    main()
