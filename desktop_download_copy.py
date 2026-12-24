"""Preview download catalogs. Missing translations are visible, never silent.

New translations are drafts pending native-speaker review. Technical codes and
shortcut names remain invariant. Original model values and user data are untouched.
"""
from localization import RawText
KEYS=('title','res','container','video','audio','full_tab','cut_tab','auto','cuts','add','separate','joined','start','cancel','folder','ready','legacy','new_range','preview_cut','preview_output','outputs','new_output','group','cut','all_join','all_separate','update','recover','stop','empty')
ROWS={
'de':'Video laden|Auflösung|Ausgabeformat|Videocodec|Audiocodec|Ganzes Video|Videoausschnitte|Automatisch|Ausgewählte Ausschnitte|Ausschnitt hinzufügen|Einzeldateien (ZIP)|Zu einem Video verbinden|Download starten|Abbrechen|Ausgabeordner wählen|Öffentlichen HTTP/HTTPS-Videolink einfügen.|Audio / Foto / Warteschlange|Neuen Ausschnitt wählen|Ausschnitt ansehen|Ausgabe ansehen|Ausgaben|Ausgabe hinzufügen|Ausgabe|Ausschnitt|Alle verbinden|Eine Datei je Ausschnitt|Auswahl aktualisieren|Vorbereitete Downloads wiederherstellen|Stoppen|Keine Ausschnitte. Das ganze Video wird gespeichert.',
'es':'Descargar vídeo|Resolución|Formato de salida|Códec de vídeo|Códec de audio|Vídeo completo|Fragmentos|Automático|Fragmentos elegidos|Añadir fragmento|Archivos separados (ZIP)|Unir en un vídeo|Iniciar descarga|Cancelar|Elegir carpeta de salida|Pega un enlace público de vídeo HTTP/HTTPS.|Audio / Foto / Cola|Elegir otro fragmento|Ver fragmento|Ver salida|Salidas|Añadir salida|Salida|Fragmento|Unir todo|Un archivo por fragmento|Actualizar selección|Recuperar descargas preparadas|Detener|Sin fragmentos. Se guardará el vídeo completo.',
'pt':'Descarregar vídeo|Resolução|Formato de saída|Codec de vídeo|Codec de áudio|Vídeo completo|Excertos|Automático|Excertos selecionados|Adicionar excerto|Ficheiros separados (ZIP)|Unir num vídeo|Iniciar descarga|Cancelar|Escolher pasta de saída|Cole uma ligação pública de vídeo HTTP/HTTPS.|Áudio / Foto / Fila|Escolher novo excerto|Ver excerto|Ver saída|Saídas|Adicionar saída|Saída|Excerto|Unir tudo|Um ficheiro por excerto|Atualizar seleção|Recuperar descargas preparadas|Parar|Sem excertos. Será guardado o vídeo completo.',
'nl':'Video downloaden|Resolutie|Uitvoerformaat|Videocodec|Audiocodec|Hele video|Videofragmenten|Automatisch|Gekozen fragmenten|Fragment toevoegen|Losse bestanden (ZIP)|Samenvoegen tot één video|Download starten|Annuleren|Uitvoermap kiezen|Plak een openbare HTTP/HTTPS-videolink.|Audio / Foto / Wachtrij|Nieuw fragment kiezen|Fragment bekijken|Uitvoer bekijken|Uitvoerbestanden|Uitvoer toevoegen|Uitvoer|Fragment|Alles samenvoegen|Eén bestand per fragment|Selectie bijwerken|Voorbereide downloads herstellen|Stoppen|Geen fragmenten. De hele video wordt opgeslagen.',
'fr':'Télécharger une vidéo|Résolution|Format de sortie|Codec vidéo|Codec audio|Vidéo entière|Extraits vidéo|Automatique|Extraits sélectionnés|Ajouter un extrait|Fichiers séparés (ZIP)|Réunir en une vidéo|Lancer le téléchargement|Annuler|Choisir le dossier de sortie|Collez un lien vidéo HTTP/HTTPS public.|Audio / Photo / File|Choisir un nouvel extrait|Voir l’extrait|Voir la sortie|Sorties|Ajouter une sortie|Sortie|Extrait|Tout réunir|Un fichier par extrait|Actualiser la sélection|Récupérer les téléchargements préparés|Arrêter|Aucun extrait. La vidéo entière sera enregistrée.',
'it':'Scarica video|Risoluzione|Formato di uscita|Codec video|Codec audio|Video intero|Spezzoni video|Automatico|Spezzoni selezionati|Aggiungi spezzone|File separati (ZIP)|Unisci in un video|Avvia download|Annulla|Scegli cartella di uscita|Incolla un link video HTTP/HTTPS pubblico.|Audio / Foto / Coda|Scegli nuovo spezzone|Anteprima spezzone|Anteprima uscita|Uscite|Aggiungi uscita|Uscita|Spezzone|Unisci tutto|Un file per spezzone|Aggiorna selezione|Recupera download preparati|Ferma|Nessuno spezzone. Verrà salvato il video intero.',
'ru':'Скачать видео|Разрешение|Формат вывода|Видеокодек|Аудиокодек|Всё видео|Фрагменты|Автоматически|Выбранные фрагменты|Добавить фрагмент|Отдельные файлы (ZIP)|Объединить в видео|Начать загрузку|Отмена|Выбрать папку вывода|Вставьте общедоступную ссылку HTTP/HTTPS на видео.|Аудио / Фото / Очередь|Выбрать новый фрагмент|Просмотр фрагмента|Просмотр результата|Результаты|Добавить результат|Результат|Фрагмент|Объединить всё|Файл для каждого фрагмента|Обновить выбранное|Восстановить подготовленные загрузки|Остановить|Фрагментов нет. Будет сохранено всё видео.',
'uk':'Завантажити відео|Роздільність|Формат виводу|Відеокодек|Аудіокодек|Усе відео|Фрагменти|Автоматично|Вибрані фрагменти|Додати фрагмент|Окремі файли (ZIP)|Об’єднати у відео|Почати завантаження|Скасувати|Вибрати папку виводу|Вставте загальнодоступне HTTP/HTTPS-посилання на відео.|Аудіо / Фото / Черга|Вибрати новий фрагмент|Перегляд фрагмента|Перегляд результату|Результати|Додати результат|Результат|Фрагмент|Об’єднати все|Файл для кожного фрагмента|Оновити вибране|Відновити підготовлені завантаження|Зупинити|Фрагментів немає. Буде збережено все відео.',
'az':'Video yüklə|Görüntü ölçüsü|Çıxış formatı|Video kodeki|Səs kodeki|Tam video|Video hissələri|Avtomatik|Seçilmiş hissələr|Hissə əlavə et|Ayrı fayllar (ZIP)|Bir videoda birləşdir|Yükləməni başlat|Ləğv et|Çıxış qovluğunu seç|Açıq HTTP/HTTPS video keçidini yapışdırın.|Səs / Foto / Növbə|Yeni hissə seç|Hissəyə bax|Çıxışa bax|Çıxışlar|Çıxış əlavə et|Çıxış|Hissə|Hamısını birləşdir|Hər hissəyə ayrı fayl|Seçimi yenilə|Hazırlanmış yükləmələri bərpa et|Dayandır|Hissə yoxdur. Tam video saxlanacaq.',
'tk':'Wideo ýükle|Çözgüt|Çykyş formaty|Wideo kodegi|Ses kodegi|Doly wideo|Wideo bölekleri|Awtomatik|Saýlanan bölekler|Bölek goş|Aýry faýllar (ZIP)|Bir wideoda birleşdir|Ýüklemäni başlat|Ýatyr|Çykyş bukjasyny saýla|Açyk HTTP/HTTPS wideo salgysyny goýuň.|Ses / Surat / Nobat|Täze bölek saýla|Bölegi gör|Çykyşy gör|Çykyşlar|Çykyş goş|Çykyş|Bölek|Ählisini birleşdir|Her bölege aýry faýl|Saýlawy täzele|Taýýarlanan ýüklemeleri dikelt|Sakla|Bölek ýok. Doly wideo ýatda saklanar.',
'uz':'Video yuklash|Aniqlik|Chiqish formati|Video kodek|Audio kodek|To‘liq video|Video bo‘laklari|Avtomatik|Tanlangan bo‘laklar|Bo‘lak qo‘shish|Alohida fayllar (ZIP)|Bitta videoga birlashtirish|Yuklashni boshlash|Bekor qilish|Chiqish jildini tanlash|Ochiq HTTP/HTTPS video havolasini joylang.|Audio / Rasm / Navbat|Yangi bo‘lak tanlash|Bo‘lakni ko‘rish|Natijani ko‘rish|Natijalar|Natija qo‘shish|Natija|Bo‘lak|Hammasini birlashtirish|Har bo‘lakka alohida fayl|Tanlovni yangilash|Tayyor yuklamalarni tiklash|To‘xtatish|Bo‘lak yo‘q. To‘liq video saqlanadi.',
'kk':'Видео жүктеу|Ажыратымдылық|Шығыс пішімі|Видео кодек|Дыбыс кодегі|Толық видео|Видео үзінділері|Автоматты|Таңдалған үзінділер|Үзінді қосу|Бөлек файлдар (ZIP)|Бір видеоға біріктіру|Жүктеуді бастау|Болдырмау|Шығыс бумасын таңдау|Ашық HTTP/HTTPS видео сілтемесін қойыңыз.|Дыбыс / Фото / Кезек|Жаңа үзінді таңдау|Үзіндіні көру|Нәтижені көру|Нәтижелер|Нәтиже қосу|Нәтиже|Үзінді|Бәрін біріктіру|Әр үзіндіге бөлек файл|Таңдауды жаңарту|Дайын жүктеулерді қалпына келтіру|Тоқтату|Үзінді жоқ. Толық видео сақталады.',
'ky':'Видео жүктөө|Чечилиш|Чыгыш форматы|Видео кодек|Үн кодеги|Толук видео|Видео үзүндүлөрү|Автоматтык|Тандалган үзүндүлөр|Үзүндү кошуу|Өзүнчө файлдар (ZIP)|Бир видеого бириктирүү|Жүктөөнү баштоо|Жокко чыгаруу|Чыгыш папкасын тандоо|Ачык HTTP/HTTPS видео шилтемесин чаптаңыз.|Үн / Сүрөт / Кезек|Жаңы үзүндү тандоо|Үзүндүнү көрүү|Натыйжаны көрүү|Натыйжалар|Натыйжа кошуу|Натыйжа|Үзүндү|Баарын бириктирүү|Ар үзүндүгө өзүнчө файл|Тандоону жаңыртуу|Даяр жүктөөлөрдү калыбына келтирүү|Токтотуу|Үзүндү жок. Толук видео сакталат.',
'ug':'سىن چۈشۈرۈش|ئېنىقلىق|چىقىرىش فورماتى|سىن كودېكى|ئاۋاز كودېكى|تولۇق سىن|سىن بۆلەكلىرى|ئاپتوماتىك|تاللانغان بۆلەكلەر|بۆلەك قوشۇش|ئايرىم ھۆججەتلەر (ZIP)|بىر سىنغا بىرلەشتۈرۈش|چۈشۈرۈشنى باشلاش|بىكار قىلىش|چىقىرىش قىسقۇچىنى تاللاش|ئاشكارا HTTP/HTTPS سىن ئۇلانمىسىنى چاپلاڭ.|ئاۋاز / سۈرەت / ئۆچرەت|يېڭى بۆلەك تاللاش|بۆلەكنى كۆرۈش|نەتىجىنى كۆرۈش|نەتىجىلەر|نەتىجە قوشۇش|نەتىجە|بۆلەك|ھەممىنى بىرلەشتۈرۈش|ھەر بۆلەككە ئايرىم ھۆججەت|تاللاشنى يېڭىلاش|تەييار چۈشۈرۈشلەرنى ئەسلىگە كەلتۈرۈش|توختىتىش|بۆلەك يوق. تولۇق سىن ساقلىنىدۇ.',
'tt':'Видео йөкләү|Ачыклык|Чыгыш форматы|Видео кодек|Тавыш кодегы|Тулы видео|Видео өзекләре|Автоматик|Сайланган өзекләр|Өзек өстәү|Аерым файллар (ZIP)|Бер видеога берләштерү|Йөкләүне башлау|Баш тарту|Чыгыш папкасын сайлау|Ачык HTTP/HTTPS видео сылтамасын куегыз.|Тавыш / Фото / Чират|Яңа өзек сайлау|Өзекне карау|Нәтиҗәне карау|Нәтиҗәләр|Нәтиҗә өстәү|Нәтиҗә|Өзек|Барысын берләштерү|Һәр өзеккә аерым файл|Сайлауны яңарту|Әзер йөкләүләрне торгызу|Туктату|Өзек юк. Тулы видео сакланачак.',
'ba':'Видео йөкләү|Асыҡлыҡ|Сығыш форматы|Видео кодек|Тауыш кодегы|Тулы видео|Видео өҙөктәре|Автоматик|Һайланған өҙөктәр|Өҙөк өҫтәү|Айырым файлдар (ZIP)|Бер видеоға берләштереү|Йөкләүҙе башлау|Баш тартыу|Сығыш папкаһын һайлау|Асыҡ HTTP/HTTPS видео һылтанмаһын ҡуйығыҙ.|Тауыш / Фото / Сират|Яңы өҙөк һайлау|Өҙөктө ҡарау|Һөҙөмтәне ҡарау|Һөҙөмтәләр|Һөҙөмтә өҫтәү|Һөҙөмтә|Өҙөк|Барыһын берләштереү|Һәр өҙөккә айырым файл|Һайлауҙы яңыртыу|Әҙер йөкләүҙәрҙе тергеҙеү|Туҡтатыу|Өҙөк юҡ. Тулы видео һаҡланасаҡ.',
'gag':'Video indir|Çözünürlük|Çıkış formatı|Video kodeki|Ses kodeki|Bütün video|Video parçaları|Avtomatik|Seçilmiş parçalar|Parça ekle|Ayrı fayllar (ZIP)|Bir videoda birleştir|İndirmeyi başlat|Vazgeç|Çıkış papkasını seç|Açık HTTP/HTTPS video baalantısını yapıştırın.|Ses / Foto / Sıra|Yeni parça seç|Parçayı gör|Çıkışı gör|Çıkışlar|Çıkış ekle|Çıkış|Parça|Hepsini birleştir|Her parçaya ayrı fayl|Seçileni yenile|Hazır indirmeleri geri getir|Durdur|Parça yok. Bütün video kaydedilecek.',
'crh':'Video yükle|Çözünirlik|Çıqış formatı|Video kodeki|Ses kodeki|Tam video|Video parçaları|Avtomatik|Saylanğan parçalar|Parça qoş|Ayrı fayllar (ZIP)|Bir videoda birleştir|Yüklevni başlat|Vazgeç|Çıqış cilbentini sayla|Açıq HTTP/HTTPS video bağlantısını yapıştırıñız.|Ses / Foto / Nevbet|Yañı parça sayla|Parçanı kör|Çıqışnı kör|Çıqışlar|Çıqış qoş|Çıqış|Parça|Episini birleştir|Er parçağa ayrı fayl|Saylanğannı yeñile|Azır yüklevlerni tikle|Toqtat|Parça yoq. Tam video saqlanacaq.',
'kaa':'Video júklew|Anıqlıq|Shıǵıs formatı|Video kodek|Dawıs kodegi|Tolıq video|Video bólekleri|Avtomat|Tańlanǵan bólekler|Bólek qosıw|Bólek fayllar (ZIP)|Bir videoǵa birlestiriw|Júklewdi baslaw|Biykar etiw|Shıǵıs papkasın tańlaw|Ashıq HTTP/HTTPS video siltemesin qoyıń.|Dawıs / Súwret / Náwbet|Jańa bólek tańlaw|Bólekti kóriw|Nátiyjeni kóriw|Nátiyjeler|Nátiyje qosıw|Nátiyje|Bólek|Bárin birlestiriw|Hár bólekke bólek fayl|Tańlawdı jańalaw|Tayar júklemelerdi tiklew|Toqtatıw|Bólek joq. Tolıq video saqlanadı.',
'kum':'Видео юкле|Ачыкълыкъ|Чыгъыш формат|Видео кодек|Тавуш кодек|Бютюн видео|Видео кесеклер|Автомат|Сайлангъан кесеклер|Кесек къош|Айры файллар (ZIP)|Бир видеогъа бирлешдир|Юклевню башла|Баш тарт|Чыгъыш папканы сайла|Ачыкъ HTTP/HTTPS видео шилтемени къой.|Тавуш / Сурат / Невбет|Янгы кесек сайла|Кесекни къара|Натижаны къара|Натижалар|Натижа къош|Натижа|Кесек|Барысын бирлешдир|Гьар кесекге айры файл|Сайлавну янгырт|Гьазир юклевлени къайтар|Токътат|Кесек ёкъ. Бютюн видео сакъланажакъ.',
'nog':'Видео юкле|Ашыклык|Шыгыс формат|Видео кодек|Тавыс кодеги|Толы видео|Видео кесеклери|Автомат|Сайланган кесеклер|Кесек кос|Баска файллар (ZIP)|Бир видеога бирлестир|Юклевди басла|Бас тарт|Шыгыс папканы сайла|Ашык HTTP/HTTPS видео силтемесин кой.|Тавыс / Суўрет / Кезек|Янъы кесек сайла|Кесекти коьр|Натийжени коьр|Натийжелер|Натийже кос|Натийже|Кесек|Баьрисин бирлестир|Эр кесекке башка файл|Сайлавды янъарт|Аьзир юклевлерди кайтар|Токтат|Кесек йок. Толы видео сакланады.',
'sah':'Видеону хачайдаа|Быһаарыы|Таһаарыы формата|Видео кодек|Дорҕоон кодега|Толору видео|Видео быһаарыылара|Автомат|Талыллыбыт быһаарыылар|Быһаарыыны эп|Атын файллар (ZIP)|Биир видеоҕа холбоо|Хачайдыыры саҕалаа|Салҕаама|Таһаарыы паапкатын тал|Аһаҕас HTTP/HTTPS видео сигэтин ук.|Дорҕоон / Хаартыска / Уочарат|Саҥа быһаарыыны тал|Быһаарыыны көр|Түмүгү көр|Түмүктэр|Түмүгү эп|Түмүк|Быһаарыы|Барытын холбоо|Ааҕы быһаарыыга тус файл|Талыыны саҥарт|Бэлэм хачайдыылары төннөр|Тохтот|Быһаарыы суох. Толору видео хараллыа.',
'cv':'Видео туртса ил|Уҫӑмлӑх|Тухӑҫ формачӗ|Видео кодек|Сасӑ кодекӗ|Тулли видео|Видео татӑкӗсем|Автомат|Суйланӑ татӑксем|Татӑк хуш|Уйрӑм файлсем (ZIP)|Пӗр видеона пӗрлештер|Туртса илме пуҫла|Пӑрах|Тухӑҫ папкине суйла|Уҫӑ HTTP/HTTPS видео ҫӑлкуҫне ларт.|Сасӑ / Сӑн / Черет|Ҫӗнӗ татӑк суйла|Татӑка пӑх|Тухӑҫа пӑх|Тухӑҫсем|Тухӑҫ хуш|Тухӑҫ|Татӑк|Пурне те пӗрлештер|Кашни татӑка уйрӑм файл|Суйланине ҫӗнет|Хатӗр туртса илнине тавӑр|Чар|Татӑк ҫук. Тулли видео упранӗ.',
'tyv':'Видео чүкте|Тодарал|Үнүш формат|Видео кодек|Үн кодеги|Бүтүн видео|Видео кезектери|Автомат|Шилээри кезектер|Кезек кош|Тускай файлдар (ZIP)|Бир видео кылып каттыштыр|Чүктээрин эгелээ|Тудунма|Үнүш папказын шиле|Ажык HTTP/HTTPS видео холбоозун сал.|Үн / Чурук / Дугаар|Чаа кезек шиле|Кезекти көр|Үнүштү көр|Үнүштер|Үнүш кош|Үнүш|Кезек|Шуптузун каттыштыр|Кезек бүрүзүнге тускай файл|Шилээлгени чаарт|Белеткелдиг чүктелгелерни дедир ал|Доктаат|Кезек чок. Бүтүн видео кадагаланыр.',
'kjh':'Видео чүкте|Ачығлық|Сығығ форматы|Видео кодек|Үн кодегі|Пӱтӱн видео|Видео кисектері|Автомат|Талған кисектер|Кисек хос|Паза-паза файллар (ZIP)|Пір видеоға піріктір|Чүктеерге паста|Пастағдан пазын|Сығығ папказын тал|Азығ HTTP/HTTPS видео ссылказын сал.|Үн / Сурәт / Сығыр|Наа кисек тал|Кисекті кӧр|Сығығны кӧр|Сығығлар|Сығығ хос|Сығығ|Кисек|Прайзын піріктір|Кисек сайын паза файл|Талғанны наарт|Тим чүктелгелерні хайтар|Тохтат|Кисек чоғыл. Пӱтӱн видео хадағланар.',
'alt':'Видеоны jүкте|Ачыктык|Чыгыш формат|Видео кодек|Үн кодеги|Бүтүн видео|Видео кезектери|Автомат|Талдалган кезектер|Кезек кош|Башка файлдар (ZIP)|Бир видеого бириктир|Jүктеерге башта|Токтот|Чыгыш папканы талда|Ачык HTTP/HTTPS видео шилтемени сал.|Үн / Jурук / Кезек|Jаңы кезек талда|Кезекти көр|Чыгышты көр|Чыгыштар|Чыгыш кош|Чыгыш|Кезек|Бастыразын бириктир|Ар кезекке башка файл|Талдооны jаңырт|Белетенген jүктеелерди кайтар|Токтот|Кезек jок. Бүтүн видео сакталат.',
'cjs':'Видеоны чүкте|Ачыглык|Шыгыш формат|Видео кодек|Үн кодеги|Пүтүн видео|Видео кезектери|Автомат|Талган кезектер|Кезек кош|Пашка файллар (ZIP)|Пир видеога пириктир|Чүктеерге паштак|Токтат|Шыгыш папканы тал|Ачык HTTP/HTTPS видео шилтемени сал.|Үн / Чурук / Кезек|Чаңы кезек тал|Кезекти көр|Шыгышты көр|Шыгыштар|Шыгыш кош|Шыгыш|Кезек|Парын пириктир|Ар кезекке пашка файл|Талганны чаңырт|Тим чүктеелерди кайтар|Токтат|Кезек чок. Пүтүн видео сакталыр.',
'krc':'Видеону джюкле|Ачыкълыкъ|Чыгъыу формат|Видео кодек|Таууш кодеги|Бютюн видео|Видео кесеклери|Автомат|Сайланнган кесекле|Кесек къош|Айры файлла (ZIP)|Бир видеогъа бирикдир|Джюклеуню башла|Баш тарт|Чыгъыу папканы сайла|Ачыкъ HTTP/HTTPS видео джибериуню сал.|Таууш / Сурат / Кезиу|Джангы кесек сайла|Кесекге къара|Чыгъыугъа къара|Чыгъыула|Чыгъыу къош|Чыгъыу|Кесек|Барысын бирикдир|Хар кесекге айры файл|Сайлауну джангырт|Хазыр джюклеулени къайтар|Тохтат|Кесек жокъ. Бютюн видео сакъланыр.',
'ja':'動画をダウンロード|解像度|出力形式|動画コーデック|音声コーデック|動画全体|動画の区間|自動|選択した区間|区間を追加|個別ファイル (ZIP)|1本の動画に結合|ダウンロード開始|キャンセル|出力フォルダーを選択|公開されている HTTP/HTTPS 動画リンクを貼り付けてください。|音声 / 写真 / キュー|新しい区間を選択|区間をプレビュー|出力をプレビュー|出力|出力を追加|出力|区間|すべて結合|区間ごとに1ファイル|選択を更新|準備済みのダウンロードを復元|停止|区間がありません。動画全体が保存されます。',
}

