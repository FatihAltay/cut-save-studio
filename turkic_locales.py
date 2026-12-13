"""Modern-only catalog registry. Coverage is declared, never inferred from a label.

Codes follow ISO 639 / IANA; script choices are explicit. These initial catalogs
are partial and need native-speaker review. Untranslated messages fall back to
English, including parameterized messages, without translating user data.
"""
LANGUAGES = {
    'az': ('AZ', 'Azərbaycanca', 'Azerbaijani', 'Latn'),
    'tk': ('TK', 'Türkmençe', 'Turkmen', 'Latn'),
    'uz': ('UZ', 'Oʻzbekcha', 'Uzbek', 'Latn'),
    'kk': ('KK', 'Қазақша', 'Kazakh', 'Cyrl'),
    'ky': ('KY', 'Кыргызча', 'Kyrgyz', 'Cyrl'),
    'ug': ('UG', 'ئۇيغۇرچە', 'Uyghur', 'Arab'),
    'tt': ('TT', 'Татарча', 'Tatar', 'Cyrl'),
    'ba': ('BA', 'Башҡортса', 'Bashkir', 'Cyrl'),
    'gag': ('GAG', 'Gagauzça', 'Gagauz', 'Latn'),
    'crh': ('CRH', 'Qırımtatarca', 'Crimean Tatar', 'Latn'),
    'kaa': ('KAA', 'Qaraqalpaqsha', 'Karakalpak', 'Latn'),
    'kum': ('KUM', 'Къумукъ тил', 'Kumyk', 'Cyrl'),
    'nog': ('NOG', 'Ногай тили', 'Nogai', 'Cyrl'),
    'sah': ('SAH', 'Саха тыла', 'Sakha / Yakut', 'Cyrl'),
    'cv': ('CV', 'Чӑвашла', 'Chuvash', 'Cyrl'),
    'tyv': ('TYV', 'Тыва дыл', 'Tuvan', 'Cyrl'),
    'kjh': ('KJH', 'Хакас тілі', 'Khakas', 'Cyrl'),
    'alt': ('ALT', 'Алтай тил', 'Southern Altai', 'Cyrl'),
    'cjs': ('CJS', 'Шор тили', 'Shor', 'Cyrl'),
    'krc': ('KRC', 'Къарачай-малкъар тил', 'Karachay-Balkar', 'Cyrl'),
}

# High-frequency UI vocabulary only. Less certain languages intentionally use
# the reviewed-source fallback until translation review; no Turkish masquerade.
KEYS = ('Ayarlar', 'Genel', 'İndirme', 'Gelişmiş', 'Kaydet', 'İptal', 'Kapat',
        'Sil', 'Ekle', 'Video Ekle', 'Kurgu', 'Klasör', 'Dil ara', 'Kalite',
        'Başlat', 'Duraklat', 'Devam et', 'Yeniden dene', 'Sadece Ses', 'Sadece Fotoğraf')
VOCABULARY = {
 'az': ('Parametrlər','Ümumi','Yükləmə','Əlavə','Saxla','Ləğv et','Bağla','Sil','Əlavə et','Video əlavə et','Montaj','Qovluq','Dil axtar','Keyfiyyət','Başlat','Fasilə ver','Davam et','Yenidən cəhd et','Yalnız səs','Yalnız foto'),
 'tk': ('Sazlamalar','Umumy','Ýüklemek','Giňişleýin','Ýatda sakla','Ýatyr','Ýap','Poz','Goş','Wideo goş','Montaž','Bukja','Dil gözle','Hil','Başlat','Saklat','Dowam et','Täzeden synanyş','Diňe ses','Diňe surat'),
 'uz': ('Sozlamalar','Umumiy','Yuklab olish','Kengaytirilgan','Saqlash','Bekor qilish','Yopish','Oʻchirish','Qoʻshish','Video qoʻshish','Montaj','Jild','Til qidirish','Sifat','Boshlash','Pauza','Davom etish','Qayta urinish','Faqat audio','Faqat rasm'),
 'kk': ('Баптаулар','Жалпы','Жүктеп алу','Кеңейтілген','Сақтау','Болдырмау','Жабу','Жою','Қосу','Бейне қосу','Монтаж','Қалта','Тілді іздеу','Сапа','Бастау','Кідірту','Жалғастыру','Қайталап көру','Тек дыбыс','Тек сурет'),
 'ky': ('Жөндөөлөр','Жалпы','Жүктөп алуу','Кеңейтилген','Сактоо','Жокко чыгаруу','Жабуу','Өчүрүү','Кошуу','Видео кошуу','Монтаж','Папка','Тил издөө','Сапат','Баштоо','Тыныгуу','Улантуу','Кайра аракет кылуу','Үн гана','Сүрөт гана'),
 'ug': ('تەڭشەكلەر','ئادەتتىكى','چۈشۈرۈش','ئالىي','ساقلاش','بىكار قىلىش','تاقاش','ئۆچۈرۈش','قوشۇش','سىن قوشۇش','تەھرىرلەش','قىسقۇچ','تىل ئىزدەش','سۈپەت','باشلاش','ۋاقىتلىق توختىتىش','داۋاملاشتۇرۇش','قايتا سىناش','پەقەت ئاۋاز','پەقەت رەسىم'),
 'tt': ('Көйләүләр','Гомуми','Йөкләп алу','Өстәмә','Саклау','Баш тарту','Ябу','Бетерү','Өстәү','Видео өстәү','Монтаж','Папка','Тел эзләү','Сыйфат','Башлау','Туктатып тору','Дәвам итү','Кабатлап карау','Тавыш кына','Рәсем генә'),
 'ba': ('Көйләүҙәр','Дөйөм','Йөкләп алыу','Өҫтәмә','Һаҡлау','Баш тартыу','Ябыу','Юйыу','Өҫтәү','Видео өҫтәү','Монтаж','Папка','Тел эҙләү','Сифат','Башлау','Туҡтатып тороу','Дауам итеү','Ҡабатлап ҡарау','Тауыш ҡына','Һүрәт кенә'),
}

