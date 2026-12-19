"""Resolve button texts of the Download panel for the languages desktop_download_copy builds from ROWS.

tr / en / ar come from desktop_url_panel.TEXT. Each value: (resolve, resolve_hint, resolving).
Turkic and Japanese values are drafts, not reviewed by native speakers.
"""

KEYS = ('resolve', 'resolve_hint', 'resolving')

RESOLVE = {
    'de': ('Auflösen', 'Drücke „Auflösen“, um den Link zu lesen.', 'Wird aufgelöst…'),
    'es': ('Resolver', 'Pulsa «Resolver» para leer el enlace.', 'Resolviendo…'),
    'pt': ('Resolver', 'Prima «Resolver» para ler a ligação.', 'A resolver…'),
    'nl': ('Ophalen', 'Druk op Ophalen om de link te lezen.', 'Ophalen…'),
    'fr': ('Analyser', 'Appuyez sur « Analyser » pour lire le lien.', 'Analyse…'),
    'it': ('Analizza', 'Premi «Analizza» per leggere il link.', 'Analisi…'),
    'ru': ('Распознать', 'Нажмите «Распознать», чтобы прочитать ссылку.', 'Распознавание…'),
    'uk': ('Розпізнати', 'Натисніть «Розпізнати», щоб прочитати посилання.', 'Розпізнавання…'),
    'ja': ('解析', 'リンクを読み込むには「解析」を押してください。', '解析中…'),
    'az': ('Təhlil et', 'Linki oxumaq üçün «Təhlil et» düyməsinə basın.', 'Təhlil edilir…'),
    'tk': ('Seljer', 'Baglanyşygy okamak üçin «Seljer» düwmesine basyň.', 'Seljerilýär…'),
    'uz': ('Tahlil qilish', 'Havolani o‘qish uchun «Tahlil qilish» tugmasini bosing.', 'Tahlil qilinmoqda…'),
    'kk': ('Талдау', 'Сілтемені оқу үшін «Талдау» түймесін басыңыз.', 'Талдануда…'),
    'ky': ('Талдоо', 'Шилтемени окуу үчүн «Талдоо» баскычын басыңыз.', 'Талдалууда…'),
    'ug': ('تەھلىل', 'ئۇلانمىنى ئوقۇش ئۈچۈن «تەھلىل» نى بېسىڭ.', 'تەھلىل قىلىنىۋاتىدۇ…'),
    'tt': ('Анализлау', 'Сылтаманы уку өчен «Анализлау» төймәсенә басыгыз.', 'Анализлана…'),
    'ba': ('Анализлау', 'Һылтанманы уҡыу өсөн «Анализлау» төймәһенә баҫығыҙ.', 'Анализлана…'),
    'gag': ('Analiz et', 'Baalantıyı okumaa için «Analiz et» düümesinä basın.', 'Analiz ediler…'),
    'crh': ('Tahlil et', 'Bağlantını oqumaq içün «Tahlil et» dögmesine basıñız.', 'Tahlil etilmekte…'),
    'kaa': ('Talqılaw', 'Siltemeni oqıw ushın «Talqılaw» túymesin basıń.', 'Talqılanbaqta…'),
    'kum': ('Анализ эт', 'Байлавну охумакъ учун «Анализ эт» дёгмесине басыгъыз.', 'Анализ этиле…'),
    'nog': ('Анализле', 'Байланысты окув ушын «Анализле» тетигин басынъыз.', 'Анализленеди…'),
    'sah': ('Ырытыы', 'Сигэни ааҕарга «Ырытыы» тимэҕи баттаа.', 'Ырытыллар…'),
    'cv': ('Тишкер', 'Каҫӑна вулама «Тишкер» тӳмине пусӑр.', 'Тишкерни пырать…'),
    'tyv': ('Сайгарар', 'Шөлүгнү номчуурда «Сайгарар» кнопканы базыңар.', 'Сайгарып тур…'),
    'kjh': ('Сайғарарға', 'Сілтемені хығырарға «Сайғарарға» тӱлгені пазыңар.', 'Сайғарча…'),
    'alt': ('Шиҥдеер', 'Шилтемени кычырарга «Шиҥдеер» кнопканы басыгар.', 'Шиҥделет…'),
    'cjs': ('Шинчиле', 'Шилтемени пыжыырга «Шинчиле» кнопканы пазыңар.', 'Шинчилеп чат…'),
    'krc': ('Анализ эт', 'Джибериуню окъур ючюн «Анализ эт» тюймени басыгъыз.', 'Анализ этиледи…'),
}