CATALOGS={}
MISSING=set()
STATUS_KEYS=('processing','check','blocked','stopped','failed','source_unavailable','unavailable','saved','cancelled','preparing','local_file','duration','audio','preview','frame','required','temporary_space','ready')
STATUS_ROWS={
'de':'Verarbeitung…|Prüfen|Zugriff verweigert oder Bestätigung erforderlich|Gestoppt|Vorgang fehlgeschlagen|Quelle nicht verfügbar|Nicht verfügbar|Gespeichert|Abgebrochen|Vorbereitung…|Lokale Datei|Dauer|Ton|Vorschau|Bild|Erforderlich|Temporärer Speicherplatz|Bereit',
'es':'Procesando…|Revisar|Acceso denegado o verificación necesaria|Detenido|La operación falló|Fuente no disponible|No disponible|Guardado|Cancelado|Preparando…|Archivo local|Duración|Audio|Vista previa|Fotograma|Necesario|Espacio temporal|Listo',
'pt':'A processar…|Verificar|Acesso recusado ou verificação necessária|Parado|A operação falhou|Fonte indisponível|Indisponível|Guardado|Cancelado|A preparar…|Ficheiro local|Duração|Áudio|Pré-visualização|Fotograma|Necessário|Espaço temporário|Pronto',
'nl':'Verwerken…|Controleren|Toegang geweigerd of verificatie vereist|Gestopt|Bewerking mislukt|Bron niet beschikbaar|Niet beschikbaar|Opgeslagen|Geannuleerd|Voorbereiden…|Lokaal bestand|Duur|Geluid|Voorbeeld|Frame|Vereist|Tijdelijke opslagruimte|Gereed',
'fr':'Traitement…|Vérifier|Accès refusé ou vérification nécessaire|Arrêté|Échec de l’opération|Source indisponible|Indisponible|Enregistré|Annulé|Préparation…|Fichier local|Durée|Son|Aperçu|Image|Nécessaire|Espace temporaire|Prêt',
'it':'Elaborazione…|Controllare|Accesso negato o verifica necessaria|Fermato|Operazione non riuscita|Sorgente non disponibile|Non disponibile|Salvato|Annullato|Preparazione…|File locale|Durata|Audio|Anteprima|Fotogramma|Necessario|Spazio temporaneo|Pronto',
'ru':'Обработка…|Проверить|Доступ запрещён или требуется проверка|Остановлено|Операция не выполнена|Источник недоступен|Недоступно|Сохранено|Отменено|Подготовка…|Локальный файл|Длительность|Звук|Предпросмотр|Кадр|Требуется|Временное место|Готово',
'uk':'Обробка…|Перевірити|Доступ заборонено або потрібна перевірка|Зупинено|Операцію не виконано|Джерело недоступне|Недоступно|Збережено|Скасовано|Підготовка…|Локальний файл|Тривалість|Звук|Попередній перегляд|Кадр|Потрібно|Тимчасове місце|Готово',
'az':'İşlənir…|Yoxlayın|Giriş rədd edildi və ya təsdiq tələb olunur|Dayandırıldı|Əməliyyat alınmadı|Mənbə əlçatan deyil|Əlçatan deyil|Saxlanıldı|Ləğv edildi|Hazırlanır…|Yerli fayl|Müddət|Səs|Önizləmə|Kadr|Tələb olunur|Müvəqqəti yer|Hazır',
'tk':'Işlenýär…|Barlaň|Giriş ret edildi ýa-da tassyklama gerek|Saklandy|Amal başa barmady|Çeşme elýeterli däl|Elýeterli däl|Ýatda saklandy|Ýatyryldy|Taýýarlanýar…|Ýerli faýl|Dowamlylyk|Ses|Öňünden syn|Kadr|Gerek|Wagtlaýyn ýer|Taýýar',
'uz':'Ishlanmoqda…|Tekshiring|Kirish rad etildi yoki tasdiqlash kerak|To‘xtatildi|Amal bajarilmadi|Manba mavjud emas|Mavjud emas|Saqlandi|Bekor qilindi|Tayyorlanmoqda…|Mahalliy fayl|Davomiylik|Ovoz|Oldindan ko‘rish|Kadr|Kerak|Vaqtinchalik joy|Tayyor',
'kk':'Өңделуде…|Тексеріңіз|Кіру қабылданбады немесе растау қажет|Тоқтатылды|Әрекет орындалмады|Дереккөз қолжетімсіз|Қолжетімсіз|Сақталды|Болдырылмады|Дайындалуда…|Жергілікті файл|Ұзақтық|Дыбыс|Алдын ала қарау|Кадр|Қажет|Уақытша орын|Дайын',
'ky':'Иштелүүдө…|Текшериңиз|Кирүү четке кагылды же ырастоо керек|Токтотулду|Аракет аткарылган жок|Булак жеткиликсиз|Жеткиликсиз|Сакталды|Жокко чыгарылды|Даярдалууда…|Жергиликтүү файл|Узактык|Үн|Алдын ала көрүү|Кадр|Керек|Убактылуу орун|Даяр',
'ug':'بىر تەرەپ قىلىنىۋاتىدۇ…|تەكشۈرۈڭ|كىرىش رەت قىلىندى ياكى دەلىللەش كېرەك|توختىتىلدى|مەشغۇلات تاماملانمىدى|مەنبەنى ئىشلەتكىلى بولمايدۇ|ئىشلەتكىلى بولمايدۇ|ساقلاندى|بىكار قىلىندى|تەييارلىنىۋاتىدۇ…|يەرلىك ھۆججەت|داۋاملىشىش ۋاقتى|ئاۋاز|ئالدىن كۆرۈش|كادىر|كېرەك|ۋاقىتلىق بوشلۇق|تەييار',
'tt':'Эшкәртелә…|Тикшерегез|Керү тыелган яки раслау кирәк|Туктатылды|Гамәл үтәлмәде|Чыганак мөмкин түгел|Мөмкин түгел|Сакланды|Баш тартылды|Әзерләнә…|Җирле файл|Дәвамлылык|Тавыш|Алдан карау|Кадр|Кирәк|Вакытлы урын|Әзер',
'ba':'Эшкәртелә…|Тикшерегеҙ|Инеү тыйылған йәки раҫлау кәрәк|Туҡтатылды|Ғәмәл үтәлмәне|Сығанаҡ асылмай|Асылмай|Һаҡланды|Баш тартылды|Әҙерләнә…|Урындағы файл|Оҙонлоҡ|Тауыш|Алдан ҡарау|Кадр|Кәрәк|Ваҡытлы урын|Әҙер',
'gag':'İşlenêr…|Kontrol edin|Giriş red edildi yada doorulama lääzım|Durduruldu|İş olmadı|Kaynak açılamêêr|Kullanılamêêr|Kaydedildi|Vazgeçildi|Hazırlanêr…|Yerli fayl|Süre|Ses|Ön bakış|Kadr|Lääzım|Geçici er|Hazır',
'crh':'İşlenmekte…|Teşkeriñiz|Kiriş red etildi ya da tasdiq kerek|Toqtatıldı|Amel tamamlanmadı|Menba açılamay|Qullanılamay|Saqlanıldı|Vazgeçildi|Azırlanmaqta…|Yerli fayl|Devamlılıq|Ses|Ögden baqış|Kadr|Kerek|Muvaqqat yer|Azır',
'kaa':'Islenbekte…|Tekseriń|Kiriw biykar etildi yamasa tastıyıqlaw kerek|Toqtatıldı|Ámel orınlanbadı|Derek qoljetimsiz|Qoljetimsiz|Saqlandı|Biykar etildi|Tayarlanbaqta…|Jergilikli fayl|Dawamlılıq|Dawıs|Aldın ala kóriw|Kadr|Kerek|Waqıtsha orın|Tayar',
'kum':'Ишлене…|Терге|Гирмекге рухсат ёкъ яда тасдыкълав герек|Токътатылды|Иш битмеди|Къайнакъ ачылмай|Къолланмагъа болмай|Сакъланды|Баш тартылды|Гьазирлене…|Ерли файл|Узакълыкъ|Тавуш|Алдан къарав|Кадр|Герек|Вакътинлик ер|Гьазир',
'nog':'Ислейди…|Тексер|Киривге рухсат йок яде тастыйклав керек|Токтатылды|Ис тамамланмады|Кайнар ашылмайды|Колланмага болмайды|Сакланды|Бас тартылды|Аьзирленеди…|Ерли файл|Узаклык|Тавыс|Алдын коьрив|Кадр|Керек|Вакытша ер|Аьзир',
'sah':'Оҥоһулла турар…|Бэрэбиэркэлээ|Киирэр көҥүл суох эбэтэр бигэргэтии наада|Тохтотулунна|Үлэ бүтпэтэ|Источнигы арыйар кыах суох|Туттар кыах суох|Харалла|Салҕанна|Бэлэмнэнэр…|Локальнай билэ|Уһуна|Дорҕоон|Эрдэ көрүү|Кадр|Наада|Кэмнээх тустаах сир|Бэлэм',
'cv':'Ӗҫлет…|Тӗрӗсле|Кӗме юрамасть е ҫирӗплетмелле|Чарӑнчӗ|Ӗҫ пулмарӗ|Ҫӑлкуҫ уҫӑлмасть|Усӑ курма ҫук|Упранчӗ|Пӑрахӑҫланчӗ|Хатӗрленет…|Вырӑнти файл|Тӑршшӗ|Сасӑ|Малтан пӑхни|Кадр|Кирлӗ|Вӑхӑтлӑх вырӑн|Хатӗр',
'tyv':'Ажылдап тур…|Шинчиле|Кирерге чөпшээрел чок азы бадыткал херек|Доктааткан|Ажыл төнмээн|Дөзү аазылбас|Ажыглап болбас|Кадагалаан|Тудунмаан|Белеткеп тур…|Чергелиг файл|Узуну|Үн|Мурнады көрүш|Кадр|Херек|Түр үениң орны|Белеткелдиг',
'kjh':'Исте тур…|Тексер|Кірерге чӧп чоғыл аза чыннааны кирек|Тохтатхан|Іс тӧнмеді|Чығдағ азылбас|Тузаланарға полбас|Хадағланған|Пазылған|Тимнене тур…|Чирдегі файл|Узуны|Үн|Алнын кӧріс|Кадр|Кирек|Удурғы орын|Тим',
'alt':'Иштеп jат…|Текшер|Кирерге jӧп jок эмезе чынын тастыктаар керек|Токтодылган|Иш бӱтпеди|Баштапкы jер ачылбайт|Тузаланарга болбос|Сакталган|Токтодылган|Белетенет…|Jерлик файл|Узуны|Үн|Алдын ала кӧрӱш|Кадр|Керек|Убактылу jер|Белетенген',
'cjs':'Иштепчат…|Текшер|Кирерге чӧп чок азе текшерер керек|Токтаткан|Иш пӱтпеди|Баштапкы чер ачылбас|Тузаланарга полбас|Сакталган|Токтаткан|Тимненчат…|Чердеги файл|Узуны|Үн|Алдын кӧрӱш|Кадр|Керек|Убакыттығ чер|Тим',
'krc':'Ишленеди…|Тинт|Кирирге эркинлик жокъ неда бегитиу керек|Тохтатылды|Иш бошалмады|Башланнган жер ачылмайды|Хайырланыргъа болмайды|Сакъланды|Баш тартылды|Хазырланады…|Жерли файл|Узунлугъу|Таууш|Алдан къарау|Кадр|Керек|Убактылыкъ жер|Хазыр',
'ja':'処理中…|確認|アクセスが拒否されたか、確認が必要です|停止しました|処理に失敗しました|ソースを利用できません|利用できません|保存しました|キャンセルしました|準備中…|ローカルファイル|長さ|音声|プレビュー|フレーム|必須|一時領域|準備完了',
}
def initialize(original):
    from download_scope_copy import copy as scope_copy
    for code,index in (('tr',0),('en',1),('ar',2)):
        CATALOGS[code]={key:values[index] for key,values in original.items()}
    CATALOGS['tr']['recover']='Hazırlanmış indirmeleri kurtar'
    CATALOGS['tr']['title']='Video indir'
    CATALOGS['tr']['ready']='Video bağlantısını yapıştırın.'
    CATALOGS['en']['recover']='Recover prepared downloads'
    CATALOGS['ar']['recover']='استعادة التنزيلات المجهزة'
    for code,row in ROWS.items():
        values=row.split('|');assert len(values)==len(KEYS),(code,len(values))
        CATALOGS[code]=dict(zip(KEYS,values))
        values=STATUS_ROWS[code].split('|');assert len(values)==len(STATUS_KEYS),(code,len(values))
        s=dict(zip(STATUS_KEYS,values));c=CATALOGS[code]
        c.update(inspect=s['processing']+' · HTTP/HTTPS',busy=s['processing'],
                 invalid=s['check']+' · HTTP/HTTPS / '+c['outputs'],
                 blocked=s['blocked']+' · '+s['stopped'],error=s['failed']+' · '+s['source_unavailable'],
                 runtime='Deno (YouTube): '+s['unavailable'],locked='8K · Premium 🔒',
                 saved=s['saved'],cancelled=s['cancelled'],
                 generic_prepare=s['preparing']+' · '+s['local_file']+' · '+s['duration'],
                 bounds_help='IN ≤ t < OUT',scrub_sound=s['audio']+' · ↔',enlarge='+ / − · '+s['preview'],
                 frame_loading=s['preparing']+' · '+s['frame'],frame_error=s['frame']+' · '+s['preview']+': '+s['unavailable'],
                 approximate='≈ '+s['preview'],prepare=s['preparing']+' · Video',
                 player_error=s['preview']+': '+s['unavailable']+' · libVLC '+s['required'],
                 disk=s['temporary_space']+' ≥ 2 GB · '+s['required'],prepared=s['preview']+': '+s['ready'],
                 # Audio-only source / nothing downloadable: composed from reviewed words only.
                 audio_only=s['audio']+' · '+c['outputs']+': MP3 / WAV / FLAC / AAC',
                 no_media=s['source_unavailable'])
    from download_resolve_copy import KEYS as RESOLVE_KEYS, RESOLVE
    for code,values in RESOLVE.items():   # Resolve button (tr/en/ar come from the panel itself)
        if code in CATALOGS:CATALOGS[code].update(zip(RESOLVE_KEYS,values))
    import site_support
    for code,catalog in CATALOGS.items():catalog.update(site_support.rows(code))
    for code,catalog in CATALOGS.items():
        catalog['full_tab']=scope_copy(code)['whole']
        catalog['cut_tab']=scope_copy(code)['cuts']
        catalog.setdefault('fps','FPS')
        catalog.setdefault('whole',catalog['full_tab'])
        # Language-independent transport notation, not English fallback text.
        for key,value in {'first':'|◀ · Home','last':'▶| · End','back_second':'−1 s · Ctrl+←','next_second':'+1 s · Ctrl+→','back_frame':'|◀ · ←','next_frame':'▶| · →','play':'▶ / Ⅱ · Space','mute':'♪ / ×','zoom':'Ctrl + ↕ : +/− • Shift + ↕ : ↔'}.items():catalog.setdefault(key,value)

