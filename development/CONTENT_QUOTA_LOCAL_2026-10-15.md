> Historical local-content checkpoint. The quota prototype/pending statements below are superseded by MONTHLY_QUOTA_RELEASE_2026-10-15.md.

# Yerel içerik, medya kabulü ve aylık kota çalışması — 15 Ekim 2026

Dal: `fix/site-content-acceptance-local`; başlangıç: `9c29e5642a9270811d4176ff406085cc08034088`.
Çalışma alanı: `adsense-content-local-20261015`. Başka dallardaki kullanıcı değişiklikleri korunmuştur.
Push, merge, canlı yayın, yeni hizmet/abonelik, gerçek Google oturumu ve AdSense başvurusu yapılmadı.

## Tamamlanan içerik düzeltmeleri

- `/about`: Windows beta kullanılabilir bilgisi, mevcut indirme kartlarına yönlendirme ve platform bazında imza/test/lisans kontrolü. Eski “Windows uygulaması henüz yayımlanmadı” ifadesi kaldırıldı.
- Normal web 404: yerelleştirilmiş HTML, ana sayfa/araç bağlantısı, gerçek 404 durumu ve `noindex`. API ve statik varlık JSON hataları ile diğer durum kodları korunur. Windows'ta geçersiz URL dosya adı nedeniyle oluşan WinError 123 artık 404 olur; beklenmeyen dosya sistemi hataları gizlenmez.
- 178 runtime destekli dönüşüm rotasında kısa kaynak/hedef sınırı ve gerçek ayar örneği: PCM için 60 s × 48 kHz × 2 kanal × 16 bit = 11.52 MB; 192 kbps ses için yaklaşık 1.44 MB; video bitrate örneği yaklaşık 31.44 MB; JPEG için şeffaflık arka planı, PNG/WebP için alpha. Kapsayıcı yükü/VBR/içerik belirsizliği açıkça belirtilir. FLAC/ALAC için kesin sıkıştırılmış boyut verilmez.
- Yeni açıklama/örnek/404/hakkında düzeltmesi 31 dil kataloğunda var. Sunucu artık dil seçimini üç dile düşürmüyor; Arapça/Uygurca yönü korunuyor. Mevcut üç dildeki ayrıntılı biçim bilgileri korunmuştur; diğer dillerde yeni kısa örnek ve uyarı bulunur. Eski sitenin bütün hukuki/yardım metinlerinin 31 dilde tam çevirisi iddia edilmiyor. Özellikle az kaynaklı dillerde ana dil editör incelemesi yapılmadı.
- Ana sayfaya yeni uzun metin eklenmedi; örnekler mevcut açılır ayrıntılarda.
- Kuyruk testi Windows'ta açık SQLite bağlantısı buldu: `Journal.db()` artık commit/rollback sonrasında bağlantıyı kesin kapatır. Kuyruk iptali ve yeniden başlatma regresyonları geçti.

## Test kanıtı ve sınırlar

Kanıt dizini: `development/test-outputs/content-acceptance/`; tarayıcı: `content-browser/results.json` ve altı mobil ekran görüntüsü.

