# Cut Save Studio

**Ücretsiz, reklamsız masaüstü video indirme, kesme ve dönüştürme uygulaması.**
*Free, ad-free desktop app to download, cut and convert videos.* ([English below](#english))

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
- **Çıktılar:** MP4, MOV, MKV, WebM, MP3, WAV, FLAC, AAC, animasyonlu GIF/WebP,
  Shorts/Reels/TikTok için dikey 9:16.
- **Ekran kartıyla kodlama** (NVIDIA / Intel / AMD), isteğe bağlı.
- **Kendini güncelleyen indirme bileşeni:** yt-dlp resmî sürümleri doğrulanarak
  otomatik güncellenir; tek tıkla uygulamayla gelen sürüme dönülür.
- **Modern ve Klasik arayüz.**

## İndirme

Kurulum dosyaları [Releases](../../releases) sayfasındadır. Ücretsiz kod
imzalama başvurusu kabul edilene kadar Windows "bilgisayarınızı korudu" uyarısı
gösterebilir: **Ek bilgi → Yine de çalıştır**. Ayrıntılar:
[Kod imzalama politikası](docs/CODE_SIGNING_POLICY.md).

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

## Destek

Uygulama ücretsizdir. Beğendiysen projeye destek olabilirsin (bağlantılar
yayınlandığında burada ve uygulamanın Ayarlar bölümünde görünür).

---

## English

Cut Save Studio downloads videos from a link, keeps only the parts you choose
with frame accuracy, joins or splits them and converts them to the format you
want — entirely on your computer, with no account, subscription or server.

Highlights: window-only cut downloads (frame-identical to cutting the full
file), instant low-resolution cut preview with a full-quality frame check,
storyboard filmstrip, parallel downloads, chapter and SponsorBlock cuts,
subtitles in any number of languages as SRT (YouTube currently rate-limits
auto-translated captions),
channel/playlist downloads with per-item selection, animated GIF/WebP and
vertical 9:16 outputs, optional GPU encoding, and a self-updating, checksum
verified yt-dlp component.

No telemetry. Only download content you have the right to download.

Bug reports: *Settings → Feedback → Report a bug on GitHub* in the app, or this
repository's [Issues](../../issues/new) page. Contact: fatihealtay@gmail.com

License: GPL-3.0-or-later (see [LICENSE](LICENSE)).
