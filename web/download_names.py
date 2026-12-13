"""Owner-local display names, never storage paths or global collision counters."""
import re
import unicodedata
from pathlib import Path

from web.identity import PRODUCT_NAME

# Match the web's translated interface (copy.ts). Other registered languages
# intentionally use its English fallback until translations are available.
OPERATIONS = {
    'en': {'convert': 'converted', 'compress': 'compressed', 'cuts': 'joined',
           'editor': 'edited', 'resize': 'resized', 'download': 'downloaded'},
    'tr': {'convert': 'dönüştürüldü', 'compress': 'sıkıştırıldı', 'cuts': 'birleştirildi',
           'editor': 'düzenlendi', 'resize': 'boyutlandırıldı', 'download': 'indirildi'},
    'ar': {'convert': 'تم التحويل', 'compress': 'تم الضغط', 'cuts': 'تم الدمج',
           'editor': 'تم التعديل', 'resize': 'تم تغيير الحجم', 'download': 'تم التنزيل'},
}
MAX_NAME_BYTES = 240


def language(value):
    code = str(value or '').lower().replace('_', '-').split('-')[0]
    return code if code in OPERATIONS else 'en'


def clean_filename(value):
    """Drop directory information on every OS; retain Unicode, never controls."""
    value = str(value or '').replace('\\', '/').rsplit('/', 1)[-1]
    value = unicodedata.normalize('NFC', value)
    value = ''.join(c for c in value if not unicodedata.category(c).startswith('C'))
    value = re.sub(r'[<>:"/\\|?*]', '_', value).strip(' .')
    return value


def operation(intent):
    kind, spec = intent or ('editor', {})
    if kind == 'editor':
        return 'editor'
    if spec.get('operation') == 'cuts':
        return 'cuts'
    if spec.get('operation') == 'bitrate' or spec.get('compression', 'none') != 'none':
        return 'compress'
    if spec.get('resize') or spec.get('photo_max_edge'):
        return 'resize'
    return 'convert'


def naming_context(items, intent):
    # Use only the submitted job's first source, not account/global records.
    first = items[0] if items else {}
    return dict(source_name=clean_filename(first.get('filename')),
                download_language=language(first.get('language')),
                download_operation=operation(intent))


def download_name(job):
    path = Path(job['result_path'])
    suffix = path.suffix.lower()
    if not re.fullmatch(r'\.[a-z0-9]{1,16}', suffix):
        suffix = '.bin'
    source = clean_filename(job.get('source_name'))
    stem = source.rsplit('.', 1)[0] if '.' in source else source
    stem = stem.strip(' .') or PRODUCT_NAME
    labels = OPERATIONS[language(job.get('download_language'))]
    label = labels.get(job.get('download_operation'), labels['editor'])
    tail = ' ' + label + suffix
    budget = MAX_NAME_BYTES - len(tail.encode('utf-8'))
    stem = stem.encode('utf-8')[:budget].decode('utf-8', errors='ignore').rstrip(' .')
    return (stem or PRODUCT_NAME) + tail
