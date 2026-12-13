"""Bug-report and contact links for the free desktop edition.

No server, account or SMTP is involved: the bug button opens GitHub's public
"new issue" page with version, OS and language filled in, and the contact
line opens the user's own mail program. File names and folders are never sent.
"""
import platform
import urllib.parse
import webbrowser

import localization
from app_version import CONTACT_EMAIL, ISSUES_REPOSITORY, VERSION


def environment_lines():
    return [
        '- Cut Save Studio: ' + VERSION,
        '- OS: ' + (platform.platform(terse=True) or platform.system()),
        '- Language / Dil: ' + str(localization.language),
    ]


def issue_url():
    tr = localization.tr
    body = '\n'.join([
        '### ' + tr('Sorun nedir?'), '', '',
        '### ' + tr('Nasıl tekrar oluşuyor?'), '1. ', '',
        '### ' + tr('Ortam'), *environment_lines(), '',
    ])
    query = urllib.parse.urlencode({'body': body})
    return 'https://github.com/%s/issues/new?%s' % (ISSUES_REPOSITORY, query)


def mail_url():
    return 'mailto:' + CONTACT_EMAIL + '?' + urllib.parse.urlencode(
        {'subject': 'Cut Save Studio ' + VERSION}, quote_via=urllib.parse.quote)


def open_url(url):
    try:
        return bool(webbrowser.open(url))
    except Exception:
        return False