# AI-authored slogans: native-speaker semantic review remains required.
# Cut = media editing; save = file/work storage; create = creative media.
SLOGANS = {'az': 'Kəs, saxla, yarat', 'tk': 'Kes, ýatda sakla, döret', 'uz': 'Kes, saqla, yarat', 'kk': 'Қиып ал, сақта, жаса', 'ky': 'Кес, сакта, жарат', 'ug': 'كېسىڭ، ساقلاڭ، ئىجاد قىلىڭ', 'tt': 'Кис, сакла, иҗат ит', 'ba': 'Киҫ, һаҡла, ижад ит', 'gag': 'Kes, kaydet, yarat', 'crh': 'Kes, saqla, yarat', 'kaa': 'Kes, saqla, jarat', 'kum': 'Кес, сакъла, ярат', 'nog': 'Кес, сакла, ярат', 'sah': 'Быс, харай, ай', 'cv': 'Кас, упра, пултар', 'tyv': 'Кес, кадагала, чогаат', 'kjh': 'Кис, хадағла, чарат', 'alt': 'Кес, кадагала, јарат', 'cjs': 'Кес, хадағла, чарат', 'krc': 'Кес, сакъла, жарат'}

WORKSPACE_KEYS = ('MEDYA BAĞLANTISI (URL)', 'MEDYA TÜRÜ', 'ÇÖZÜNÜRLÜK',
 'VİDEO FORMATI', 'SES FORMATI', 'İndirmeyi Başlat', 'Bağlantıyı yapıştır',
 'Kütüphane & Arşiv', 'Henüz bir dosya seçilmedi', 'HEDEF FORMAT',
 'DÖNÜŞTÜRÜLECEK KATEGORİ', 'Video Dönüştür', 'Ses Dönüştür',
 'Video → Fotoğraf', 'Kesit Ekle', 'Kesit sırası', 'Hazır', 'Kapalı', 'Etkin', 'İşlemi İptal Et')
