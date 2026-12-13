"""One-time explicit slogan migration; no other translated entries are rewritten."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLOGANS = {
    'en': 'Cut, save, create', 'tr': 'Kes, kaydet, yarat',
    'de': 'Schneiden, speichern, gestalten', 'es': 'Corta, guarda, crea',
    'pt': 'Corta, guarda, cria', 'nl': 'Knip, bewaar, creëer',
    'fr': 'Découpe, enregistre, crée', 'it': 'Taglia, salva, crea',
    'ru': 'Обрезай, сохраняй, создавай', 'uk': 'Обрізай, зберігай, створюй',
    'ar': 'قصّ، احفظ، أبدع', 'az': 'Kəs, saxla, yarat',
    'tk': 'Kes, ýatda sakla, döret', 'uz': 'Kes, saqla, yarat',
    'kk': 'Қиып ал, сақта, жаса', 'ky': 'Кес, сакта, жарат',
    'ug': 'كېسىڭ، ساقلاڭ، ئىجاد قىلىڭ', 'tt': 'Кис, сакла, иҗат ит',
    'ba': 'Киҫ, һаҡла, ижад ит', 'gag': 'Kes, kaydet, yarat',
    'crh': 'Kes, saqla, yarat', 'kaa': 'Kes, saqla, jarat',
    'kum': 'Кес, сакъла, ярат', 'nog': 'Кес, сакла, ярат',
    'sah': 'Быс, харай, ай', 'cv': 'Кас, упра, пултар',
    'tyv': 'Кес, кадагала, чогаат', 'kjh': 'Кис, хадағла, чарат',
    'alt': 'Кес, кадагала, јарат', 'cjs': 'Кес, хадағла, чарат',
    'krc': 'Кес, сакъла, жарат',
}

if __name__ == '__main__':
    old = 'Save it. Cut it. Make it yours.'
    for path in (ROOT/'locales').glob('*.json'):
        if path.stem not in SLOGANS: continue
        text = path.read_text(encoding='utf-8')
        data = json.loads(text)
        if old in data:
            before = json.dumps(old, ensure_ascii=False)+': '+json.dumps(data[old], ensure_ascii=False)
            after = json.dumps('Cut, save, create')+': '+json.dumps(SLOGANS[path.stem], ensure_ascii=False)
            assert before in text, path
            path.write_text(text.replace(before, after), encoding='utf-8')
    path = ROOT/'turkic_locales.py'
    text = path.read_text(encoding='utf-8')
    start = text.index('SLOGANS = {')
    end = text.index('\n}\n', start)+3
    translations = {k:v for k,v in SLOGANS.items() if not (ROOT/'locales'/f'{k}.json').exists()}
    replacement = ('# AI-authored slogans: native-speaker semantic review remains required.\n'
                   '# Cut = media editing; save = file/work storage; create = creative media.\n'
                   'SLOGANS = '+repr(translations)+'\n')
    path.write_text((text[:start]+replacement+text[end:]).replace(old, 'Cut, save, create'), encoding='utf-8')
