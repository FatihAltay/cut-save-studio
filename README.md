# Cut Save Studio

**Ücretsiz, açık kaynak, reklamsız masaüstü video indirme, kesme ve dönüştürme uygulaması.**
*Free, open-source, ad-free desktop app to download, cut and convert videos.* ([English below](#english))

**[⬇ İndir / Download (Windows)](../../releases/tag/v0.3.0-beta.14)** · Hesap yok · Reklam yok · Telemetri yok · 32 dil

![Kesit modu: önizleme, hızlı göz atma şeridi ve kesit aralığı](docs/screenshots/cuts.png)

Cut Save Studio bir bağlantıdaki videoyu indirir; istersen yalnız istediğin
kesitleri kare hassasiyetiyle alır, birleştirir ya da ayrı dosyalara böler ve
istediğin biçime dönüştürür. Her şey senin bilgisayarında çalışır; hesap,
abonelik veya sunucu yoktur.

## Öne çıkanlar

- **Yalnız gereken kısmı indirir.** Uzun bir videodan kısa bir kesit alırken
  videonun tamamı değil, yalnız kesitin çevresi indirilir. Çıktı, tam dosyadan
  kesilmiş haliyle karesi karesine aynıdır.
- **Hızlı kesit önizlemesi.** Önizleme en düşük çözünürlükte gelir, böylece
  hemen başlarsın. Dışa aktarma her zaman seçtiğin kalitede yapılır;
  "Bu karenin tam kalitesini göster" ile tek kareyi tam kalitede görebilirsin.
- **Anında göz atma şeridi.** Desteklenen sitelerde videonun tamamının küçük
  resimleri saniyeler içinde görünür.
- **Paralel parça indirme.** Doğrudan dosyalar aynı anda birden çok parça
  hâlinde indirilir.
- **Hazır kesitler:** video bölümlerinden tek tıkla kesit; SponsorBlock ile
  sponsor bölümlerini çıkarma.
- **Altyazılar:** istediğin kadar dilde, otomatik altyazılar dahil, SRT olarak
  (YouTube otomatik çeviri altyazılarını şu an sınırlıyor). Kesit modunda her
  çıktı için kırpılır.
- **Kanal ve oynatma listeleri:** profil fotoğrafı, kapak görseli, kanal
  açıklaması, videolar, küçük resimler, açıklamalar ve altyazılar; tek tek ya da
  tümünü seçerek.
- **Dosya dönüştürme:** bilgisayarındaki video, ses ve fotoğrafları başka
  biçime ve çözünürlüğe dönüştürür.
- **Çıktılar:** MP4, MOV, MKV, WebM, MP3, WAV, FLAC, AAC, animasyonlu GIF/WebP,
  Shorts/Reels/TikTok için dikey 9:16.
- **Ekran kartıyla kodlama** (NVIDIA / Intel / AMD), isteğe bağlı.
- **Fotoğraf gönderileri ve pixel art (ek araç):** Instagram, X ve Reddit
  fotoğraf gönderileri ile doğrudan görsel bağlantıları indirilebilir. Görsel
  dönüştürmede, kapak görselinde ve fotoğraf indirmede isteğe bağlı pixel art
  kopyası: 0–10 düzey, renk sayısı, paletler, kaydırmalı önce/sonra önizleme.
- **Piksel Art sekmesi (oyun için):** fotoğrafı oyunda kullanılacak, tam istenen
  ölçüde küçük bir PNG'ye çevirir (16×16, 32×32, 48×64 karakter, 96×96 portre,
  640×360 ekran ya da özel ölçü). 8–64 renk, isteğe bağlı dither ve 1 piksel
  dış çizgi; nesne alta ortalanır, boşluk şeffaf kalır, yarı saydam piksel
  olmaz. Fotoğrafları ya da klasörü sürükleyip bırakın; kuyruktaki hepsi aynı
  ayarlarla tek seferde kaydedilir, var olan dosyanın üzerine yazılmaz.
- **Puzzle çıktısı:** fotoğrafın üzerine gerçek yapboz kesim çizgileri; 12'den 500'e
  parça sayısı, açık/koyu çizgi, yeni şekil. İstersen 3D yazıcı için STL dosyası
  da (boyut, kalınlık, parça boşluğu seçilebilir).
- **Toplu dönüştürme kuyruğu:** yüzlerce dosyayı ya da klasörü bırak; "bütün
  fotoğraflar GIF'e, bütün videolar MP4'e" gibi kurallar koy, seçtiğin dosyaları
  hariç tut, başka formata ya da ek formata gönder, türlere veya formatlara göre
  ayrı klasörlere kaydet. İşler biri bitince diğeri başlayarak sırayla yapılır.
- **Kendini güncelleyen indirme bileşeni:** yt-dlp resmî sürümleri doğrulanarak
  otomatik güncellenir; tek tıkla uygulamayla gelen sürüme dönülür. Tanınmayan
  bir site linkinde önce site listesi güncellenip yeniden denenir; yine
  desteklenmiyorsa bunu açıkça söyler.
- **32 dil:** Türkçe, İngilizce, Almanca, İspanyolca, Portekizce, Felemenkçe,
  Fransızca, İtalyanca, Rusça, Arapça, Ukraynaca, Japonca (yalnız Modern
  arayüzde) ve Azerbaycan, Kazak, Özbek, Kırgız, Türkmen, Tatar, Uygur gibi 20
  Türk dili.

| İndirme | Dönüştürme |
| --- | --- |
| ![İndirme ekranı](docs/screenshots/download.png) | ![Dönüştürme ekranı](docs/screenshots/convert.png) |

![Pixel art düzeyleri: orijinal, 1, 2, 3 ve 5. düzey](docs/screenshots/pixel-art-levels.png)

![Piksel Art sekmesi: kuyrukta iki fotoğraf, seçili kedi görseli 128×128 oyun görseli olarak önizlemede](docs/screenshots/pixel-art-tab.png)

![Soldan sağa: arka planı silinmiş görsel, 48×64, 64×64, 96×96 ve 128×128 pixel art](docs/screenshots/pixel-art-tab-steps.png)

![Puzzle çıktısı: solda orijinal, sağda 24 parçalık kabartma yapboz çizgileri](docs/screenshots/puzzle.png)

## İndirme

Kurulum dosyası ve kurulum gerektirmeyen taşınabilir (portable) zip
[Releases](../../releases/tag/v0.3.0-beta.14) sayfasındadır.

- **Sistem:** Windows 10 / 11, 64 bit (Windows 11'de denendi).
- Ücretsiz kod imzalama başvurusu kabul edilene kadar Windows "bilgisayarınızı
  korudu" uyarısı gösterebilir: **Ek bilgi → Yine de çalıştır**. Ayrıntılar:
  [Kod imzalama politikası](docs/CODE_SIGNING_POLICY.md). Kod imzalama:
  [SignPath.io](https://about.signpath.io/) ücretsiz hizmeti, sertifika
  [SignPath Foundation](https://signpath.org/) (başvuru inceleniyor).

## Hata bildirimi ve iletişim

- **Hata bildir:** uygulamada *Ayarlar → Geri bildirim → GitHub'da hata bildir*
  ya da bu deponun [Issues](../../issues/new) sayfası. Uygulama sürümü, Windows
  sürümü ve dil kendiliğinden yazılır; dosya adı veya klasör gönderilmez.
- **E-posta:** fatihealtay@gmail.com

## Gizlilik

Telemetri yoktur. Uygulama yalnız senin açtığın bağlantılara ve isteğe bağlı
olarak güncelleme/SponsorBlock sunucularına bağlanır. Ayrıntılar:
[PRIVACY.md](PRIVACY.md).

## Kullanım sorumluluğu

Yalnızca indirme hakkına sahip olduğun içerikleri indir. Sitelerin kullanım
koşullarına ve telif haklarına uymak kullanıcının sorumluluğundadır.

## Kedi

![Kedi: uyur, işi izler, sıkılınca yalanır, bitince miyavlar, sevilince kalpler çıkar](docs/screenshots/mascot.gif)

İş yokken uyur, iş gelince uyanıp düşünce balonunda ilerlemeyi gösterir, ara ara
arayüzde gezinir. Üstünde bekleyince iş listesi açılır; sol tıkla miyavlar,
basılı tutup sürükleyerek taşınır, sağ tıkla sevilince mırlar.

Uygulamadaki kedi ve sesleri, sahiplerinin izin verdiği lisanslarla kullanılır:

- Çizimler: [Pet Cats Pack](https://luizmelo.itch.io/pet-cat-pack), LuizMelo (CC0)
- Miyav ve mırlama: [Cat Purr & Meow](https://opengameart.org/content/cat-purr-meow), Kerzoven (CC0)
- Horlama: Cat Pur Purring Snoring Sleeping Beautiful Real Sounds Of My Kitty by DudeAwesome -- https://freesound.org/s/790281/ -- License: Attribution 4.0 (kısaltıldı, işlendi ve WAV'a çevrildi)

Tüm sesler daha sessiz ve düzgün olsun diye gürültü azaltma, süzgeç, sıkıştırma ve ses seviyesi ayarından geçirildi (`development/process_mascot_sounds.py`).

## Geliştirme

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r development\requirements.txt
.venv\Scripts\python development\run_dev.py          # Modern
```

Testler `development/test_*.py` altındadır; masaüstü duman testleri
`.github/workflows/desktop-smoke.yml` ile çalışır. Katkı için
[CONTRIBUTING.md](CONTRIBUTING.md).

## Lisans

Cut Save Studio, [GNU General Public License v3.0 veya sonrası](LICENSE)
(GPL-3.0-or-later) ile lisanslanmıştır. Uygulamayla dağıtılan FFmpeg, VLC,
yt-dlp ve diğer bileşenler kendi lisanslarıyla gelir; paketli sürümde
`THIRD_PARTY_NOTICES.txt` ve `THIRD_PARTY_LICENSES` klasöründe listelenir.

Ekran görüntülerindeki örnek video: *Big Buck Bunny*, © Blender Foundation,
[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) (peach.blender.org).

---

## English

**[⬇ Download for Windows](../../releases/tag/v0.3.0-beta.14)** (installer or portable zip,
Windows 10 / 11, 64-bit) · No account · No ads · No telemetry · 32 languages

Cut Save Studio downloads videos from a link, keeps only the parts you choose
with frame accuracy, joins or splits them and converts them to the format you
want — entirely on your computer, with no account, subscription or server.

Highlights: window-only cut downloads (frame-identical to cutting the full
file), instant low-resolution cut preview with a full-quality frame check,
storyboard filmstrip, parallel downloads, chapter and SponsorBlock cuts,
subtitles in any number of languages as SRT (YouTube currently rate-limits
auto-translated captions),
channel/playlist downloads with per-item selection, local file conversion,
animated GIF/WebP and vertical 9:16 outputs, optional GPU encoding, photo
posts (Instagram, X, Reddit, direct images), an optional pixel art copy with a
0-10 level and a before/after preview, a Pixel Art tab that turns a photo into a
game-ready PNG at an exact size (16×16 to 640×360 or custom;
drag and drop a queue of photos or folders, 8-64 colours, optional dither and 1 px outline, bottom-centred, no semi-transparent
pixels, crisp 3× preview), puzzle output (jigsaw cut lines, 12-500
pieces, optional 3D-printer STL), a rule-based batch conversion queue
(all photos to GIF except these, some also to JPEG, separate output folders), a
self-updating, checksum verified yt-dlp component (an unrecognised link first
refreshes the site list and retries, then says clearly if the site is not
supported), and an interface in 32 languages, including Japanese (Modern
interface) and 20 Turkic languages.

![Pixel Art tab: two photos in the queue, the selected cut-out cat previewed as a 128×128 game sprite](docs/screenshots/pixel-art-tab-en.png)

The installer is not code-signed yet, so Windows may show a SmartScreen
warning: *More info → Run anyway*.

Code signing: free code signing provided by [SignPath.io](https://about.signpath.io/),
certificate by [SignPath Foundation](https://signpath.org/) (application in review).
See the [code signing policy](docs/CODE_SIGNING_POLICY.md).

No telemetry. Only download content you have the right to download.

Bug reports: *Settings → Feedback → Report a bug on GitHub* in the app, or this
repository's [Issues](../../issues/new) page. Contact: fatihealtay@gmail.com

License: GPL-3.0-or-later (see [LICENSE](LICENSE)). Sample video in the
screenshots: *Big Buck Bunny*, © Blender Foundation, CC BY 3.0.
