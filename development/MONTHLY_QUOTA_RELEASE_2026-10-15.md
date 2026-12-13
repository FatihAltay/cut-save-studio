# Aylık kota ve çevrimdışı masaüstü — yayın doğrulaması

Aktif dal: `fix/site-content-acceptance-local`, taban `9c29e56`. Bu rapor önceki `CONTENT_QUOTA_LOCAL_2026-10-15.md` içindeki kota prototipi/bekleyen onay ifadelerinin yerini alır. Kullanıcının birleşik kota + içerik yayını onayı kapsamında çalışıldı. Yeni ücretli hizmet, anahtar, analytics veya AdSense başvurusu yapılmadı.

## Uygulama

- Web ve masaüstü için ayrı SQLite aylık havuzlar, UTC takvim ayı. Misafir: video 200 MB, ses/fotoğraf ayrı 20 MB. Ücretsiz hesap web: 2 GB / 100 MB / 100 MB; masaüstü: 50 GB / 10 GB / 10 GB. Ondalık birimler. Dosya sayısı tutulur; yeni sayısal dosya kotası yoktur. Teknik tek dosya/çıktı/piksel sınırları ayrı kalır.
- Web yalnız tamamlanan ve gerçek medya türü doğrulanan kaynak yüklemesini sayar. Kısmi, reddedilen ve tamamlanmadan iptal edilen yüklemeler rezervasyonu bırakır. İşleme iptali/başarısızlığı tamamlanmış yüklemeyi iade etmez. Aynı yükleme yeniden işlenirken ücretlenmez; yeni yükleme yeniden sayılır. Ses/fotoğraf ve karşılaştırma önizlemesinin gereksiz yeniden yüklemeleri kaldırıldı.
- Rastgele HttpOnly/SameSite çerez ile misafir kimliği; veritabanında token özeti. IP veya donanım parmak izi yok. Kimlik çerezi 366 gün; aylık sıfırlama çerezi değiştirmekle değil ledger dönemiyle gerçekleşir. Kimlik üretimi ve depolama kapasitesi sınırlı. Misafir tüketimi doğrulanmış Google girişinde hesaba bir kez aktarılır. Etkin yükleme varken Google akışı kaybolmadan bekler.
- Masaüstü yerel SQLite sayacı; sunucunun cihaza ayırdığı pay, henüz eşitlenmemiş kaynak baytları düşülerek kullanılır. Varsayılan cihaz payı aylık havuzun %10'u; seçilen kaynak için gerektiğinde kalan havuzdan daha büyük pay alınabilir. Diğer cihazlara ayrılan pay tekrar verilemez. İlk bağlantısız açılışta pay yoksa işleme kabul edilmez; yeni ayda yeni pay için bağlantı gerekir.
- Medya dosyaları masaüstünden sunucuya gönderilmez. Eşitlemede rastgele cihaz/işlem kimliği, medya türü, boyut ve kabul zamanı gider. Yeniden açılış, aynı kaynak, yinelenen yanıt ve eşitleme tekrarları ikinci kez sayılmaz. Eski ayın geç gelen raporu eski aya yazılır. Saat geri alınırsa çevrimiçi doğrulama gerekir. Hesap değişimi ve sırası değişen eşitleme yanıtları eski bakiyeyi canlandıramaz.
- Dönüştürme, kurgu kaynakları, katmanlar, kurtarılan kuyruk, proje aktarımı ve kare dışa aktarma bağlantıları eklendi. Üretilen fotoğraf-video ara dosyası orijinal fotoğrafa bağlanır; ikinci kez sayılmaz. Eşitleme uygulama açıkken arka planda 60 saniyede bir yeniden denenir; hesap panelinden de başlatılabilir. DPAPI oturum saklama gerekli kullanım çerezini de korur.
- Kota metinleri/hesap ekranı ve gizlilik/kullanım koşulları güncellendi. Yeni ayrıntılı kota UI metinleri Türkçe/İngilizce; diğer UI dillerinde açık İngilizce fallback vardır. Hukuki kota metni Türkçe/İngilizce/Arapça. Önceki 31 dil içerik/404 düzeltmeleri korunur; tüm ürünün 31 dilde tam çevirisi iddia edilmez.
- Windows sürüm adayı `0.2.0-beta.9`. Paket veri dosyaları ve açık `--scs-quota-check` kapalı sentetik tanılaması eklendi. Eski beta8 paketi bu özelliğe sahip sayılmaz.

## Kanıt ve güvenlik incelemesi

