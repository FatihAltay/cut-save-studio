"""Bug-report link and contact line: content, privacy and translations in every language."""
import json, os, sys, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import localization
import feedback_links
from app_version import CONTACT_EMAIL, ISSUES_REPOSITORY, VERSION

STRINGS = ['Geri bildirim', "GitHub'da hata bildir",
           'Herkese açık bir GitHub hata kaydı sayfası açılır. Sürüm, Windows sürümü ve dil kendiliğinden yazılır; dosya adı veya klasör bilgisi gönderilmez.',
           'İletişim için {0} adresine e-posta gönderebilirsiniz.', 'Tarayıcı açılamadı. Adres: {0}',
           'Sorun nedir?', 'Nasıl tekrar oluşuyor?', 'Ortam']
results = {}


def check(name, ok):
    results[name] = bool(ok)
    print(('PASS ' if ok else 'FAIL ') + name)


url = feedback_links.issue_url()
parts = urllib.parse.urlsplit(url)
body = urllib.parse.parse_qs(parts.query)['body'][0]
check('issue_url_points_to_repository', url.startswith('https://github.com/%s/issues/new?' % ISSUES_REPOSITORY))
check('issue_body_has_version_os_language', VERSION in body and '- OS: ' in body and '- Language / Dil: ' in body)
home = os.path.expanduser('~')
check('issue_body_has_no_user_paths', home not in body and os.getcwd() not in body and 'Users\\' not in body)
check('mail_url', feedback_links.mail_url().startswith('mailto:' + CONTACT_EMAIL + '?subject=Cut%20Save%20Studio'))

localization.enable_modern_languages()
missing = []
for code in localization.LANGUAGES:
    if code == 'tr':
        continue
    localization.set_language(code)
    for source in STRINGS:
        if localization.tr(source) == source:
            missing.append((code, source))
localization.set_language('tr')
check('translated_in_all_%d_languages' % (len(localization.LANGUAGES) - 1), not missing)
if missing:
    print(missing[:10])
localization.set_language('kk')
kk_body = urllib.parse.parse_qs(urllib.parse.urlsplit(feedback_links.issue_url()).query)['body'][0]
check('issue_headings_follow_language', '### Мәселе неде?' in kk_body and '- Language / Dil: kk' in kk_body)
localization.set_language('tr')

out = os.path.join(ROOT, 'development', 'test-outputs', 'feedback-links')
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, 'results.json'), 'w', encoding='utf-8') as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
print('FEEDBACK_LINKS ' + ('PASS' if all(results.values()) else 'FAIL'))
sys.exit(0 if all(results.values()) else 1)