| Kontrol | Sonuç / kapsam |
|---|---|
| TypeScript `--noEmit` + Vite build | PASS |
| 31 dil × hakkında / PNG→JPEG / 404 × 390/1280 px | 186 PASS; JS hatası/yatay taşma yok |
| Tekrar ayrıntı tıklaması, dil değişimi, indirme bağlantısı, geri/yeniden yükleme | PASS |
| Yeni HTML/API hata ve tüm dil katalog testleri | PASS |
| Dönüşüm matrisi | 178/178 PASS; küçük gerçek kaynak → upload/job/result → decode |
| 2 GB video ve 100 MB ses/fotoğraf alt/eşit/üst | PASS, metadata/transport admission; gerçek 2 GB transfer değil |
| 5 GB çıktı önerileri | PASS; ses payı, codec alt sınırı, bilinmeyen süre, düşük bitrate/uygunsuz öneri durumları |
| Web kuyruk iptali/duraklatma | PASS; sahiplik, tekrar iptal, kaynak koruma |
| Portable project / workflow completion | PASS; kayıp/değişmiş kaynak, aynı adlı farklı dosya, relink iptali, yeniden başlatma, gerçek render |
| Uzun/sessiz/bozuk/kayıp medya | PASS; 620 s / 62 karelik gerçek dosya, son iki karenin decode sayısı; bozuk/kayıp ret |
| Görsel açılmış piksel sınırı | PASS; 100 KB altındaki 4096×4096 PNG, mevcut 8,388,608 piksel sınırında reddedildi |
| Gerçek Tk kaba kurgu | PASS; 30 fotoğraf karesi, 90 karma çıktı karesi, ses, split/ripple geçmişi ve pointer-trim iptali |
| İstemci modül testleri | 11/11 PASS; upload, output-budget, handoff, archive, cleanup, settings, targets, workflow, editor, UX |
| Aylık ledger prototipi | 15 test PASS; sınırlar, yarışlar, idempotency, login aktarımı, ingress ve başarısız deneme ayrımı |

İlk başarısız denemeler: sandbox TestClient/Temp erişimi; henüz derlenmemiş frontend; Windows SQLite dosya kilidi; test fixture'ında yanlış alan adları. Son ilgili tekrarlar geçti. Playwright'ın indirili Chromium'u yoktu; yeni kurulum yerine mevcut Chrome headless kullanıldı. Tarayıcı testleri stdlib HTTP → gerçek ASGI TestClient köprüsünde yapıldı; üretim ASGI sunucusu/yük testi değildir.

FFmpeg SHA256: `0e22e492846194b38206f8dcd1f2b1f0c099bb30d5d4eabc6e85a47fe0d0d074`.
FFprobe SHA256: `bda297324320d27c9fc7045e671b81b9fc4d129497020d054ed1af365e73c626`.
Motorlar mevcut doğrulanmış beta6-r8 paketinden; bu çalışma yeni Windows paketi üretmedi.

Çalıştırılmayan: gerçek büyük dosya/uzun yüksek FPS stres yükü, production saldırı/yük testi, gerçek Google OAuth, temiz fiziksel PC kurulumu, kullanıcı tarafından ses/görüntü kalite kabulü, bütün repo testleri ve ana dil editör kontrolü. AdSense kabulü garanti edilmez.

## Mevcut teknik limit envanteri — aylık kotadan bağımsız

| Alan | Web | Masaüstü |
|---|---|---|
| Tek kaynak dosya | Video 2,000,000,000 B; ses/fotoğraf 100,000,000 B (`web/limits.py`) | Yeni 10/2/2 GB dosya-başı sınırı EKLENMEDİ. Normal dönüştürücüde eşdeğer ortak dosya-byte tavanı yok; kullanılan akışın mevcut kaynak/motor güvenlik sınırları geçerli. |
| Proje toplamı | Tek bir ürün GB kotası yok. Render isteği en çok 40 kaynak/200 kesit. Kaydedilmiş proje metadata 16 MiB. Dönüşüm arşivi en çok 40 referans. | Handoff metadata 16 MiB; kaynaklar yerelden yeniden bağlanır. Ortak metadata şemalarının referans başına 10 GB alanı eski uyumluluk sınırıdır; yeni aylık kota veya upload izni değildir. |
| Çıktı | Video 5,000,000,000 B; ses/fotoğraf 100,000,000 B; hedef boyut/bitrate tahmini garanti değil. | Web'in 5 GB tavanı yerel render'a uygulanmaz. Disk alanı denetimi; 128 MiB pay ve uygun codec'lerde tahmini çıktı +%25 kabul kontrolü. |
| Piksel/bellek | 8,388,608 px; boyut başına en çok 8192. Tam kare index JSON en çok 64 MiB; fotoğraf tam decode/copy yapabilir. | Portable fotoğraf için aynı piksel/animasyon kontrolü; normal Pillow dönüştürücü yolu ayrıca aynı ortak bellek kabulüne taşınmış değildir. Native streaming index en çok 2,000,000 zaman damgası, satır/log sınırları. |
| Geçici kapasite | Paylaşılan 32 GB mantıksal disk bütçesi + gerçek boş disk; 8 MiB upload parçaları; genel 1 worker / 4 iş kabulü; normal TTL 1 saat, kuyruk koruması 7 gün | Yerel disk/işleme kaynağı ve kuyruk güvenlik kontrolleri; web depolama havuzundan bağımsız |
| Aylık kullanım | Mevcut production `plan_policy.json` enforcement=false; eski aylık alanlar pending | Mevcut aylık güvenilir sunucu muhasebesi yok; yerel sayaç hileye dayanıklı sayılmaz |