def lookup(key,code=None):
    import localization as loc
    code=code or loc.language
    value=CATALOGS.get(code,{}).get(key)
    if value:return RawText(value)
    MISSING.add((code,key))
    return RawText(f'[EN · {code}:{key}] '+CATALOGS['en'].get(key,key))

def install(workspace):
    import desktop_url_panel as module
    initialize(module.TEXT)
    # Navigation tooltips captured the original function during construction.
    # Keep that callable's identity so those closures also get the new catalog.
    module._preview_text_lookup=lookup
    panel=workspace.app.public_url_panel
    panel.fit_shell(None)
    # One existing unlabeled recovery action bypassed the module dictionary.
    for child in panel.body.winfo_children():
        if getattr(child,'_source_text',{}).get('text')=='Hazırlanmış indirmeleri kurtar':
            panel.text_widgets.append((child,'recover'))
    panel._preview_locale=panel.bound_language
    refresh(workspace)

def refresh(workspace):
    import localization as loc
    panel=workspace.app.public_url_panel
    old=getattr(panel,'_preview_locale',panel.bound_language)
    old_auto=str(lookup('auto',old));new_auto=str(lookup('auto'))
    for key,var in panel.vars.items():
        if var.get()==old_auto:var.set(new_auto)
        panel.menus[key].configure(values=[new_auto if v==old_auto else v for v in panel.menus[key].cget('values')])
    for widget,key in panel.text_widgets:
        if widget.winfo_exists():widget.configure(text=lookup(key))
    if not panel.metadata and not panel.operation:panel.status.configure(text=lookup('ready'))
    from unified_download_ui import refresh as refresh_asset_copy
    refresh_asset_copy(panel)
    panel.bound_language=loc.language;panel._preview_locale=loc.language
    panel.refresh_lists()

