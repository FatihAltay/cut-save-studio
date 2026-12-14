"""Clear messages for links the downloader cannot handle, plus one site-list refresh.

Cut Save Studio downloads through yt-dlp: its 1600+ site extractors and its
generic extractor, which finds open video files, embedded players and
og:video tags on ordinary pages. When a link is not recognised, the panel
refreshes the yt-dlp component once (sites are added there within days) and
retries the link. Players that hide the video behind DRM or obfuscation are
not supported; nothing here tries to get around that.

Translations other than tr/en are drafts pending native-speaker review.
"""
import threading
import time

MIN_GAP = 3600  # at most one forced site-list check per hour
KEYS = ('unsupported', 'site_update', 'drm', 'network')
COPY = {
'tr': ("Bu site desteklenmiyor. 1600'den fazla site ve açık video dosyası olan sayfalar desteklenir; korumalı oynatıcılar desteklenmez.",
       'Site tanınmadı; site desteği güncelleniyor…',
       'Bu video kopya korumalı (DRM); indirilemez.',
       'Siteye ulaşılamadı. İnternet bağlantını kontrol edip yeniden dene.'),
'en': ("This site isn't supported. 1,600+ sites and pages with open video files are supported; protected players aren't.",
       'Site not recognized; updating site support…',
       "This video is copy-protected (DRM) and can't be downloaded.",
       "Couldn't reach the site. Check your internet connection and try again."),
'ar': ('هذا الموقع غير مدعوم. يدعم التطبيق أكثر من 1600 موقع والصفحات التي تحتوي على ملفات فيديو مفتوحة؛ المشغلات المحمية غير مدعومة.',
       'لم يتم التعرف على الموقع؛ جارٍ تحديث دعم المواقع…',
       'هذا الفيديو محمي ضد النسخ (DRM) ولا يمكن تنزيله.',
       'تعذّر الوصول إلى الموقع. تحقق من اتصالك بالإنترنت وحاول مجدداً.'),
'ja': ('このサイトには対応していません。1600以上のサイトと、動画ファイルが公開されているページに対応しています。保護されたプレーヤーには対応していません。',
       'サイトを認識できませんでした。対応サイトを更新しています…',
       'この動画はコピー保護（DRM）されているため、ダウンロードできません。',
       'サイトに接続できませんでした。インターネット接続を確認して、もう一度お試しください。'),
'de': ('Diese Seite wird nicht unterstützt. Unterstützt werden über 1600 Seiten und Seiten mit offenen Videodateien; geschützte Player nicht.',
       'Seite nicht erkannt; Seitenunterstützung wird aktualisiert…',
       'Dieses Video ist kopiergeschützt (DRM) und kann nicht geladen werden.',
       'Seite nicht erreichbar. Internetverbindung prüfen und erneut versuchen.'),
'es': ('Este sitio no es compatible. Se admiten más de 1600 sitios y páginas con archivos de vídeo abiertos; los reproductores protegidos no.',
       'Sitio no reconocido; actualizando la compatibilidad de sitios…',
       'Este vídeo tiene protección anticopia (DRM) y no se puede descargar.',
       'No se pudo acceder al sitio. Comprueba tu conexión e inténtalo de nuevo.'),
'pt': ('Este site não é compatível. São compatíveis mais de 1600 sites e páginas com arquivos de vídeo abertos; players protegidos não.',
       'Site não reconhecido; atualizando o suporte a sites…',
       'Este vídeo tem proteção contra cópia (DRM) e não pode ser baixado.',
       'Não foi possível acessar o site. Verifique sua conexão e tente novamente.'),
'nl': ("Deze site wordt niet ondersteund. Meer dan 1600 sites en pagina's met open videobestanden worden ondersteund; beveiligde spelers niet.",
       'Site niet herkend; site-ondersteuning wordt bijgewerkt…',
       'Deze video is kopieerbeveiligd (DRM) en kan niet worden gedownload.',
       'Site niet bereikbaar. Controleer je internetverbinding en probeer het opnieuw.'),
'fr': ("Ce site n'est pas pris en charge. Plus de 1600 sites et les pages avec des fichiers vidéo ouverts sont pris en charge ; les lecteurs protégés ne le sont pas.",
       'Site non reconnu ; mise à jour de la prise en charge des sites…',
       'Cette vidéo est protégée contre la copie (DRM) et ne peut pas être téléchargée.',
       'Site inaccessible. Vérifiez votre connexion Internet et réessayez.'),
'it': ('Questo sito non è supportato. Sono supportati oltre 1600 siti e pagine con file video aperti; i player protetti no.',
       'Sito non riconosciuto; aggiornamento del supporto siti…',
       'Questo video è protetto da copia (DRM) e non può essere scaricato.',
       'Sito non raggiungibile. Controlla la connessione e riprova.'),
'ru': ('Этот сайт не поддерживается. Поддерживаются более 1600 сайтов и страницы с открытыми видеофайлами; защищённые плееры — нет.',
       'Сайт не распознан; обновляется поддержка сайтов…',
       'Это видео защищено от копирования (DRM) и не может быть скачано.',
       'Сайт недоступен. Проверьте подключение к интернету и повторите попытку.'),
'uk': ('Цей сайт не підтримується. Підтримуються понад 1600 сайтів і сторінки з відкритими відеофайлами; захищені плеєри — ні.',
       'Сайт не розпізнано; оновлюється підтримка сайтів…',
       'Це відео захищене від копіювання (DRM) і не може бути завантажене.',
       'Сайт недоступний. Перевірте підключення до інтернету та спробуйте ще раз.'),
'az': ('Bu sayt dəstəklənmir. 1600-dən çox sayt və açıq video faylı olan səhifələr dəstəklənir; qorunan pleyerlər dəstəklənmir.',
       'Sayt tanınmadı; sayt dəstəyi yenilənir…',
       'Bu video surətdən qorunur (DRM) və endirilə bilməz.',
       'Sayta qoşulmaq olmadı. İnternet bağlantısını yoxlayıb yenidən cəhd edin.'),
'tk': ('Bu saýt goldanmaýar. 1600-den gowrak saýt we açyk wideo faýly bolan sahypalar goldanýar; goragly pleýerler goldanmaýar.',
       'Saýt tanalmady; saýt goldawy täzelenýär…',
       'Bu wideo göçürmeden goralýar (DRM) we ýüklenip bilinmeýär.',
       'Saýta baglanyp bolmady. Internet baglanyşygyňyzy barlap, täzeden synanyşyň.'),
'uz': ('Bu sayt qo‘llab-quvvatlanmaydi. 1600 dan ortiq sayt va ochiq video fayli bor sahifalar qo‘llab-quvvatlanadi; himoyalangan pleyerlar qo‘llanmaydi.',
       'Sayt aniqlanmadi; saytlar qo‘llovi yangilanmoqda…',
       'Bu video nusxa olishdan himoyalangan (DRM), uni yuklab bo‘lmaydi.',
       'Saytga ulanib bo‘lmadi. Internet aloqasini tekshirib, qayta urinib ko‘ring.'),
'kk': ('Бұл сайтқа қолдау көрсетілмейді. 1600-ден астам сайт және ашық бейнефайлы бар беттер қолдау табады; қорғалған ойнатқыштар қолдау таппайды.',
       'Сайт танылмады; сайттарды қолдау жаңартылуда…',
       'Бұл бейне көшіруден қорғалған (DRM), оны жүктеп алу мүмкін емес.',
       'Сайтқа қосылу мүмкін болмады. Интернет байланысын тексеріп, қайталап көріңіз.'),
'ky': ('Бул сайт колдоого алынбайт. 1600дөн ашык сайт жана ачык видео файлы бар барактар колдоого алынат; корголгон ойноткучтар алынбайт.',
       'Сайт таанылган жок; сайттарды колдоо жаңыртылууда…',
       'Бул видео көчүрүүдөн корголгон (DRM), аны жүктөп алууга болбойт.',
       'Сайтка туташуу мүмкүн болбоду. Интернет байланышын текшерип, кайра аракет кылыңыз.'),
'ug': ('بۇ تور بېكەت قوللانمايدۇ. 1600 دىن ئارتۇق تور بېكەت ۋە ئوچۇق سىن ھۆججىتى بار بەتلەر قوللىنىدۇ؛ قوغدالغان قويغۇچلار قوللانمايدۇ.',
       'تور بېكەت تونۇلمىدى؛ تور بېكەت قوللىشى يېڭىلىنىۋاتىدۇ…',
       'بۇ سىن كۆچۈرۈشتىن قوغدالغان (DRM)، ئۇنى چۈشۈرگىلى بولمايدۇ.',
       'تور بېكەتكە ئۇلانغىلى بولمىدى. تور ئۇلىنىشىنى تەكشۈرۈپ قايتا سىناڭ.'),
'tt': ('Бу сайт хупланмый. 1600дән артык сайт һәм ачык видеофайллы битләр хуплана; сакланган плеерлар хупланмый.',
       'Сайт танылмады; сайтларга ярдәм яңартыла…',
       'Бу видео күчерүдән сакланган (DRM), аны йөкләп булмый.',
       'Сайтка тоташып булмады. Интернет тоташуын тикшереп, кабат тырышып карагыз.'),
'ba': ('Был сайт хупланмай. 1600-ҙән ашыу сайт һәм асыҡ видеофайлы булған биттәр хуплана; һаҡланған плеерҙар хупланмай.',
       'Сайт танылманы; сайттарға ярҙам яңыртыла…',
       'Был видео күсереүҙән һаҡланған (DRM), уны йөкләп булмай.',
       'Сайтҡа тоташып булманы. Интернет тоташыуын тикшереп, ҡабат тырышып ҡарағыҙ.'),
'gag': ('Bu sayt destekli diil. 1600-dän zeedä sayt hem açık video faylı olan sayfalar destekli; korunmuş pleyerlar diil.',
        'Sayt tanınmadı; sayt destei enileniyor…',
        'Bu video kopiyadan korunmuş (DRM), indirilämeer.',
        'Sayta baalanılamadı. İnternet baalantısını kontrol edip, eniden deneyin.'),
'crh': ('Bu sayt desteklenmey. 1600-den ziyade sayt ve açıq video faylı olğan saifeler desteklene; qorçalanğan pleyerler desteklenmey.',
        'Sayt tanılmadı; sayt desteklevi yañartıla…',
        'Bu video kopiyalavdan qorçalanğan (DRM), onı yüklep olmay.',
        'Saytqa bağlanıp olmadı. İnternet bağlantısını teşkerip, yañıdan deñeñiz.'),
'kaa': ('Bul sayt qollap-quwatlanbaydı. 1600-den artıq sayt hám ashıq video faylı bar betler qollap-quwatlanadı; qorǵalǵan pleyerler qollanbaydı.',
        'Sayt tanılmadı; saytlardı qollaw jańalanbaqta…',
        'Bul video kóshiriwden qorǵalǵan (DRM), onı júklep alıwǵa bolmaydı.',
        'Saytqa jalǵanıw múmkin bolmadı. Internet baylanısın tekserip, qaytadan urınıp kóriń.'),
'kum': ('Бу сайт якъланмай. 1600-ден артыкъ сайт ва ачыкъ видео файлы булангъан бетлер якъланагъан; сакъланагъан плеерлер якъланмай.',
        'Сайт танылмады; сайтлагъа кёмек янгырыла…',
        'Бу видео копиядан сакъланагъан (DRM), ону юклеп болмай.',
        'Сайтгъа байланып болмады. Интернет байланывну тергеп, янгыдан сынап къарагъыз.'),
'nog': ('Бу сайт кувватланбайды. 1600-ден артык сайт ам ашык видео файлы болган бетлер кувватланады; сакланган плеерлер кувватланбайды.',
        'Сайт танылмады; сайтларды кувватлав янъартылады…',
        'Бу видео копиядан сакланган (DRM), оны юклеп болмайды.',
        'Сайтка байланып болмады. Интернет байланысын тексерип, кайтадан сынап коринъиз.'),
'sah': ('Бу саайт өйөммөт. 1600-тэн тахса саайт уонна аһаҕас видео билэлээх сирэйдэр өйөнөллөр; көмүскэммит плеердэр өйөммөттөр.',
        'Саайт билиллибэтэ; саайттары өйөөһүн саҥардыллар…',
        'Бу видео копиялааһынтан көмүскэммит (DRM), хачайданыллыбат.',
        'Саайкка холбоһор кыах суох. Интернет холбонуутун бэрэбиэркэлээн, хатылаан көрүҥ.'),
'cv': ('Ку сайта пулăшмаççĕ. 1600 ытла сайта тата уçă видеофайллă страницăсене пулăшаççĕ; хӳтĕленĕ плеерсене пулăшмаççĕ.',
       'Сайт палланмарĕ; сайтсене пулăшу çĕнелет…',
       'Ку видео копиренрен хӳтĕленнĕ (DRM), ăна тиесе илме çук.',
       'Сайта çыхăнаймарĕ. Интернет çыхăнăвне тĕрĕслĕр те тепĕр хут хăтланса пăхăр.'),
'tyv': ('Бо сайт деткиттинмес. 1600 ажыг сайттар болгаш ажык видео файлдыг арыннар деткиттинер; камгалалдыг ойнадыкчылар деткиттинмес.',
        'Сайт таныттынмады; сайттар деткимчези чаартынып турар…',
        'Бо видео хоолгаалаардан камгалаттынган (DRM), ону бадырып алыр аргажок.',
        'Сайтка холбажып шыдавады. Интернет холбаазын хынааш, катап оралдажыңар.'),
'kjh': ('Пу сайт полыспинча. 1600-тең артых сайттар паза азых видео файллығ пичектер полызыл; харачылған ойнатхыстар полыспинча.',
        'Сайт пілдірбеді; сайттар полызии наалданча…',
        'Пу видео копиядаң харачылған (DRM), аны хачаптап алар хоостығ чох.',
        'Сайтха холбас полбады. Интернет холбазын тиксіріп, ам пір хати пол көріңер.'),
'alt': ('Бу сайт јӧмӧлбӧйт. 1600-тең ажыра сайттар ла ачык видео файлду бӱктер јӧмӧлӧт; корулу ойнодоочылар јӧмӧлбӧйт.',
        'Сайт танылбады; сайттарды јӧмӧӧри јаҥыртылат…',
        'Бу видео копиядаҥ корулу (DRM), оны јӱктеп алар арга јок.',
        'Сайтка колбоп болбоды. Интернет колбуны шиҥдеп, база катап кӧрӧӧр.'),
'cjs': ('Пу сайт полушпас. 1600-тең артық сайттар паа ачық видео файлдығ петтер полушча; қорулу ойнадыштар полушпас.',
        'Сайт таныбады; сайттарға полуш чаңыртыл турча…',
        'Пу видео копиядаң қорулу (DRM), аны чүктеп аларға полбас.',
        'Сайтқа қолбаңып полбады. Интернет қолбаңын тексерип, ам пир қатап көрүңер.'),
'krc': ('Бу сайт джакъланмайды. 1600-ден артыкъ сайт эмда ачыкъ видео файлы болгъан бетле джакъланадыла; сакъланнган плеерле джакъланмайдыла.',
        'Сайт танылмады; сайтланы джакълау джангыртылады…',
        'Бу видео копиядан сакъланнганды (DRM), аны джюклеп болмайды.',
        'Сайтха байланыргъа болмады. Интернет байланыуну тинтип, джангыдан кёрюгюз.'),
}