2 GB sıkıştırılmış fotoğraf dosyası 2 GB RAM anlamına gelmez. Örneğin 8,388,608 piksel tek RGBA tamponu 32 MiB; döndürme/resize/alpha/encoder aynı anda ek kopyalar tutabilir. Serbest bellek tabanlı kabul tahmini gerekir; bu tur yeni fotoğraf dosya limitleri/bellek politikası uygulanmadı. Bütün dosyayı RAM'e almak yerine upload akışlıdır; fotoğraf decode ve frame-index listeleme yine bellek kullanır.

## Onaylı AYLIK sayılar ve tamamlanan çekirdek

Ondalık byte; adet ölçülür, sayısal adet limiti yok:

| Havuz adayı | Video | Fotoğraf | Ses |
|---|---:|---:|---:|
| Girişsiz aylık deneme | 200 MB | 20 MB | 20 MB |
| Web ücretsiz aylık | 2 GB | 100 MB | 100 MB |
| Masaüstü ücretsiz aylık | 50 GB | 10 GB | 10 GB |

`web/monthly_policy.json`: kabul edilmiş sayılar ve ayrı açık karar listesi; enforcement=false.
`web/monthly_usage.py`: ayrı test SQLite veritabanında integer kaynak baytı/dosya adedi; kısa `BEGIN IMMEDIATE`; global benzersiz request id; payload değişirse ret; reserve/commit/release; login transferi aynı transaction içinde tek sefer; mevcut hesap harcaması ve açık rezervasyonlar korunur. Transfer limit aşımına yol açarsa geçmiş harcama silinmez; sonraki kabul engellenir. Aktarım ve worker finalize yarışı testlidir.

Gerçek ingress byte ve deneme sayısı başarılı kullanım sayacından ayrıdır. Aynı ingress event replay'i ikinci kez sayılmaz. Başarısız/cancel işlem rezervasyonu iade eder, ingress kaydı kalır. Yeniden başlatma açık rezervasyonu kendiliğinden silmez; canlı worker olmadığı doğrulanmadan zaman aşımı rezervasyonu serbest bırakılmaz. Web adapter'ı istemcinin `platform=desktop` iddiasıyla 50 GB hakkı vermez.

**Henüz bağlı değil:** production upload/job API, gerçek Google login callback, aylık opaque cookie oluşturma/rotasyonu, quota UI ve desktop çevrimdışı akışı. Bu dosyalar canlı sayaç değildir. Uygulama hesap veritabanına migration çalıştırılmadı. Prototip yeni SQLite dosyalarını yalnız testlerde yarattı.

## Entegrasyon için gerekli kararlar ve öneri

