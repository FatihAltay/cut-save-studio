"""Pixel art strings (Turkish source -> 10 main languages).

Order of each tuple: en, de, es, pt, nl, fr, it, ru, ar, uk. Merged by
development/merge_pixel_art_locales.py together with the Turkic file.
"""
LANGS = ('en', 'de', 'es', 'pt', 'nl', 'fr', 'it', 'ru', 'ar', 'uk')

T = {
'Efekt': ('Effect', 'Effekt', 'Efecto', 'Efeito', 'Effect', 'Effet', 'Effetto', 'Эффект', 'تأثير', 'Ефект'),
'Yok': ('None', 'Keiner', 'Ninguno', 'Nenhum', 'Geen', 'Aucun', 'Nessuno', 'Нет', 'بلا', 'Немає'),
'Pixel art': ('Pixel art', 'Pixel-Art', 'Pixel art', 'Pixel art', 'Pixelart', 'Pixel art', 'Pixel art', 'Пиксель-арт', 'فن البكسل', 'Піксель-арт'),
'Piksel boyutu': ('Pixel size', 'Pixelgröße', 'Tamaño de píxel', 'Tamanho do pixel', 'Pixelgrootte', 'Taille des pixels', 'Dimensione pixel', 'Размер пикселя', 'حجم البكسل', 'Розмір пікселя'),
'Renk sayısı': ('Number of colors', 'Anzahl der Farben', 'Número de colores', 'Número de cores', 'Aantal kleuren', 'Nombre de couleurs', 'Numero di colori', 'Число цветов', 'عدد الألوان', 'Кількість кольорів'),
'Palet': ('Palette', 'Palette', 'Paleta', 'Paleta', 'Palet', 'Palette', 'Tavolozza', 'Палитра', 'لوحة الألوان', 'Палітра'),
'Titreme (dither)': ('Dithering', 'Dithering', 'Tramado (dither)', 'Pontilhado (dither)', 'Dithering', 'Tramage (dither)', 'Retinatura (dither)', 'Дизеринг (dither)', 'التنقيط (dither)', 'Дизеринг (dither)'),
'Küçük çıktı (blok başına 1 piksel)': ('Small output (1 pixel per block)', 'Kleine Ausgabe (1 Pixel pro Block)', 'Salida pequeña (1 píxel por bloque)', 'Saída pequena (1 pixel por bloco)', 'Kleine uitvoer (1 pixel per blok)', 'Sortie réduite (1 pixel par bloc)', 'Output piccolo (1 pixel per blocco)', 'Маленький результат (1 пиксель на блок)', 'إخراج صغير (بكسل واحد لكل كتلة)', 'Малий результат (1 піксель на блок)'),
'Önizleme': ('Preview', 'Vorschau', 'Vista previa', 'Pré-visualização', 'Voorbeeld', 'Aperçu', 'Anteprima', 'Предпросмотр', 'معاينة', 'Попередній перегляд'),
'Önizleme için bir görsel seçin.': ('Choose an image to preview.', 'Wählen Sie ein Bild für die Vorschau.', 'Elija una imagen para la vista previa.', 'Escolha uma imagem para pré-visualizar.', 'Kies een afbeelding voor het voorbeeld.', 'Choisissez une image à prévisualiser.', 'Scegli un’immagine per l’anteprima.', 'Выберите изображение для предпросмотра.', 'اختر صورة للمعاينة.', 'Виберіть зображення для перегляду.'),
'Önizleme hazırlanıyor…': ('Preparing preview…', 'Vorschau wird erstellt…', 'Preparando la vista previa…', 'Preparando a pré-visualização…', 'Voorbeeld wordt voorbereid…', 'Préparation de l’aperçu…', 'Preparazione dell’anteprima…', 'Подготовка предпросмотра…', 'جارٍ تجهيز المعاينة…', 'Готуємо попередній перегляд…'),
'Pixel art için PNG önerilir; JPEG pikselleri bulanıklaştırır.': (
 'PNG is recommended for pixel art; JPEG blurs the pixels.',
 'Für Pixel-Art wird PNG empfohlen; JPEG macht die Pixel unscharf.',
 'Para pixel art se recomienda PNG; JPEG difumina los píxeles.',
 'Para pixel art recomenda-se PNG; o JPEG desfoca os pixels.',
 'Voor pixelart wordt PNG aanbevolen; JPEG maakt de pixels wazig.',
 'Le PNG est recommandé pour le pixel art ; le JPEG rend les pixels flous.',
 'Per la pixel art è consigliato PNG; JPEG sfoca i pixel.',
 'Для пиксель-арта рекомендуется PNG; JPEG размывает пиксели.',
 'يُنصح بصيغة PNG لفن البكسل؛ صيغة JPEG تُضبّب البكسلات.',
 'Для піксель-арту рекомендовано PNG; JPEG розмиває пікселі.'),
'Otomatik': ('Automatic', 'Automatisch', 'Automática', 'Automática', 'Automatisch', 'Automatique', 'Automatica', 'Автоматически', 'تلقائي', 'Автоматично'),
'Gri 4': ('Gray 4', 'Grau 4', 'Gris 4', 'Cinza 4', 'Grijs 4', 'Gris 4', 'Grigio 4', 'Серый 4', 'رمادي 4', 'Сірий 4'),
'Pastel 8': ('Pastel 8', 'Pastell 8', 'Pastel 8', 'Pastel 8', 'Pastel 8', 'Pastel 8', 'Pastello 8', 'Пастель 8', 'باستيل 8', 'Пастель 8'),
'Sıcak 16': ('Warm 16', 'Warm 16', 'Cálida 16', 'Quente 16', 'Warm 16', 'Chaude 16', 'Calda 16', 'Тёплая 16', 'دافئة 16', 'Тепла 16'),
'Soğuk 16': ('Cool 16', 'Kühl 16', 'Fría 16', 'Fria 16', 'Koel 16', 'Froide 16', 'Fredda 16', 'Холодная 16', 'باردة 16', 'Холодна 16'),
'Piksel boyutu {0}–{1} arasında olmalı.': (
 'Pixel size must be between {0} and {1}.', 'Die Pixelgröße muss zwischen {0} und {1} liegen.',
 'El tamaño de píxel debe estar entre {0} y {1}.', 'O tamanho do pixel deve estar entre {0} e {1}.',
 'De pixelgrootte moet tussen {0} en {1} liggen.', 'La taille des pixels doit être comprise entre {0} et {1}.',
 'La dimensione dei pixel deve essere tra {0} e {1}.', 'Размер пикселя должен быть от {0} до {1}.',
 'يجب أن يكون حجم البكسل بين {0} و{1}.', 'Розмір пікселя має бути від {0} до {1}.'),
'Renk sayısı şunlardan biri olmalı: {0}.': (
 'Number of colors must be one of: {0}.', 'Die Anzahl der Farben muss eine dieser Zahlen sein: {0}.',
 'El número de colores debe ser uno de: {0}.', 'O número de cores deve ser um de: {0}.',
 'Het aantal kleuren moet een van deze zijn: {0}.', 'Le nombre de couleurs doit être l’une de ces valeurs : {0}.',
 'Il numero di colori deve essere uno tra: {0}.', 'Число цветов должно быть одним из: {0}.',
 'يجب أن يكون عدد الألوان أحد القيم: {0}.', 'Кількість кольорів має бути однією з: {0}.'),
'Bilinmeyen palet: {0}.': ('Unknown palette: {0}.', 'Unbekannte Palette: {0}.', 'Paleta desconocida: {0}.', 'Paleta desconhecida: {0}.', 'Onbekend palet: {0}.', 'Palette inconnue : {0}.', 'Tavolozza sconosciuta: {0}.', 'Неизвестная палитра: {0}.', 'لوحة ألوان غير معروفة: {0}.', 'Невідома палітра: {0}.'),
'Pixel art ayarları geçersiz.': ('Pixel art settings are invalid.', 'Die Pixel-Art-Einstellungen sind ungültig.', 'Los ajustes de pixel art no son válidos.', 'As definições de pixel art são inválidas.', 'De pixelart-instellingen zijn ongeldig.', 'Les réglages du pixel art ne sont pas valides.', 'Le impostazioni pixel art non sono valide.', 'Настройки пиксель-арта недопустимы.', 'إعدادات فن البكسل غير صالحة.', 'Налаштування піксель-арту недійсні.'),
'Görsel pixel art için çok büyük ({0} MP); en fazla {1} MP.': (
 'Image is too large for pixel art ({0} MP); at most {1} MP.', 'Das Bild ist für Pixel-Art zu groß ({0} MP); höchstens {1} MP.',
 'La imagen es demasiado grande para pixel art ({0} MP); máximo {1} MP.', 'A imagem é grande demais para pixel art ({0} MP); máximo de {1} MP.',
 'De afbeelding is te groot voor pixelart ({0} MP); maximaal {1} MP.', 'L’image est trop grande pour le pixel art ({0} Mpx) ; {1} Mpx au maximum.',
 'L’immagine è troppo grande per la pixel art ({0} MP); massimo {1} MP.', 'Изображение слишком большое для пиксель-арта ({0} Мп); не более {1} Мп.',
 'الصورة كبيرة جدًا لفن البكسل ({0} ميغابكسل)؛ الحد الأقصى {1} ميغابكسل.', 'Зображення завелике для піксель-арту ({0} Мп); не більше {1} Мп.'),
'Animasyonlu görselin yalnız ilk karesi işlendi.': (
 'Only the first frame of the animated image was processed.', 'Nur das erste Bild der Animation wurde verarbeitet.',
 'Solo se procesó el primer fotograma de la imagen animada.', 'Apenas o primeiro quadro da imagem animada foi processado.',
 'Alleen het eerste frame van de geanimeerde afbeelding is verwerkt.', 'Seule la première image de l’animation a été traitée.',
 'È stato elaborato solo il primo fotogramma dell’immagine animata.', 'Обработан только первый кадр анимированного изображения.',
 'عولج الإطار الأول فقط من الصورة المتحركة.', 'Оброблено лише перший кадр анімованого зображення.'),
}