def rows(code):
    """{key: text} for one language code ({} when the code has no copy)."""
    return dict(zip(KEYS, COPY.get(code, ())))


def message_key(error, state='failed'):
    """Map a desktop session error code to a status text key of the download panel."""
    err = error or ''
    if state == 'cancelled':
        return 'cancelled'
    if err == 'insufficient_disk_space':
        return 'disk'
    if err == 'youtube_js_runtime_unavailable':
        return 'runtime'
    if err == 'unsupported_url':
        return 'unsupported'
    if err == 'drm_protected':
        return 'drm'
    if err == 'network_timeout':
        return 'network'
    if err == 'no_downloadable_formats':
        return 'no_media'
    if 'blocked' in err or 'denied' in err:
        return 'blocked'
    return 'error'


_last = {'at': float('-inf')}
_lock = threading.Lock()


def _default_updater():
    import ytdlp_component
    # The person chose the bundled copy ("Paketli sürüme dön"): keep that choice.
    if ytdlp_component.read_state().get('enabled') is False:
        return 'skipped', None
    return ytdlp_component.update_if_due(force=True)


def refresh(updater=None, now=time.monotonic):
    """Fetch the newest yt-dlp site list at most once per MIN_GAP.

    Returns 'updated' (a newer verified copy is active for the next worker),
    'current', 'skipped' or 'failed'.
    """
    with _lock:
        if now() - _last['at'] < MIN_GAP:
            return 'skipped'
        _last['at'] = now()
    try:
        status, _version = (updater or _default_updater)()
        return status
    except Exception:
        return 'failed'


class Refresh:
    """Background refresh for one link; the panel polls .done."""

    def __init__(self, value, updater=None):
        self.value = value
        self.result = None
        self.done = threading.Event()
        threading.Thread(target=self._run, args=(updater,), daemon=True).start()

    def _run(self, updater):
        try:
            self.result = refresh(updater)
        finally:
            self.done.set()
