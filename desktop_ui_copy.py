"""Copy added by the Modern presentation layer (desktop_ui_polish / wave2 / wave3).

Turkish is the source. A translation already in the app's own catalogs wins,
so shared words stay consistent; otherwise the table below is used, then
English. The Turkic rows are AI drafts like locales/turkic (native review
needed); every language is listed so none falls back to English silently.
"""
import localization

LANGS = ('en', 'de', 'es', 'pt', 'nl', 'fr', 'it', 'ru', 'ar', 'uk',
         'az', 'tk', 'uz', 'kk', 'ky', 'ug', 'tt', 'ba', 'gag', 'crh',
         'kaa', 'kum', 'nog', 'sah', 'cv', 'tyv', 'kjh', 'alt', 'cjs', 'krc')

_ROWS = {
'Video bağlantısı': (
    'Video link', 'Videolink', 'Enlace del vídeo', 'Link do vídeo', 'Videolink',
    'Lien de la vidéo', 'Link del video', 'Ссылка на видео', 'رابط الفيديو', 'Посилання на відео',
    'Video keçidi', 'Wideo salgysy', 'Video havolasi', 'Бейне сілтемесі', 'Видео шилтемеси',
    'سىن ئۇلانمىسى', 'Видео сылтамасы', 'Видео һылтанмаһы', 'Video baalantısı', 'Video bağlantısı',
    'Video siltemesi', 'Видео байлав', 'Видео байлав', 'Видео сигэтэ', 'Видео каҫҫи',
    'Видео холбаазы', 'Видео ссылказы', 'Видео ссылказы', 'Видео ссылказы', 'Видео ссылка'),
'Yapıştır': (
    'Paste', 'Einfügen', 'Pegar', 'Colar', 'Plakken',
    'Coller', 'Incolla', 'Вставить', 'لصق', 'Вставити',
    'Yapışdır', 'Goý', 'Joylash', 'Қою', 'Коюу',
    'چاپلاش', 'Кую', 'Ҡуйыу', 'Yapıştır', 'Yapıştır',
    'Qoy', 'Ябушдур', 'Салув', 'Киллэр', 'Ларт',
    'Киирт', 'Сал', 'Јапшыр', 'Сал', 'Сал'),
'Dosya dönüştür': (
    'Convert file', 'Datei konvertieren', 'Convertir archivo', 'Converter ficheiro', 'Bestand converteren',
    'Convertir un fichier', 'Converti file', 'Конвертировать файл', 'تحويل ملف', 'Перетворити файл',
    'Faylı çevir', 'Faýly öwür', 'Faylni oʻgirish', 'Файлды түрлендіру', 'Файлды айландыруу',
    'ھۆججەتنى ئايلاندۇرۇش', 'Файлны үзгәртү', 'Файлды үҙгәртеү', 'Faylı çevir', 'Faylnı çevir',
    'Fayldı túrlendir', 'Файлны алышдыр', 'Файлды айландырув', 'Файлы кубулут', 'Файла улӑштар',
    'Файлды өскерт', 'Файлны алыстыр', 'Файлды кубулт', 'Файлды айландыр', 'Файлны тюрлендир'),
'Ayarlar': (
    'Settings', 'Einstellungen', 'Ajustes', 'Definições', 'Instellingen',
    'Paramètres', 'Impostazioni', 'Настройки', 'الإعدادات', 'Налаштування',
    'Parametrlər', 'Sazlamalar', 'Sozlamalar', 'Баптаулар', 'Жөндөөлөр',
    'تەڭشەكلەر', 'Көйләүләр', 'Көйләүҙәр', 'Ayarlar', 'Sazlamalar',
    'Sazlawlar', 'Тюзлевлер', 'Параметрлер', 'Туруоруулар', 'Ӗнерлевсем',
    'Тургузуглар', 'Настройкалар', 'Тургузулар', 'Настройкалар', 'Джарашдырыула'),
'Arayüz dili': (
    'Interface language', 'Oberflächensprache', 'Idioma de la interfaz', 'Idioma da interface', 'Interfacetaal',
    "Langue de l'interface", "Lingua dell'interfaccia", 'Язык интерфейса', 'لغة الواجهة', 'Мова інтерфейсу',
    'İnterfeys dili', 'Interfeýs dili', 'Interfeys tili', 'Интерфейс тілі', 'Интерфейс тили',
    'كۆرۈنمە يۈز تىلى', 'Интерфейс теле', 'Интерфейс теле', 'Arayüz dili', 'Arayüz tili',
    'Interfeys tili', 'Интерфейс тил', 'Интерфейс тили', 'Интерфейс тыла', 'Интерфейс чӗлхи',
    'Интерфейс дылы', 'Интерфейс тілі', 'Интерфейс тили', 'Интерфейс тили', 'Интерфейс тил'),
'Arşiv': (
    'Archive', 'Archiv', 'Archivo', 'Arquivo', 'Archief',
    'Archives', 'Archivio', 'Архив', 'الأرشيف', 'Архів',
    'Arxiv', 'Arhiw', 'Arxiv', 'Мұрағат', 'Архив',
    'ئارخىپ', 'Архив', 'Архив', 'Arhiv', 'Arhiv',
    'Arxiv', 'Архив', 'Архив', 'Архыып', 'Архив',
    'Архив', 'Архив', 'Архив', 'Архив', 'Архив'),
'▴ Ayrıntıları gizle': (
    '▴ Hide details', '▴ Details ausblenden', '▴ Ocultar detalles', '▴ Ocultar detalhes', '▴ Details verbergen',
    '▴ Masquer les détails', '▴ Nascondi dettagli', '▴ Скрыть подробности', '▴ إخفاء التفاصيل', '▴ Сховати подробиці',
    '▴ Təfərrüatları gizlət', '▴ Jikme-jiklikleri gizle', '▴ Tafsilotlarni yashirish', '▴ Толығырақты жасыру', '▴ Кененирээкти жашыруу',
    '▴ تەپسىلاتنى يوشۇرۇش', '▴ Тулырагын яшерү', '▴ Ентеклерәген йәшереү', '▴ Detalları sakla', '▴ Tafsilâtnı gizle',
    '▴ Tolıǵıraǵın jasır', '▴ Тафсилатланы яшыр', '▴ Толыгырагын яшырув', '▴ Сиһилтэни кистээ', '▴ Тӗплӗнреххине пытар',
    '▴ Тодаргайын чажырар', '▴ Толдыразын чажыр', '▴ Толозын јажыр', '▴ Толузун чажыр', '▴ Толусун джашыр'),
'▾ Ayrıntılar': (
    '▾ Details', '▾ Details', '▾ Detalles', '▾ Detalhes', '▾ Details',
    '▾ Détails', '▾ Dettagli', '▾ Подробнее', '▾ التفاصيل', '▾ Докладніше',
    '▾ Təfərrüatlar', '▾ Jikme-jiklikler', '▾ Tafsilotlar', '▾ Толығырақ', '▾ Кененирээк',
    '▾ تەپسىلات', '▾ Тулырак', '▾ Ентекләберәк', '▾ Detallar', '▾ Tafsilât',
    '▾ Tolıǵıraq', '▾ Тафсилатлар', '▾ Толыгырак', '▾ Сиһилтэ', '▾ Тӗплӗнрех',
    '▾ Тодаргайы', '▾ Толдыра', '▾ Толо', '▾ Толузу', '▾ Толусу'),
'veya aşağıdan Dosya seç': (
    'or choose a file below', 'oder unten eine Datei wählen', 'o elige un archivo abajo', 'ou escolha um ficheiro abaixo', 'of kies hieronder een bestand',
    'ou choisissez un fichier ci-dessous', 'o scegli un file qui sotto', 'или выберите файл ниже', 'أو اختر ملفًا أدناه', 'або виберіть файл нижче',
    'və ya aşağıdan fayl seçin', 'ýa-da aşakdan faýl saýlaň', 'yoki quyidan fayl tanlang', 'немесе төменнен файл таңдаңыз', 'же төмөндөн файл тандаңыз',
    'ياكى تۆۋەندىن ھۆججەت تاللاڭ', 'яки астан файл сайлагыз', 'йәки аҫтан файл һайлағыҙ', 'ya da aşaadan fayl seçin', 'ya da aşağıdan fayl saylañız',
    'yamasa tómennen fayl tańlań', 'яда тюбенден файл сайлагъыз', 'яде тоьменнен файл сайланъыз', 'эбэтэр аллараттан файлы талыҥ', 'е аялта файл суйлӑр',
    'азы адаандан файл шилип ал', 'але алтынаң файл талла', 'эмезе тӧмӧнинеҥ файл талдагар', 'азы алтынаң файл талда', 'неда тюбюнден файл сайла'),
'Ek çıktılar': (
    'Extra outputs', 'Zusätzliche Ausgaben', 'Salidas adicionales', 'Saídas adicionais', 'Extra uitvoer',
    'Sorties supplémentaires', 'Uscite aggiuntive', 'Дополнительные файлы', 'مخرجات إضافية', 'Додаткові файли',
    'Əlavə çıxışlar', 'Goşmaça çykyşlar', 'Qoʻshimcha chiqishlar', 'Қосымша шығыстар', 'Кошумча чыгуулар',
    'قوشۇمچە چىقىرىشلار', 'Өстәмә чыгышлар', 'Өҫтәмә сығыштар', 'Ek çıkışlar', 'Qoşma çıqışlar',
    'Qosımsha shıǵıslar', 'Къошум чыгъышлар', 'Косымша шыгыслар', 'Эбии түмүктэр', 'Хушма результатсем',
    'Немелге түңнелдер', 'Хосымча сығыстар', 'Кожулта чыгыштар', 'Кошумча шығыштар', 'Къошакъ чыгъыула'),
'Ne yapmak istiyorsunuz?': (
    'What would you like to do?', 'Was möchten Sie tun?', '¿Qué quieres hacer?', 'O que pretende fazer?', 'Wat wilt u doen?',
    'Que voulez-vous faire ?', 'Cosa vuoi fare?', 'Что вы хотите сделать?', 'ماذا تريد أن تفعل؟', 'Що ви хочете зробити?',
    'Nə etmək istəyirsiniz?', 'Näme etmek isleýärsiňiz?', 'Nima qilmoqchisiz?', 'Не істегіңіз келеді?', 'Эмне кылгыңыз келет?',
    'نېمە قىلماقچىسىز؟', 'Нәрсә эшләргә телисез?', 'Нимә эшләргә теләйһегеҙ?', 'Ne yapmaa isteersiniz?', 'Ne yapmaq isteysiñiz?',
    'Ne islewdi qáleysiz?', 'Не этме сюегенсиз?', 'Не этпеге суьемсиз?', 'Тугу гыныаххытын баҕараҕыт?', 'Мӗн тӑвас тетӗр?',
    'Чүнү кылыксаар силер?', 'Нимені идерге хынчазар?', 'Нени эдерге турадаар?', 'Ниме қылғызар?', 'Не этерге сюесиз?'),
'YouTube, TikTok, Instagram… bağlantısını yapıştırın': (
    'Paste a YouTube, TikTok, Instagram… link', 'YouTube-, TikTok-, Instagram-…Link einfügen', 'Pega un enlace de YouTube, TikTok, Instagram…', 'Cole um link do YouTube, TikTok, Instagram…', 'Plak een YouTube-, TikTok-, Instagram-…link',
    'Collez un lien YouTube, TikTok, Instagram…', 'Incolla un link di YouTube, TikTok, Instagram…', 'Вставьте ссылку YouTube, TikTok, Instagram…', 'الصق رابط YouTube أو TikTok أو Instagram…', 'Вставте посилання YouTube, TikTok, Instagram…',
    'YouTube, TikTok, Instagram… keçidini yapışdırın', 'YouTube, TikTok, Instagram… salgysyny goýuň', 'YouTube, TikTok, Instagram… havolasini joylang', 'YouTube, TikTok, Instagram… сілтемесін қойыңыз', 'YouTube, TikTok, Instagram… шилтемесин коюңуз',
    'YouTube، TikTok، Instagram… ئۇلانمىسىنى چاپلاڭ', 'YouTube, TikTok, Instagram… сылтамасын куегыз', 'YouTube, TikTok, Instagram… һылтанмаһын ҡуйығыҙ', 'YouTube, TikTok, Instagram… baalantısını yapıştırın', 'YouTube, TikTok, Instagram… bağlantısını yapıştırıñız',
    'YouTube, TikTok, Instagram… siltemesin qoyıń', 'YouTube, TikTok, Instagram… байлавну ябушдуругъуз', 'YouTube, TikTok, Instagram… байлавын салынъыз', 'YouTube, TikTok, Instagram… сигэтин киллэриҥ', 'YouTube, TikTok, Instagram… каҫҫине лартӑр',
    'YouTube, TikTok, Instagram… холбаазын киирдиңер', 'YouTube, TikTok, Instagram… ссылказын салыңар', 'YouTube, TikTok, Instagram… ссылказын јапшырыгар', 'YouTube, TikTok, Instagram… ссылказын салыңар', 'YouTube, TikTok, Instagram… ссылкасын салыгъыз'),
'Video, ses ve fotoğraf · MP4 · MP3 · PNG …': tuple(word + ' · MP4 · MP3 · PNG …' for word in (
    'Video, audio and photo', 'Video, Audio und Foto', 'Vídeo, audio y foto', 'Vídeo, áudio e foto', 'Video, audio en foto',
    'Vidéo, audio et photo', 'Video, audio e foto', 'Видео, аудио и фото', 'فيديو وصوت وصورة', 'Відео, аудіо та фото',
    'Video, səs və foto', 'Wideo, ses we surat', 'Video, audio va rasm', 'Бейне, дыбыс және сурет', 'Видео, үн жана сүрөт',
    'سىن، ئاۋاز ۋە رەسىم', 'Видео, тавыш һәм рәсем', 'Видео, тауыш һәм һүрәт', 'Video, ses hem foto', 'Video, ses ve fotoresim',
    'Video, dawıs hám súwret', 'Видео, тавуш ва сурат', 'Видео, тавыс эм сурет', 'Видео, дорҕоон уонна хаартыска', 'Видео, сасӑ тата сӑнӳкерчӗк',
    'Видео, үн болгаш фото', 'Видео, ӱн паза фото', 'Видео, ӱн ле фото', 'Видео, ӱн паза фото', 'Видео, таууш эм фото')),
'İpucu: Dosyayı pencereye sürükleyip bırakarak da dönüştürebilirsiniz.': (
    'Tip: you can also drop a file onto the window to convert it.',
    'Tipp: Sie können eine Datei auch auf das Fenster ziehen, um sie zu konvertieren.',
    'Consejo: también puedes arrastrar un archivo a la ventana para convertirlo.',
    'Dica: também pode arrastar um ficheiro para a janela para o converter.',
    'Tip: u kunt ook een bestand naar het venster slepen om het te converteren.',
    'Astuce : vous pouvez aussi déposer un fichier sur la fenêtre pour le convertir.',
    'Suggerimento: puoi anche trascinare un file nella finestra per convertirlo.',
    'Совет: файл можно также перетащить в окно, чтобы конвертировать его.',
    'تلميح: يمكنك أيضًا سحب ملف إلى النافذة لتحويله',
    'Порада: файл можна також перетягнути у вікно, щоб перетворити його.',
    'İpucu: faylı pəncərəyə sürükləyib buraxaraq da çevirə bilərsiniz.',
    'Maslahat: faýly penjirä süýräp goýbermek bilen hem öwrüp bilersiňiz.',
    'Maslahat: faylni oynaga sudrab tashlab ham oʻgirishingiz mumkin.',
    'Кеңес: файлды терезеге сүйреп әкеліп те түрлендіруге болады.',
    'Кеңеш: файлды терезеге сүйрөп таштап да айландырсаңыз болот.',
    'ئەسكەرتىش: ھۆججەتنى كۆزنەككە سۆرەپ تاشلاپمۇ ئايلاندۇرالايسىز.',
    'Киңәш: файлны тәрәзәгә өстерәп китереп тә үзгәртә аласыз.',
    'Кәңәш: файлды тәҙрәгә һөйрәп килтереп тә үҙгәртә алаһығыҙ.',
    'İpucu: faylı pencereyä sürüyüp bırakarak ta çevirebilirsiniz.',
    'Tevsiye: faylnı pencerege süyrep taşlap ta çevirip olasıñız.',
    'Másláhát: fayldı aynaǵa súyrep taslap ta túrlendiriwińiz múmkin.',
    'Маслагьат: файлны терезеге сюйреп ташлап да алышдырып боласыз.',
    'Кенес: файлды терезеге суьйреп таслап та айландырып боласыз.',
    'Сүбэ: файлы түннүккэ соһон киллэрэн эмиэ кубулутуоххутун сөп.',
    'Канаш: файла чӳрече ҫине сӗтӗрсе кӗртсе те улӑштарма пултаратӑр.',
    'Сүме: файлды көзеңгеже сөөртүп кааш база өскертип болур.',
    'Сӱме: файлны кӧзенекке сӧӧрт салып даа алыстырарға полча.',
    'Јӧп: файлды кӧзнӧккӧ сӱӱртип салала база кубултып болорыгар.',
    'Кеңес: файлды кӧзенекке сӱртип салып даа айландырып аларзар.',
    'Юйретиу: файлны терезеге сюйреп атып да тюрлендирирге боллукъсуз.'),
'Video': (
    'Video', 'Video', 'Vídeo', 'Vídeo', 'Video',
    'Vidéo', 'Video', 'Видео', 'فيديو', 'Відео',
    'Video', 'Wideo', 'Video', 'Бейне', 'Видео',
    'سىن', 'Видео', 'Видео', 'Video', 'Video',
    'Video', 'Видео', 'Видео', 'Видео', 'Видео',
    'Видео', 'Видео', 'Видео', 'Видео', 'Видео'),
'Ses': (
    'Audio', 'Audio', 'Audio', 'Áudio', 'Audio',
    'Audio', 'Audio', 'Аудио', 'صوت', 'Аудіо',
    'Səs', 'Ses', 'Audio', 'Дыбыс', 'Үн',
    'ئاۋاز', 'Тавыш', 'Тауыш', 'Ses', 'Ses',
    'Dawıs', 'Тавуш', 'Тавыс', 'Дорҕоон', 'Сасӑ',
    'Үн', 'Ӱн', 'Ӱн', 'Ӱн', 'Таууш'),
'Hareketli görsel': (
    'Animated image', 'Animiertes Bild', 'Imagen animada', 'Imagem animada', 'Animatie',
    'Image animée', 'Immagine animata', 'Анимация', 'صورة متحركة', 'Анімація',
    'Animasiya', 'Hereketli surat', 'Animatsiya', 'Анимация', 'Анимация',
    'ھەرىكەتلىك رەسىم', 'Анимация', 'Анимация', 'Hareketli resim', 'Areketli resim',
    'Animaciya', 'Анимация', 'Анимация', 'Анимация', 'Анимаци',
    'Анимация', 'Анимация', 'Анимация', 'Анимация', 'Анимация'),
}

COPY = {source: dict(zip(LANGS, row)) for source, row in _ROWS.items()}


def text(tr_text, en_text):
    """Current-language text for a Turkish source; English as the last resort."""
    code = localization.language
    if code == 'tr':
        return tr_text
    catalog = localization.catalogs.get(code, {}).get(tr_text)
    if catalog and catalog != tr_text:
        return catalog
    return COPY.get(tr_text, {}).get(code) or en_text