_widths={}
def text_width(widget):
    """Font measurement of a caption; the 450 ms pass asks for the same ones forever."""
    font=widget.cget('font');text=str(widget.cget('text'))
    key=(font.cget('family'),font.cget('size'),font.cget('weight'),text)
    if key not in _widths:
        if len(_widths)>500:_widths.clear()
        _widths[key]=font.measure(text)
    return _widths[key]

def wrap_label(button,pixels):
    label=button._text_label
    if str(label.cget('wraplength'))!=str(pixels):label.configure(wraplength=pixels)

def fit_controls(workspace):
    """Allow complete localized labels to wrap without pushing adjacent columns."""
    import math
    import localized_widgets as ctk
    panel=workspace.app.public_url_panel
    panel.fit_shell(None)
    for widget,key in panel.text_widgets:
        if not widget.winfo_exists():continue
        if not widget.winfo_manager():continue  # hidden until needed (e.g. recovery)
        if isinstance(widget,ctk.CTkButton):
            if widget in panel.tab_buttons:
                continue  # sized together with audio/image modes below
            scale=widget._get_widget_scaling()
            parent=widget.master
            peers=[p for p in parent.winfo_children() if isinstance(p,ctk.CTkButton) and p.winfo_manager()==widget.winfo_manager()]
            available=max(240,parent.winfo_width()/scale)
            count=max(1,len(peers))
            if widget.winfo_manager()=='grid':cap=max(90,(available-32)/count)
            elif widget.pack_info().get('fill')=='x':cap=max(120,available-24)
            else:cap=max(90,min(260,available/count-14))
            width=min(cap,max(130,text_width(widget)+24))
            lines=max(1,math.ceil(text_width(widget)/max(60,width-24)))
            height=max(40,lines*20+12)
            if widget.cget('width')!=width or widget.cget('height')!=height:widget.configure(width=width,height=height)
            wrap_label(widget,round((width-20)*scale))
        elif isinstance(widget,ctk.CTkLabel) and widget.master in panel.option_cells:
            widget.configure(wraplength=max(80,widget.master.winfo_width()/widget._get_widget_scaling()-24))

    # Content-sized, centered selector: the surrounding workspace may grow,
    # but a mode button never becomes a half-window-wide action.
    buttons=panel.tab_buttons
    scale=panel._get_widget_scaling()
    available=max(160,panel.body.winfo_width()/scale-16)
    preferred=max(160,max(text_width(b)/scale+32 for b in buttons))
    width=min(180,preferred,max(72,available/2-8))
    heights=[]
    for button in buttons:
        measure=text_width(button)/scale
        lines=max(1,math.ceil(measure/max(40,width-24)))
        heights.append(max(44,lines*22+16))
    height=max(heights)
    for button in buttons:
        if button.cget('width')!=width or button.cget('height')!=height:
            button.configure(width=width,height=height)
        wrap_label(button,round((width-24)*scale))
    panel.outputs_ui.layout()
