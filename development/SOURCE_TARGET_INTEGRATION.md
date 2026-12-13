# Kaynak-hedef, 2 GB ve beta8 kabul raporu — 15 Ekim 2026

## Teslim

Masaüstü teslimi `9f7f7e88acdc335adbecda203648fdb69a5b2df7` korunarak
`integration/desktop-source-target` dalında birleştirildi. Özgün masaüstü çalışma
alanına yazılmadı. Test edilen paket kaynağı: `e4326954a17906ef0ca13d066e9911d2a38fe5f3`.

Normal masaüstü açılışında kaynak türüne göre kategori/hedef filtresi, geçersiz
kayıtlı tercihin düzeltilmesi, asenkron/stale-probe koruması, başlatma/worker
doğrulaması ve runtime destekli AIFF/ALAC etkindir. Tasarım önizlemesi yalnız
`--design-preview` ile açılır; varsayılan tasarım değiştirilmiş gibi sunulmaz.

## Davranış

- Ortak `conversion_matrix.allowed_targets(...)` gerçek streamleri runtime
  hedefleriyle kesiştirir. Encoder/muxer/Pillow listesi `conversion_capabilities.py`
  içindedir; eski web import yolu uyumluluk için korunur.
- MP3/kapaklı MP3/audio-only MOV video hedefi sunmaz; sessiz video ses çıkarmaz.
  Sesli video→ses korunur. Görsel, dosya uzantısından bağımsız tanınır.
- Karışık uyumsuz toplu seçim atomik reddedilir. Web API ve kalıcı kuyruk aynı
  kaynak sözleşmesini doğrular; istemcinin MIME/format iddiasına güvenilmez.
- AIFF PCM 16-bit big-endian, ALAC ise M4A kapsayıcısındadır. Mevcut AAC/M4A
  korunur. Kayıpsız/VBR sonuçları kesin dosya boyutu diye gösterilmez.
- Web video girdisi dosya başına 2.000.000.000 bayttır; 5 GB video çıktısı ve
  100 MB ses/görsel sınırları ayrıdır. Bildirim/hata metni 31 dilde güncellendi.
  Eski proje metadata şemaları korunur; yeni yükleme/yeniden bağlama 2 GB ile
  doğrulanır. Masaüstünde bu web giriş sınırı uygulanmaz; cihaz/işlem sınırları vardır.
- SQLite oturum bağlantıları commit/rollback sonrasında kapanır. Windows dosya
  kilidi temizleme hatası düzeltildi; gerçek imza testi bağımlılıkları izole tutuldu.

## Geçen doğrulamalar

- Yerel 24 Python betiği + aggregate build: 25/25; 21 istemci betiği ve TypeScript.
- 178/178 küçük gerçek API dönüşümü, indirme, codec ve tam decode.
- 124 kaynak/hedef dil kontrolü + 124 yükleme bildirimi/dil/genişlik kontrolü.
- Native UI: geçersiz tercih, karışık seçim, geciken probe, işlem sırasında drop;
  MP3→WAV, video→MP3, PNG→WebP ve ses/video→AIFF/ALAC. Üç ek yerel tekrar geçti.
- Web CI 38679126361 SUCCESS; Docker kontrolü dahil.
- Windows CI 38679121577 SUCCESS; 19/19 kontrol geçti. FFmpeg 9.0.1
  paket runtime'ında AIFF/ALAC encode/decode, frozen source/resize/layer/drop,
  tekrar başlatma, önizleme kapatma, iptal, kurulum ve kullanıcıya ait dosyaları
  koruyan kaldırma doğrulandı. Kaynak filtresi UI testi 24,15 saniyede geçti.

İlk adayda iki eski kabul betiği yeni asenkron kaynak seçimini beklemiyordu;
gerçek seçim akışına uyarlandı. İkinci adayda kaynak UI testi zaman aşımına uğradı.
Sınırsız beklemeler sınırlandı ve thread/adım kayıtları saklandı. Kesin aralıklı
zaman aşımı nedeni kanıtlanmış değildir; başarısız koşular korunur. Son uzak koşu
ve üç ek yerel tekrar geçti; hiçbir kontrol kaldırılmadı.

## Yayımlanan paket

- Sürüm: `0.2.0-beta.8`; boyut: `225539085` bayt.
- SHA-256: `a62bb202e77fd2d621b616f0e6b7b3b53b01b01a7e67054ab4795fe6c809ed6c`.
- Herkese açık EXE yeniden indirilerek adayla ve SHA256SUMS.txt ile eşleştirildi.
- [Public beta sürümü](https://github.com/FatihAltay/cut-save-studio-downloads/releases/tag/v0.2.0-beta.8).
- [Entegrasyon PR #23](https://github.com/FatihAltay/Cut-Save-Studio---GitHub/pull/23).

Bu belge paket kabul kanıtını kaydeder. PR merge/Railway ve son canlı katalog,
indirme yönlendirmesi, bundle hash'i ve 31 dil kontrolü ayrı teslim raporunda
sonuçlandırılır. Beta7 ve önceki public paketler geri dönüş için korunur.

## Kalan sınırlar ve AdSense

Paket imzasızdır. Lisans durumu REVIEW_REQUIRED; native corresponding-source,
build/relink ve transitive notice açıkları kapanmış sayılmaz. Fiziksel temiz PC,
insan tarafından ses/GUI ve gerçek Google hesabı kabulü yapılmadı. Gerçek 2 GB
canlı transfer ve üçüncü taraf saldırı testi yapılmadı. Çevirilerin tamamı ana
dili konuşan kişilerce incelenmedi; yüzde 100 güvenlik iddiası yoktur.

Salt okunur site denetiminde sitemap'teki 150 adres HTTP 200; 10 masaüstü/mobil
ekranda JS hatası veya yatay taşma yok. /about ile Windows indirme sayfası arasında
yayın durumu çelişkisi, ham JSON 404 ve birçok araç sayfasında tekrarlanan açıklama/
FAQ bulundu. Özgün örnek ve dönüşüme özel yarar güçlendirilmeli. llms.txt eksikliği
AdSense şartı veya kesin ret sebebi sayılmadı. Bu içerik/tutarlılık açıkları
giderilmeden yeniden başvuru önerilmez; AdSense başvurusu gönderilmedi.

Yerel kanıtlar: development/test-outputs/integrated-release/results.json,
development/design-evidence/source-filter/results.json ve kardeş
beta8-candidate-r3/private-windows-beta8-evidence/build/ci/release-checks/summary.json;
beta8-public-download/verification.json. Ayrıntılı salt okunur site denetimi:
web-distill-evidence/adsense-current/REPORT.md.
