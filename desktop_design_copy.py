"""Prototype-only catalogs. No web or Classic catalog is changed.

Translations are draft UI copy; uncommon-language wording needs native review.
The coverage test distinguishes complete keys from linguistic approval.
"""
KEYS = ('Başlangıç','Çalışma masası','Dosya seç','Araçlar','Bağlantıdan indir',
        'Dosya dönüştür','Kurgu çalışma alanı','Kütüphane ve arşiv','Çıktı ayarları',
        'Gelişmiş ayarlar','Dosyayı buraya sürükleyin','Yerel çalışma alanı','Kaynak',
        'Video · Audio · Photo')
ROWS = {
'tr': 'Başlangıç|Çalışma masası|Dosya seç|Araçlar|Bağlantıdan indir|Dosya dönüştür|Kurgu çalışma alanı|Kütüphane ve arşiv|Çıktı ayarları|Gelişmiş ayarlar|Dosyayı buraya sürükleyin|Yerel çalışma alanı|Kaynak|Video · Ses · Fotoğraf',
'en': 'Home|Workspace|Choose file|Tools|Download from URL|Convert file|Editing workspace|Library and archive|Output settings|Advanced settings|Drop a file here|Local workspace|Source|Video · Audio · Photo',
'de': 'Start|Arbeitsbereich|Datei wählen|Werkzeuge|Von URL laden|Datei umwandeln|Schnittbereich|Bibliothek und Archiv|Ausgabeeinstellungen|Erweiterte Einstellungen|Datei hier ablegen|Lokaler Arbeitsbereich|Quelle|Video · Audio · Foto',
'es': 'Inicio|Espacio de trabajo|Elegir archivo|Herramientas|Descargar desde URL|Convertir archivo|Área de edición|Biblioteca y archivo|Ajustes de salida|Ajustes avanzados|Arrastra un archivo aquí|Espacio local|Origen|Vídeo · Audio · Foto',
'pt': 'Início|Área de trabalho|Escolher ficheiro|Ferramentas|Descarregar de URL|Converter ficheiro|Área de edição|Biblioteca e arquivo|Definições de saída|Definições avançadas|Arraste um ficheiro aqui|Área local|Origem|Vídeo · Áudio · Foto',
'nl': 'Start|Werkruimte|Bestand kiezen|Gereedschappen|Downloaden via URL|Bestand converteren|Montagewerkruimte|Bibliotheek en archief|Uitvoerinstellingen|Geavanceerde instellingen|Sleep hier een bestand|Lokale werkruimte|Bron|Video · Audio · Foto',
'fr': 'Accueil|Espace de travail|Choisir un fichier|Outils|Télécharger par URL|Convertir un fichier|Espace de montage|Bibliothèque et archives|Réglages de sortie|Réglages avancés|Déposez un fichier ici|Espace local|Source|Vidéo · Audio · Photo',
'it': 'Home|Area di lavoro|Scegli file|Strumenti|Scarica da URL|Converti file|Area di montaggio|Libreria e archivio|Impostazioni di uscita|Impostazioni avanzate|Trascina un file qui|Area locale|Sorgente|Video · Audio · Foto',
'ru': 'Главная|Рабочая область|Выбрать файл|Инструменты|Скачать по ссылке|Преобразовать файл|Область монтажа|Библиотека и архив|Параметры вывода|Дополнительные параметры|Перетащите файл сюда|Локальная рабочая область|Источник|Видео · Аудио · Фото',
'ar': 'الرئيسية|مساحة العمل|اختيار ملف|الأدوات|تنزيل من رابط|تحويل ملف|مساحة المونتاج|المكتبة والأرشيف|إعدادات الإخراج|إعدادات متقدمة|أفلت الملف هنا|مساحة عمل محلية|المصدر|فيديو · صوت · صورة',
'uk': 'Головна|Робоча область|Вибрати файл|Інструменти|Завантажити за URL|Перетворити файл|Область монтажу|Бібліотека й архів|Параметри виводу|Додаткові параметри|Перетягніть файл сюди|Локальна робоча область|Джерело|Відео · Аудіо · Фото',
'az': 'Başlanğıc|İş sahəsi|Fayl seç|Alətlər|Keçiddən yüklə|Faylı çevir|Montaj sahəsi|Kitabxana və arxiv|Çıxış parametrləri|Əlavə parametrlər|Faylı bura sürükləyin|Yerli iş sahəsi|Mənbə|Video · Səs · Foto',
'tk': 'Baş sahypa|Iş meýdany|Faýl saýla|Gurallar|Salgydan ýükle|Faýly öwür|Montaž meýdany|Kitaphana we arhiw|Çykyş sazlamalary|Giňişleýin sazlamalar|Faýly şu ýere süýräň|Ýerli iş meýdany|Çeşme|Wideo · Ses · Surat',
'uz': 'Bosh sahifa|Ish maydoni|Fayl tanlash|Vositalar|Havoladan yuklash|Faylni aylantirish|Montaj maydoni|Kutubxona va arxiv|Chiqish sozlamalari|Kengaytirilgan sozlamalar|Faylni shu yerga torting|Mahalliy ish maydoni|Manba|Video · Audio · Rasm',
'kk': 'Басты бет|Жұмыс аймағы|Файл таңдау|Құралдар|Сілтемеден жүктеу|Файлды түрлендіру|Монтаж аймағы|Кітапхана және мұрағат|Шығыс параметрлері|Қосымша параметрлер|Файлды осында сүйреңіз|Жергілікті жұмыс аймағы|Дереккөз|Бейне · Дыбыс · Фото',
'ky': 'Башкы бет|Иш аймагы|Файл тандоо|Куралдар|Шилтемеден жүктөө|Файлды өзгөртүү|Монтаж аймагы|Китепкана жана архив|Чыгыш жөндөөлөрү|Кошумча жөндөөлөр|Файлды бул жерге сүйрөңүз|Жергиликтүү иш аймагы|Булак|Видео · Үн · Сүрөт',
'ug': 'باش بەت|خىزمەت رايونى|ھۆججەت تاللاش|قوراللار|ئۇلانمىدىن چۈشۈرۈش|ھۆججەت ئايلاندۇرۇش|تەھرىرلەش رايونى|كۈتۈپخانا ۋە ئارخىپ|چىقىرىش تەڭشەكلىرى|ئالىي تەڭشەكلەر|ھۆججەتنى بۇ يەرگە سۆرەڭ|يەرلىك خىزمەت رايونى|مەنبە|سىن · ئاۋاز · سۈرەت',
'tt': 'Баш бит|Эш өлкәсе|Файл сайлау|Кораллар|Сылтамадан йөкләү|Файлны үзгәртү|Монтаж өлкәсе|Китапханә һәм архив|Чыгыш көйләүләре|Өстәмә көйләүләр|Файлны монда сөйрәгез|Җирле эш өлкәсе|Чыганак|Видео · Аваз · Фото',
'ba': 'Баш бит|Эш өлкәһе|Файл һайлау|Ҡоралдар|Һылтанманан күсереп алыу|Файлды үҙгәртеү|Монтаж өлкәһе|Китапхана һәм архив|Сығыш көйләүҙәре|Өҫтәмә көйләүҙәр|Файлды бында һөйрәгеҙ|Урындағы эш өлкәһе|Сығанаҡ|Видео · Тауыш · Фото',
'gag': 'Baş sayfa|İş eri|Fayl seç|Aletlär|Bağlantıdan indir|Faylı çevir|Montaj eri|Kitaplık hem arhiv|Çıkış ayarları|Ek ayarlar|Faylı buraya sürükleyin|Yerli iş eri|Kaynak|Video · Ses · Foto',
'crh': 'Baş saife|İş meydanı|Fayl sayla|Aletler|Bağlantıdan yükle|Faylnı çevir|Montaj meydanı|Kitaphane ve arhiv|Çıqış ayarları|Qoşma ayarlar|Faylnı mında süyrekleñiz|Yerli iş meydanı|Menba|Video · Ses · Foto',
'kaa': 'Bas bet|Jumıs maydanı|Fayl tańlaw|Qurallar|Siltemeden júklew|Fayldı ózgertiw|Montaj maydanı|Kitapxana hám arxiv|Shıǵıs sazlawları|Qosımsha sazlawlar|Fayldı usı jerge súyreń|Jergilikli jumıs maydanı|Derek|Video · Dawıs · Súwret',
'kum': 'Баш бет|Иш ер|Файл сайла|Къураллар|Байлавдан юкле|Файлны алышдыр|Монтаж ер|Китапхана ва архив|Чыгъыш кюйлеўлер|Къошумча кюйлеўлер|Файлны мунда тарт|Ерли иш ер|Къайнакъ|Видео · Аваз · Сурат',
'nog': 'Бас бет|Ис майданы|Файл сайлав|Кураллар|Силтемеден юклеў|Файлды озгертув|Монтаж майданы|Китапхана эм архив|Шыгыс сазлавлары|Косымша сазлавлар|Файлды мында тартынъыз|Ерли ис майданы|Кайнар|Видео · Тавыс · Суўрет',
'sah': 'Сүрүн сирэй|Үлэ сирэ|Файлы тал|Тэриллэр|Сигэнэн хачайдаа|Файлы уларыт|Монтаж сирэ|Библиотека уонна архив|Таһаарыы туруоруулар|Эбии туруоруулар|Файлы манна соһон киллэр|Локальнай үлэ сирэ|Источниик|Видео · Тыас · Фото',
'cv': 'Тĕп страница|Ĕҫ вырăнĕ|Файл суйла|Хатĕрсем|Каçăран тиесе ил|Файла улăштар|Монтаж вырăнĕ|Библиотека тата архив|Кăлару ĕнерлевĕсем|Хушма ĕнерлевсем|Файла кунта туртса кил|Локаллă ĕҫ вырăнĕ|Çăлкуç|Видео · Сасă · Фото',
'tyv': 'Кол арын|Ажыл оран|Файл шилиир|Херекселдер|Холбаадан чүдүрер|Файл солуур|Монтаж оран|Библиотека болгаш архив|Үндүрер тохтаадыышкыннар|Немелде тохтаадыышкыннар|Файлды мында чидип келир|Чергелиг ажыл оран|Эге|Видео · Үн · Фото',
'kjh': 'Пас парах|Тоғыс чирі|Файл талла|Пайдаланыстар|Сығдан чүкте|Файлны алыс|Монтаж чирі|Библиотека паза архив|Сығарар настройкалар|Хозым настройкалар|Файлны мында тарт|Чирдегі тоғыс чирі|Пастағ|Видео · Үн · Фото',
'alt': 'Башкы бет|Иш jери|Файл талда|Керекселдер|Колбуудан jүкте|Файлды солы|Монтаж jери|Библиотека ла архив|Чыгарар настройкалар|Кошкон настройкалар|Файлды мында тарт|Jерлик иш jери|Башталгыч|Видео · Үн · Фото',
'cjs': 'Пашқы пет|Иш чери|Файл талла|Керекселлер|Пайланыштан чүкте|Файлны алыштыр|Монтаж чери|Библиотека паза архив|Шығарар настройкалар|Қошқан настройкалар|Файлны мында тарт|Черлик иш чери|Паштағы|Видео · Үн · Фото',
'krc': 'Баш бет|Иш жер|Файл сайла|Керекле|Байламдан жюкле|Файлны алышдыр|Монтаж жер|Китапхана бла архив|Чыгъарыу къураула|Къошакъ къураула|Файлны мында тартыгъыз|Жерли иш жер|Башлам|Видео · Ауаз · Сурат',
'ja': 'ホーム|ワークスペース|ファイルを選択|ツール|URLからダウンロード|ファイルを変換|編集ワークスペース|ライブラリとアーカイブ|出力設定|詳細設定|ここにファイルをドロップ|ローカルワークスペース|ソース|動画 · 音声 · 写真',
}


def install_catalogs():
    import localization as loc
    assert set(ROWS)==set(loc.LANGUAGES)
    for code,row in ROWS.items():
        values=row.split('|')
        assert len(values)==len(KEYS),(code,len(values))
        catalog=dict(zip(KEYS,values))
        catalog['Gelişmiş ayarlar  +']=catalog['Gelişmiş ayarlar']+'  +'
        catalog['Gelişmiş ayarlar  −']=catalog['Gelişmiş ayarlar']+'  −'
        # The fixed execution view reuses the original engine action. Give its
        # idle caption the same explicit 31-locale verb as the workspace route.
        catalog['Dönüştürmeyi / Sıkıştırmayı Başlat']=catalog['Dosya dönüştür']
        loc.catalogs[code].update(catalog)
