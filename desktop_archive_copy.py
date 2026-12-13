"""Opt-in archive display vocabulary; draft translations never rewrite records."""
ROWS={
'az':'Kitabxana və arxiv|Faylı göstər|Saxlanmış ayarlar|Vəziyyəti yoxla|Seçilmiş qeydləri sil|Kitabxana hazırdır|Fayl tapılmadı|Hündürlüyü sıfırla|Hündürlüyü dəyişmək üçün sürüşdürün|Tamamlanan əməliyyatlar burada görünür.',
'tk':'Kitaphana we arhiw|Faýly görkez|Saklanan sazlamalar|Ýagdaýy barla|Saýlanan ýazgylary aýyr|Kitaphana taýýar|Faýl tapylmady|Beýikligi dikelt|Beýikligi üýtgetmek üçin süýşüriň|Tamamlanan işler şu ýerde görkezilýär.',
'uz':'Kutubxona va arxiv|Faylni ko‘rsat|Saqlangan sozlamalar|Holatni tekshir|Tanlangan yozuvlarni o‘chir|Kutubxona tayyor|Fayl topilmadi|Balandlikni tikla|Balandlikni o‘zgartirish uchun torting|Tugallangan amallar shu yerda ko‘rinadi.',
'kk':'Кітапхана және мұрағат|Файлды көрсету|Сақталған баптаулар|Күйін тексеру|Таңдалған жазбаларды жою|Кітапхана дайын|Файл табылмады|Биіктікті қалпына келтіру|Биіктікті өзгерту үшін сүйреңіз|Аяқталған әрекеттер осында көрсетіледі.',
'ky':'Китепкана жана архив|Файлды көрсөтүү|Сакталган жөндөөлөр|Абалды текшерүү|Тандалган жазууларды өчүрүү|Китепкана даяр|Файл табылган жок|Бийиктикти калыбына келтирүү|Бийиктикти өзгөртүү үчүн сүйрөңүз|Аяктаган иштер бул жерде көрсөтүлөт.',
'ug':'ئامبار ۋە ئارخىپ|ھۆججەتنى كۆرسەت|ساقلانغان تەڭشەكلەر|ھالەتنى تەكشۈر|تاللانغان خاتىرىلەرنى ئۆچۈر|ئامبار تەييار|ھۆججەت تېپىلمىدى|ئېگىزلىكنى ئەسلىگە كەلتۈر|ئېگىزلىكنى ئۆزگەرتىش ئۈچۈن سۆرەڭ|تاماملانغان مەشغۇلاتلار بۇ يەردە كۆرۈنىدۇ.',
'tt':'Китапханә һәм архив|Файлны күрсәтү|Сакланган көйләүләр|Хәләтне тикшерү|Сайланган язмаларны бетерү|Китапханә әзер|Файл табылмады|Биеклекне кайтару|Биеклекне үзгәртү өчен сөйрәгез|Тәмамланган эшләр монда күрсәтелә.',
'ba':'Китапхана һәм архив|Файлды күрһәтеү|Һаҡланған көйләүҙәр|Хәләтте тикшереү|Һайланған яҙмаларҙы бөтөрөү|Китапхана әҙер|Файл табылманы|Бейеклекте ҡайтарыу|Бейеклекте үҙгәртеү өсөн һөйрәгеҙ|Тамамланған эштәр бында күрһәтелә.',
'gag':'Kitaplık hem arhiv|Faylı göster|Saklı ayarlar|Durumu kontrol et|Seçili kayıtları sil|Kitaplık hazır|Fayl bulunmadı|Üüseklǟ geri getir|Üüseklǟ diiştirmää çekin|Bitirilmiş işler burada görünär.',
'crh':'Kitaphane ve arhiv|Faylnı köster|Saqlanğan ayarlar|Vaziyetni teşker|Saylanğan qaydlarnı sil|Kitaphane azır|Fayl tapılmadı|Yükseklikni qaytar|Yükseklikni deñiştirmek içün süyrekleñiz|Tamamlanğan işler mında kösterile.',
'kaa':'Kitapxana hám arxiv|Fayldı kórsetiw|Saqlanǵan sazlamalar|Jaǵdaydı tekseriw|Tańlanǵan jazıwlardı óshiriw|Kitapxana tayar|Fayl tabılmadı|Biyiklikti tiklew|Biyiklikti ózgertiw ushın tartıń|Pitken jumıslar usı jerde kórsetiledi.',
'kum':'Китапхана ва архив|Файлны гёрсет|Сакълангъан кюйлеўлер|Гьалны текшер|Сайлангъан язывланы тайдыр|Китапхана гьазир|Файл табулмады|Бийикликни къайтар|Бийикликни алышдырмакъ учун тарт|Битген ишлер мунда гёрсетиле.',
'nog':'Китапхана эм архив|Файлды коьрсет|Сакъланган куйлеўлер|Халды тексер|Сайланган язувларды оьшир|Китапхана аьзир|Файл табылмады|Бийикликти къайтар|Бийикликти оьзгертпек ушын тарт|Биткен ислер мында коьрсетиледи.',
'sah':'Библиотека уонна архив|Файлы көрдөр|Бигэргэтиллибит туруоруулар|Туругун бэрэбиэркэлээ|Талыллыбыт суруктары сот|Библиотека бэлэм|Файл көстүбэтэ|Үрдүгүн төнүннэр|Үрдүгүн уларытарга соһут|Бүппүт үлэлэр манна көстөллөр.',
'cv':'Библиотека тата архив|Файла кӑтарт|Упраннӑ настройкӑсем|Лару-тӑрӑва тӗрӗсле|Суйланӑ ҫырӑвсене пӗтер|Библиотека хатӗр|Файл тупӑнмарӗ|Ҫӳллӗшне тавӑр|Ҫӳллӗшне улӑштарма туртӑр|Пӗтнӗ ӗҫсем кунта курӑнаҫҫӗ.',
'tyv':'Библиотека болгаш архив|Файлды көргүзер|Кадагалаан таарыштыргалар|Байдалды хынаар|Шилээн бижиктерни өжүрер|Библиотека белен|Файл тыптынмаан|Бедикти эгидер|Бедикти өскерилдирерге чүдүңер|Төгериктеген ажылдар мында көрүнүр.',
'kjh':'Библиотека паза архив|Файлны кӧзiдерге|Хадалған настройкалар|Туруғны тӗстирерге|Талланған чазығларны чоғалтарға|Библиотека тим|Файл табылбаан|Пӧзiктiгiн нандырарға|Пӧзiктiгiн алызырар ӱчӱн тартынар|Тӱгенген тоғыстар мында кӧрiнче.',
'alt':'Библиотека ла архив|Файлды кӧргӱзер|Кадагаланган башкарарулар|Турушты текшерер|Талдалган бичиктерди ӧчӱрер|Библиотека белен|Файл табылбады|Бийикти кайтарар|Бийикти алмаштырарга тарт|Бӱткен иштер мында кӧрӱнер.',
'cjs':'Библиотека паза архив|Файлны кӧргӱзер|Сақталған настройкалар|Турушту текшерер|Талланған чазығларны ӧчӱрер|Библиотека белен|Файл табылбады|Пӧзикти қайтарар|Пӧзикти алмаштырарға тарт|Пӱткен иштер мында кӧрӱнер.',
'krc':'Китапхана бла архив|Файлны кёргюз|Сакъланнган тюзетиуле|Болумну тинт|Сайланнган жазыуланы кетер|Китапхана хазыр|Файл табылмады|Бийикликни къайтар|Бийикликни алышдырыр ючюн тарт|Бошалгъан ишле мында кёргюзюледиле.'}
KEYS=('Kütüphane & Arşiv','Dosyayı Göster','Ön Ayara Geri Git','Durumu Doğrula','Seçilen Kayıtları Temizle','Kütüphaneniz hazır','Kaynak dosya bulunamadı','Sekme Uzunluğunu Sıfırla','Yüksekliği ayarlamak için sürükleyin','Tamamlanan işlemler burada görünür. Dosyalarınıza ve kayıtlı ayarlarınıza buradan ulaşabilirsiniz.')
def install():
    import localization as loc
    from desktop_download_copy import CATALOGS,STATUS_KEYS,STATUS_ROWS
    for code,row in ROWS.items():
        values=row.split('|');assert len(values)==len(KEYS),code
        c=loc.catalogs[code];c.update(zip(KEYS,values));d=CATALOGS[code];s=dict(zip(STATUS_KEYS,STATUS_ROWS[code].split('|')))
        c.update({'Kesitler · {0}':d['cuts']+' · {0}','İndirildi':d['saved'],'İptal Edildi':d['cancelled'],'İşlem iptal edildi':d['cancelled'],'İşlem Başarısız Oldu':s['failed'],'[Silindi / Taşındı]':values[6],'{0} · {1}\nİşlem süresi: {2}':'{0} · {1}\n'+s['duration']+': {2}','Tür: {0} | Boyut: {1} | Süre: {2}':'{0} | {1} | '+s['duration']+': {2}','Doğal Ses':d['audio'],'{0} sa':'{0} h','{0} dk':'{0} min','{0} sn':'{0} s'})
    missing={'de':'Quelldatei nicht gefunden','es':'No se encontró el archivo de origen','pt':'Ficheiro de origem não encontrado','nl':'Bronbestand niet gevonden','fr':'Fichier source introuvable','it':'File sorgente non trovato','ru':'Исходный файл не найден','uk':'Вихідний файл не знайдено'}
    for code,value in missing.items():loc.catalogs[code]['Kaynak dosya bulunamadı']=value