WORKSPACE = {
 'az': ('MEDİA KEÇİDİ (URL)','MEDİA NÖVÜ','GÖRÜNTÜ ÖLÇÜSÜ','VİDEO FORMATI','SƏS FORMATI','Yükləməyə başla','Keçidi yapışdır','Kitabxana və tarixçə','Hələ fayl seçilməyib','ÇIXIŞ FORMATI','ÇEVİRMƏ KATEQORİYASI','Videonu çevir','Səsi çevir','Video → Foto','Fraqment əlavə et','Fraqment sırası','Hazır','Söndürülüb','Aktiv','Əməliyyatı ləğv et'),
 'tk': ('MEDIA SALGYSY (URL)','MEDIA GÖRNÜŞI','DURUMLYLYK','WIDEO FORMATY','SES FORMATY','Ýüklemäge başla','Salgyny goý','Kitaphana we taryh','Entek faýl saýlanmady','ÇYKYŞ FORMATY','ÖWÜRME KATEGORIÝASY','Wideony öwür','Sesi öwür','Wideo → Surat','Bölek goş','Bölekleriň tertibi','Taýýar','Öçürilen','Işjeň','Amaly ýatyr'),
 'uz': ('MEDIA HAVOLASI (URL)','MEDIA TURI','TASVIR OʻLCHAMI','VIDEO FORMATI','AUDIO FORMATI','Yuklab olishni boshlash','Havolani joylash','Kutubxona va tarix','Hali fayl tanlanmagan','CHIQISH FORMATI','OʻGIRISH TOIFASI','Videoni oʻgirish','Audioni oʻgirish','Video → Rasm','Lavha qoʻshish','Lavhalar tartibi','Tayyor','Oʻchirilgan','Faol','Amalni bekor qilish'),
 'kk': ('МЕДИА СІЛТЕМЕСІ (URL)','МЕДИА ТҮРІ','АЖЫРАТЫМДЫЛЫҚ','БЕЙНЕ ПІШІМІ','ДЫБЫС ПІШІМІ','Жүктеп алуды бастау','Сілтемені қою','Кітапхана және тарих','Файл әлі таңдалмаған','ШЫҒЫС ПІШІМІ','ТҮРЛЕНДІРУ САНАТЫ','Бейнені түрлендіру','Дыбысты түрлендіру','Бейне → Сурет','Үзінді қосу','Үзінділер реті','Дайын','Өшірулі','Белсенді','Әрекеттен бас тарту'),
 'ky': ('МЕДИА ШИЛТЕМЕСИ (URL)','МЕДИА ТҮРҮ','ЧЕЧИЛИШ','ВИДЕО ФОРМАТЫ','ҮН ФОРМАТЫ','Жүктөөнү баштоо','Шилтемени коюу','Китепкана жана тарых','Файл тандала элек','ЧЫГУУ ФОРМАТЫ','АЙЛАНДЫРУУ КАТЕГОРИЯСЫ','Видеону айландыруу','Үндү айландыруу','Видео → Сүрөт','Үзүндү кошуу','Үзүндүлөрдүн ирети','Даяр','Өчүк','Активдүү','Аракетти жокко чыгаруу'),
 'ug': ('مېدىيا ئۇلانمىسى (URL)','مېدىيا تۈرى','ئېنىقلىق','سىن فورماتى','ئاۋاز فورماتى','چۈشۈرۈشنى باشلاش','ئۇلانمىنى چاپلاش','كۈتۈپخانا ۋە تارىخ','تېخى ھۆججەت تاللانمىدى','چىقىرىش فورماتى','ئايلاندۇرۇش تۈرى','سىننى ئايلاندۇرۇش','ئاۋازنى ئايلاندۇرۇش','سىن → رەسىم','بۆلەك قوشۇش','بۆلەكلەر تەرتىپى','تەييار','ئېتىك','ئاكتىپ','مەشغۇلاتنى بىكار قىلىش'),
 'tt': ('МЕДИА СЫЛТАМАСЫ (URL)','МЕДИА ТӨРЕ','АЧЫКЛЫК','ВИДЕО ФОРМАТЫ','ТАВЫШ ФОРМАТЫ','Йөкләүне башлау','Сылтаманы кую','Китапханә һәм тарих','Файл әле сайланмаган','ЧЫГЫШ ФОРМАТЫ','ҮЗГӘРТҮ ТӨРЕ','Видеоны үзгәртү','Тавышны үзгәртү','Видео → Рәсем','Өзек өстәү','Өзекләр тәртибе','Әзер','Сүндерелгән','Актив','Гамәлдән баш тарту'),
 'ba': ('МЕДИА ҺЫЛТАНМАҺЫ (URL)','МЕДИА ТӨРӨ','АСЫҠЛЫҠ','ВИДЕО ФОРМАТЫ','ТАУЫШ ФОРМАТЫ','Йөкләүҙе башлау','Һылтанманы ҡуйыу','Китапхана һәм тарих','Файл һайланмаған','СЫҒЫШ ФОРМАТЫ','ҮҘГӘРТЕҮ ТӨРӨ','Видеоны үҙгәртеү','Тауышты үҙгәртеү','Видео → Һүрәт','Өҙөк өҫтәү','Өҙөктәр тәртибе','Әҙер','Һүндерелгән','Әүҙем','Ғәмәлдән баш тартыу'),
}

def full_catalog(code):
    """locales/turkic/<code>.json: complete UI catalog, Turkish source -> text (needs native review)."""
    import json
    from runtime_paths import asset
    try:
        return json.loads((asset('locales') / 'turkic' / (code + '.json')).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}

def catalog(code):
    result = full_catalog(code)
    result.update(zip(KEYS, VOCABULARY.get(code, ())))
    result.update(zip(WORKSPACE_KEYS,WORKSPACE.get(code,())))
    if code in SLOGANS: result['Cut, save, create'] = SLOGANS[code]
    return result

def status(code):
    if full_catalog(code): return 'complete / native review needed'
    return 'partial / review needed' if code in VOCABULARY else 'translation pending'