Yerel kanıtlar `development/test-outputs/content-acceptance/`, `monthly-browser/`, `content-browser/` ve `design-evidence/source-filter/` altındadır. Son kesin sonuçlar yayın sonunda burada güncellenecek.

- Gerçek tarayıcı/API: yükleme → fotoğraf dönüşümünde yeniden saymama → misafir kota reddi → Google UI → tüketim claim → yeniden yükleme/oturum korunması PASS. **Google token değişimi mock callback ile yapıldı; gerçek üretim OAuth hesabı testi yapılmadı.**
- Gerçek Tk UI: yedi dönüşüm, üç kaynak dosyanın tek sayımı; çevrimdışı durum, tekrarlanan eşitleme tıklaması ve yeniden bağlantı PASS. Kullanılan yerel motor beta6-r8 doğrulanmış runtime; beta9 paketinin kendi motoru ayrıca CI'da doğrulanmalı.
- Ledger/API testleri: sınır altı/eşit/üst, eşzamanlı rezervasyon, kısmi iptal, claim yarışı, cross-session/CSRF, forged desktop/platform, on cihaz toplam rezervasyonu, kayıp commit yanıtı, yeniden açılış, ay geçişi, saat geri alma, hesap değişiminde eski yanıt ve SQLite yedek/geri yükleme senaryoları.
- İncelemede giderilenler: ses/fotoğrafın iki kez yüklenmesi; Google akışının etkin yüklemede silinmesi; kullanım çerezinin 401/yeniden açılışta kaybı; çapraz kilit sırası; farklı hesap veya uygulama örneğinden eski eşitleme yanıtı; Windows SQLite bağlantı kapanışı. Parametreli sorgu ve kısa atomik işlemler kullanılır. Ağ/medya işlemleri DB kilidi içinde çalışmaz. Yeni rota gövdeleri ve oranları sınırlıdır. Yeni sır/üçüncü taraf bağımlılığı eklenmedi.

## Bilinen sınırlar ve işletim

- Değiştirilebilir masaüstü istemcisi/yerel DB kurcalamaya karşı tam güvence vermez. Çerez silmek yeni misafir kimliği oluşturabilir. IP kimliği veya gizli fingerprint eklenmedi. Sunucuda desktop havuzu web işleme kotasını artırmaz.
- Kullanılmayan çevrimdışı cihaz payları ay sonuna kadar ayrılmış kalır. Başka cihazın çevrimdışı harcamadığını doğrulamadan pay geri alınmaz. Oturum açarken önceden verilmiş cihaz rezervasyonları/tüketim korunur; birleşim kotayı aşarsa yeni pay verilmez. Önceden verilmiş çevrimdışı haklar geriye dönük iptal edilmez.
- SQLite dosyaları mevcut `/data` kalıcı volume üzerinde tutulur. `accounts.sqlite3` ve `monthly-usage.sqlite3` işletim yedek kapsamına birlikte alınmalı; yerel SQLite backup/restore testi gerçek üretim volume geri yükleme testi yerine geçmez. Üretim verisi silinmedi; otomatik hesap/veri silme yaşam döngüsüne yeni davranış eklenmedi.
- Kota kayıtları medya adı/içeriği saklamaz; işlem/cihaz kimliği ve sayaçlar saklanır. Veri büyümesi izlenmeli. Canlı saldırı/yük testi, gerçek OAuth/posta gönderimi ve ücretli servis kurulumu yapılmadı. %100 güvenlik iddiası yoktur.

## Yayın kapısı

PR #24 üzerinde yayın adayı kaynak commit’i `3393ec4688c6c2e21f06a88e281677499ac8722f`. Web CI `38798422440`, Windows CI `38798413143`; terminal sonuç ve yayın kanıtı aşağıda tamamlanacak. Web CI, Windows beta9 paket kabulü, artifact hash/lisans kanıtı ve yeni indirme bağlantısı doğrulanmadan birleşik yayın tamamlandı denmeyecek. Üretimde Google/SMTP ayar adları mevcut; değerleri okunmadı veya rapora yazılmadı.


## Windows adayındaki hatalar ve düzeltme

Önceki `38785219599` adayı yayımlanmadı. `source_monthly_native_ui` gerçek dönüşümleri ve kota doğrulamalarını tamamladıktan sonra eksik sonuç klasörüne yazarken hata verdi; klasör oluşturma eklendi. Aynı testte son worker tamamlanmadan pencere kapatma yarışı vardı; artık kalıcı dönüşüm kuyruğunun tamamlanması da beklenir.

