"""Puzzle and 3D-print strings (Turkish source -> 10 main languages).

Order of each tuple: en, de, es, pt, nl, fr, it, ru, ar, uk. Merged by
development/merge_puzzle_locales.py together with the Turkic file; entries a
catalog already has (e.g. 'Açık', 'Koyu') are kept as they are.
"""
LANGS = ('en', 'de', 'es', 'pt', 'nl', 'fr', 'it', 'ru', 'ar', 'uk')

T = {
'Puzzle çıktısı': ('Puzzle output', 'Puzzle-Ausgabe', 'Salida de puzle', 'Saída de quebra-cabeça', 'Puzzeluitvoer', 'Sortie puzzle', 'Output puzzle', 'Вывод пазла', 'إخراج أحجية', 'Вивід пазла'),
'Parça sayısı': ('Number of pieces', 'Anzahl der Teile', 'Número de piezas', 'Número de peças', 'Aantal stukjes', 'Nombre de pièces', 'Numero di pezzi', 'Число деталей', 'عدد القطع', 'Кількість деталей'),
'Çizgi rengi': ('Line colour', 'Linienfarbe', 'Color de línea', 'Cor da linha', 'Lijnkleur', 'Couleur des lignes', 'Colore delle linee', 'Цвет линий', 'لون الخطوط', 'Колір ліній'),
'Açık': ('Light', 'Hell', 'Claro', 'Claro', 'Licht', 'Clair', 'Chiaro', 'Светлый', 'فاتح', 'Світлий'),
'Koyu': ('Dark', 'Dunkel', 'Oscuro', 'Escuro', 'Donker', 'Sombre', 'Scuro', 'Тёмный', 'داكن', 'Темний'),
'Şekli değiştir': ('Change shape', 'Form ändern', 'Cambiar forma', 'Mudar formato', 'Vorm wijzigen', 'Changer la forme', 'Cambia forma', 'Изменить форму', 'تغيير الشكل', 'Змінити форму'),
'{0} × {1} = {2} parça': ('{0} × {1} = {2} pieces', '{0} × {1} = {2} Teile', '{0} × {1} = {2} piezas', '{0} × {1} = {2} peças', '{0} × {1} = {2} stukjes', '{0} × {1} = {2} pièces', '{0} × {1} = {2} pezzi', '{0} × {1} = {2} дет.', '{0} × {1} = {2} قطعة', '{0} × {1} = {2} дет.'),
'Yazdırıp çizgilerden keserek kendi yapbozunuzu yapın.': (
 'Print it and cut along the lines to make your own jigsaw puzzle.',
 'Drucken und an den Linien ausschneiden – fertig ist Ihr eigenes Puzzle.',
 'Imprímalo y recorte por las líneas para hacer su propio puzle.',
 'Imprima e recorte pelas linhas para fazer seu próprio quebra-cabeça.',
 'Print het en knip langs de lijnen voor je eigen legpuzzel.',
 'Imprimez-le et découpez le long des lignes pour faire votre propre puzzle.',
 'Stampalo e taglia lungo le linee per creare il tuo puzzle.',
 'Распечатайте и разрежьте по линиям — получится ваш собственный пазл.',
 'اطبعها وقصّها على الخطوط لتصنع أحجيتك الخاصة.',
 'Надрукуйте й розріжте по лініях — вийде ваш власний пазл.'),
'3D yazıcı dosyası da kaydet (STL)': ('Also save a 3D printer file (STL)', 'Zusätzlich 3D-Druckdatei speichern (STL)', 'Guardar también archivo para impresora 3D (STL)', 'Salvar também arquivo para impressora 3D (STL)', 'Ook 3D-printerbestand opslaan (STL)', 'Enregistrer aussi un fichier pour imprimante 3D (STL)', 'Salva anche file per stampante 3D (STL)', 'Также сохранить файл для 3D-принтера (STL)', 'احفظ أيضًا ملفًا للطابعة ثلاثية الأبعاد (STL)', 'Також зберегти файл для 3D-принтера (STL)'),
'Boyut (uzun kenar)': ('Size (long edge)', 'Größe (lange Seite)', 'Tamaño (lado largo)', 'Tamanho (lado maior)', 'Grootte (lange zijde)', 'Taille (grand côté)', 'Dimensione (lato lungo)', 'Размер (длинная сторона)', 'الحجم (الضلع الأطول)', 'Розмір (довша сторона)'),
'Kalınlık': ('Thickness', 'Dicke', 'Grosor', 'Espessura', 'Dikte', 'Épaisseur', 'Spessore', 'Толщина', 'السماكة', 'Товщина'),
'Parça boşluğu': ('Gap between pieces', 'Spalt zwischen Teilen', 'Holgura entre piezas', 'Folga entre peças', 'Speling tussen stukjes', 'Jeu entre les pièces', 'Gioco tra i pezzi', 'Зазор между деталями', 'الفراغ بين القطع', 'Зазор між деталями'),
'{0} mm': ('{0} mm', '{0} mm', '{0} mm', '{0} mm', '{0} mm', '{0} mm', '{0} mm', '{0} мм', '{0} مم', '{0} мм'),
'{0} × {1} mm · {2} mm kalınlık': ('{0} × {1} mm · {2} mm thick', '{0} × {1} mm · {2} mm dick', '{0} × {1} mm · {2} mm de grosor', '{0} × {1} mm · {2} mm de espessura', '{0} × {1} mm · {2} mm dik', '{0} × {1} mm · {2} mm d’épaisseur', '{0} × {1} mm · {2} mm di spessore', '{0} × {1} мм · толщина {2} мм', '{0} × {1} مم · سماكة {2} مم', '{0} × {1} мм · товщина {2} мм'),
'3D yazıcı fotoğrafı basmaz; fotoğrafı kâğıda basıp parçaların üstüne yapıştırabilirsiniz.': (
 'A 3D printer does not print the photo; print the photo on paper and glue it onto the pieces.',
 'Ein 3D-Drucker druckt das Foto nicht; drucken Sie es auf Papier und kleben Sie es auf die Teile.',
 'Una impresora 3D no imprime la foto; imprímala en papel y péguela sobre las piezas.',
 'Uma impressora 3D não imprime a foto; imprima-a em papel e cole-a sobre as peças.',
 'Een 3D-printer drukt de foto niet af; print de foto op papier en plak hem op de stukjes.',
 'Une imprimante 3D n’imprime pas la photo ; imprimez-la sur papier et collez-la sur les pièces.',
 'Una stampante 3D non stampa la foto; stampala su carta e incollala sui pezzi.',
 '3D-принтер не печатает фото; распечатайте его на бумаге и наклейте на детали.',
 'الطابعة ثلاثية الأبعاد لا تطبع الصورة؛ اطبع الصورة على ورق والصقها فوق القطع.',
 '3D-принтер не друкує фото; надрукуйте його на папері й наклейте на деталі.'),
'Puzzle ayarları geçersiz.': ('Puzzle settings are invalid.', 'Die Puzzle-Einstellungen sind ungültig.', 'Los ajustes del puzle no son válidos.', 'As definições do quebra-cabeça são inválidas.', 'De puzzelinstellingen zijn ongeldig.', 'Les réglages du puzzle ne sont pas valides.', 'Le impostazioni del puzzle non sono valide.', 'Настройки пазла недопустимы.', 'إعدادات الأحجية غير صالحة.', 'Налаштування пазла недійсні.'),
'Parça sayısı şunlardan biri olmalı: {0}.': ('Number of pieces must be one of: {0}.', 'Die Anzahl der Teile muss eine dieser Zahlen sein: {0}.', 'El número de piezas debe ser uno de: {0}.', 'O número de peças deve ser um de: {0}.', 'Het aantal stukjes moet een van deze zijn: {0}.', 'Le nombre de pièces doit être l’une de ces valeurs : {0}.', 'Il numero di pezzi deve essere uno tra: {0}.', 'Число деталей должно быть одним из: {0}.', 'يجب أن يكون عدد القطع أحد القيم: {0}.', 'Кількість деталей має бути однією з: {0}.'),
'Görsel puzzle için çok büyük ({0} MP); en fazla {1} MP.': ('Image is too large for a puzzle ({0} MP); at most {1} MP.', 'Das Bild ist für ein Puzzle zu groß ({0} MP); höchstens {1} MP.', 'La imagen es demasiado grande para un puzle ({0} MP); máximo {1} MP.', 'A imagem é grande demais para um quebra-cabeça ({0} MP); máximo de {1} MP.', 'De afbeelding is te groot voor een puzzel ({0} MP); maximaal {1} MP.', 'L’image est trop grande pour un puzzle ({0} Mpx) ; {1} Mpx au maximum.', 'L’immagine è troppo grande per un puzzle ({0} MP); massimo {1} MP.', 'Изображение слишком большое для пазла ({0} Мп); не более {1} Мп.', 'الصورة كبيرة جدًا لأحجية ({0} ميغابكسل)؛ الحد الأقصى {1} ميغابكسل.', 'Зображення завелике для пазла ({0} Мп); не більше {1} Мп.'),
'Görsel puzzle için çok küçük; her parça en az {0} piksel olmalı.': ('Image is too small for a puzzle; each piece must be at least {0} pixels.', 'Das Bild ist für ein Puzzle zu klein; jedes Teil muss mindestens {0} Pixel groß sein.', 'La imagen es demasiado pequeña para un puzle; cada pieza debe tener al menos {0} píxeles.', 'A imagem é pequena demais para um quebra-cabeça; cada peça deve ter pelo menos {0} pixels.', 'De afbeelding is te klein voor een puzzel; elk stukje moet minstens {0} pixels zijn.', 'L’image est trop petite pour un puzzle ; chaque pièce doit faire au moins {0} pixels.', 'L’immagine è troppo piccola per un puzzle; ogni pezzo deve avere almeno {0} pixel.', 'Изображение слишком маленькое для пазла; каждая деталь должна быть не меньше {0} пикселей.', 'الصورة صغيرة جدًا لأحجية؛ يجب ألا تقل كل قطعة عن {0} بكسل.', 'Зображення замале для пазла; кожна деталь має бути щонайменше {0} пікселів.'),
'3D baskı ayarları geçersiz.': ('3D print settings are invalid.', 'Die 3D-Druckeinstellungen sind ungültig.', 'Los ajustes de impresión 3D no son válidos.', 'As definições de impressão 3D são inválidas.', 'De 3D-printinstellingen zijn ongeldig.', 'Les réglages d’impression 3D ne sont pas valides.', 'Le impostazioni di stampa 3D non sono valide.', 'Настройки 3D-печати недопустимы.', 'إعدادات الطباعة ثلاثية الأبعاد غير صالحة.', 'Налаштування 3D-друку недійсні.'),
'Parçalar 3D baskı için çok küçük ({0} mm); daha az parça ya da daha büyük boyut seçin.': (
 'Pieces are too small for 3D printing ({0} mm); choose fewer pieces or a larger size.',
 'Die Teile sind für den 3D-Druck zu klein ({0} mm); wählen Sie weniger Teile oder eine größere Größe.',
 'Las piezas son demasiado pequeñas para imprimir en 3D ({0} mm); elija menos piezas o un tamaño mayor.',
 'As peças são pequenas demais para impressão 3D ({0} mm); escolha menos peças ou um tamanho maior.',
 'De stukjes zijn te klein voor 3D-printen ({0} mm); kies minder stukjes of een groter formaat.',
 'Les pièces sont trop petites pour l’impression 3D ({0} mm) ; choisissez moins de pièces ou une taille plus grande.',
 'I pezzi sono troppo piccoli per la stampa 3D ({0} mm); scegli meno pezzi o una dimensione maggiore.',
 'Детали слишком малы для 3D-печати ({0} мм); выберите меньше деталей или больший размер.',
 'القطع صغيرة جدًا للطباعة ثلاثية الأبعاد ({0} مم)؛ اختر قطعًا أقل أو حجمًا أكبر.',
 'Деталі замалі для 3D-друку ({0} мм); виберіть менше деталей або більший розмір.'),
}