1. **Sayım noktası:** başarılı doğrulanmış upload'ın kaynak baytı/adedi mi, yoksa başarılı medya işlemi mi? Öneri: ağ/depolama maliyeti için başarılı upload başına kaynak baytı+adet; aynı upload'ı yeniden işleme yeniden sayılmasın, yeniden upload yeni tüketim olsun. Bu seçenekte encoder hatası upload tüketimini iade etmez. Mevcut prototip alternatif başarılı işlem politikasını test eder; otomatik politika değişikliği yapılmadı.
2. **Havuz:** öneri web ve yerel masaüstü ayrı. 50 GB yerel hak web sunucusunda render hakkına dönüşmemeli. Kullanıcının bu ayrımı doğrulaması gerekiyor.
3. **Ay:** öneri UTC takvim ayı, rezervasyon anında sabitlenen dönem; gece yarısını geçen iş eski ayda kalır. Kullanıcıya saat dilimi açık gösterilmeli.
4. **Çevrimdışı:** yerel sayaç sadece bilgilendirme olabilir. Sunucu tarafından verilen rezervasyonlar çevrimiçi muhasebeyi destekler fakat değiştirilmiş masaüstü istemcisinin gerçek yerel iş hacmini kanıtlamaz. Kota için medya sunucuya yüklenmemeli; offline'a güvenilir sert kota vaadi verilmemeli.
5. **Kimlik:** auth cookie'sinden ayrı rastgele opaque aylık misafir kimliği; sunucuda hash/expiry, HTTPS'te Secure/HttpOnly/SameSite, CSRF ve mevcut Google state/PKCE/nonce bağlamı. Oturum süresi 1 saatken aylık kimlik onunla sıfırlanmamalı. Logout hesap tüketimini silmez. Cookie silme/gizli pencere/cihaz değiştirme kişiyi kesin tanımlamayı engeller; IP/fingerprint ile aşılmaya çalışılmamalı.
6. **Login sırasında upload:** mevcut `accounts.rotate()` aktif upload varsa 409 ile bekletiyor. Üretimde bu koruma kaldırılmadı. Önce upload güvenle finalize/release edilsin veya sunucu sahipliği transferi ayrı atomik tasarlansın. Prototip transfer yarışı gerçek OAuth/upload entegrasyonu testi değildir.
7. **Crash/expiry:** job durumu ve lease/heartbeat kanıtıyla orphan uzlaştırması, quota DB ile upload yayınlaması arasında recovery journal gerekir. Sadece saate bakıp aktif rezervasyonu iade etmek güvenli değildir. Retention/silme süresi ve cookie açıklaması da tanımlanmalı.

Bu kararlar netleşince onaylı sayılarla yerel API/auth entegrasyonu tamamlanıp gerçek callback simülasyonu, CSRF/ownership, disconnect, restart ve expiry testleri yapılmalı; sonra somut diff/test ile ayrı yayın değerlendirmesi yapılmalı.

## Kurulan rehberler ve gerçekten uygulanan ilkeler

`.agents/skills/PINNED-SOURCES.json`: dört skill, 22 metin dosyası, resmi URL/commit/SHA256. Hook, executable, npm lifecycle veya servis yok.

- Supabase `supabase-postgres-best-practices`, MIT: kısa transaction ve owner/scope/period index. SQLite kullanıldı; PostgreSQL/RLS test edildiği iddia edilmiyor.
- OpenAI `security-best-practices`, Apache-2.0: Python/FastAPI ve React referansları; API JSON ayrımı, güvenli HTML escaping, nesne sahipliği, sır taşımayan sayaç, secretsiz istemci.
- OWASP `security-guidance`, CC-BY-4.0: ASVS 15.4.2 / 2.3.3 atomik sınırlı kaynak rezervasyonu, 1.2.4 parametreli sorgu, 5.2.6 piksel kontrolü; 7.2/3.3 gerçek kimlik entegrasyonu için tasarım gereği. Tam ASVS uyumu iddia edilmiyor.
- wshobson `python-testing-patterns`, MIT: bağımsız temp DB/fixture, sınır parametreleri, thread yarışı, tekrar/cancel testleri. Projenin mevcut unittest yapısı korunarak yeni bağımlılık eklenmedi.

Lisans ve atıflar her skill altında korunmuştur. Kaynaklar ve kullanılan referanslar pinlenmiştir; dosyalar bir kota motoru veya otomatik güvenlik sertifikası değildir.