`frozen_resize` ve `frozen_layer` ilk cihaz tahsisi olmadan kapalı test ortamında işlem başlatıyordu. Testlere üretim kota sınıflarını kullanan izole yerel servis bağlandı, gerçek sunucu tahsisi alındı ve servis çevrimdışı yapıldı. Kota kontrolü kaldırılmadı veya sahte sınırsız bakiye verilmedi. Normal uygulama servis seçimi değiştirilmedi.

Düzeltme sonrası yerel gerçek UI testi PASS; yedi dönüşümde üç kaynak, tekrarlı eşitleme ve yeniden bağlantı doğrulandı. Resize: gerçek ölçek, codec, 60 kare, şeffaflık, çift başlatma, önizleme kapatma ve iptal PASS. Layer: 60 kare, 15–44 kare görsel aralığı, ses zamanlaması, önizleme, kurtarma, iptal ve değiştirilmiş kaynak reddi PASS. Kanıtlar: `development/test-outputs/monthly-native-recheck.log`, `beta9-resize-final/results.json`, `beta9-layer-recheck/results.json`.

Plan karşılaştırmasında eski “Aylık kota uygulanmıyor” ifadesi kaldırıldı; ücretsiz web/masaüstü kaynak havuzları ve çevrimdışı cihaz payı açıklanır. Plus/Pro satış veya kota vaadi eklenmedi. TypeScript ve Vite üretim derlemesi PASS. Gerçek üretim Google OAuth testi çalıştırılmadı.


## Son aday kabulü

- Paket kaynağı: `3393ec4688c6c2e21f06a88e281677499ac8722f`, sürüm `0.2.0-beta.9`.
- [Web CI 38798422440](https://github.com/FatihAltay/Cut-Save-Studio---GitHub/actions/runs/38798422440): SUCCESS; TypeScript, istemci/Python grupları, gerçek dönüşüm matrisi ve Docker kontrolü.
- [Windows CI 38798413143](https://github.com/FatihAltay/Cut-Save-Studio---GitHub/actions/runs/38798413143): SUCCESS, 21/21 PASS. Kaynak monthly UI, çoklu cihaz ledger, DPAPI, DND; frozen source/resize/layer/drop/quota; kurulum, paket runtime/medya ve kullanıcı dosyalarını koruyan kaldırma dâhil.
- Kurulum dosyası: `CutSaveStudio-0.2.0-beta.9-windows-x64-setup.exe`, `225578070` bayt.
- SHA-256: `e2706287efb76bbff7fd26d202aad58e8f08ad78f2315b15816f282a0f734d99`.
- Yerel aday hash/boyut ve test özeti/kaynak commit eşleşmesi PASS; kanıt `../beta9-candidate-final/installer/verification.json` ve `../beta9-candidate-final/evidence/build/ci/release-checks/summary.json`.
- Lisans envanteri testi PASS, fakat lisans kapanışı **REVIEW_REQUIRED**. Paket **UNSIGNED**; temiz PC insan kabulü ve gerçek üretim Google OAuth **NOT_TESTED**. Bu sınırlar public sürüm notlarında korunur.


## Public paket doğrulaması ve eşzamanlı web düzeltmesi

[Windows beta9 public release](https://github.com/FatihAltay/cut-save-studio-downloads/releases/tag/v0.2.0-beta.9) yayımlandı. EXE public adresten kimlik bilgisi olmadan yeniden indirildi; tam boyut/hash ve `SHA256SUMS.txt` eşleşmesi PASS. Kanıt: `../beta9-public-download/verification.json`. Yerel katalog sözleşmesi ve gerçek beta9 manifest seçimi PASS. İlk katalog testinde sandbox geçici dizin yazımı engellendi; çalışma alanına ait geçici dizinle yeniden çalıştırma geçti.

Başka çalışma tarafından PR24'e eklenen `45572196e663db6f39ed591b5d6a61a7be2f56a6` korundu ve fast-forward alındı. Web yükleme rezervasyonu ile süre kaydı artık tek SQLite commit'inde yazılır; dört ek HTTP regresyonu vardır. [Web CI 38800641685](https://github.com/FatihAltay/Cut-Save-Studio---GitHub/actions/runs/38800641685) SUCCESS. Ayrıntı: `MONTHLY_QUOTA_REVIEW_2026-10-15.md`. Bu web sunucusu düzeltmesi Windows istemcisini değiştirmez; yayımlanan Windows paketinin kaynak kimliği `3393ec4` olarak doğru biçimde korunur. Son manifest/rapor commit'i paket yeniden derlemesi gibi sunulmaz.
