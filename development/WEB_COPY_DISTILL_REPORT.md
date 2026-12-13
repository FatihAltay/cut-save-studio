# Web metin sadeleştirmesi — 2026-10-15

Durum: yerelde tamamlandı; push, PR, merge veya yayın yapılmadı.
Dal: `feat/web-copy-distill-20261015`
Taban main: `7e7e07201a668776d41c90176a5ddc1ee9f18981`.

## Değişiklikler

- Dönüştürme ekranında tekrarlanan toplu işlem açıklaması ve kaynak ayarı açıklaması açılabilir ayrıntılarda birleştirildi. Tema/işlem değişikliğine ilişkin sürekli yardım cümlesi kaldırıldı.
- Çözünürlükte sığdırma ve yeniden kodlama açıklamaları ayrıntılara taşındı. Gerçek 8,39 MP / 8192 px limit açıklaması görünür kaldı.
- Genel kapsayıcı/codec/bitrate öğretici metni ayrıntılara taşındı. Seçilen codec için uyumluluk ve kalite bilgisi, geçersiz seçim uyarıları görünür kaldı.
- Masaüstü indirme ve mobil uygulama alanlarındaki yinelenen tanıtım paragrafları kaldırıldı. İndirme düğmeleri, sürüm/boyut, sistem gereksinimleri, test/lisans belirsizliği ve yayınlanmamış platform bilgisi korundu. Referansın indirme kartı olduğu netleştikten sonra sistem gereksinimleri ve temiz bilgisayarda manuel test/lisans incelemesi eksikliği açılabilir ayrıntılara taşındı. İç PARTIAL / REVIEW_REQUIRED kodları, 31 dilde kullanıcıya yönelik açıklamayla değiştirildi. Kısa imzasız uyarısı ve indirme düğmesi ayrıntıların dışında görünür kaldı.
- İmzasız indirme düğmesinin hemen altında görünür ve aria-describedby ile bağlantılı uyarı eklendi. Türkçe metin tam olarak: “Bu sürüm dijital olarak imzalanmamıştır. Tarayıcınız veya Windows, indirme ya da kurulum sırasında uyarı gösterebilir.” Güvenlik uyarısı atlatma talimatı yok.
- Yardım gövdesi açılabilir ayrıntıya alındı; gizlilik, koşullar, hakkında ve iletişim gövdeleri bu değişiklikten hariç tutuldu.
- CSS, genel yerleşim, ana eylemler, iş mantığı, hesap akışı ve masaüstü kodu değiştirilmedi. Kuyruk kurtarma/7 gün saklama, dosya limitleri ve masaüstüne proje aktarma sınırlamaları korunuyor.

## Ölçüm ve testler

Gerçek React bileşenleri, yerel sahte API ve genel erişimli sayfa metadatası kullanıldı. Hesap veya kişisel veri kullanılmadı. Edge başsız tarayıcıda 1440×1000 ve 390×1000 viewport test edildi.

- Ana ekran görünür sözcük sayısı: 610 → 474 (yaklaşık %22 azalma; aynı koşullar).
- İndirme sayfası masaüstü: 570 → 531; yeni zorunlu imza uyarısı dahil.
- Kurgu ekranı kontrol örneği: görünür metin ve düzen değişmedi; masaüstü/mobil hata ve taşma kontrolü geçti.
- TypeScript noEmit: PASS.
- Vite üretim derlemesi: PASS, 90 modül. CSS çıktısı aynı kaldı (`index-DNk7Uald.css`).
- 19 istemci test dosyası: PASS.
- Dosya bırakma tarayıcı regresyonu: PASS; çoklu dosya, seçici, meşgulken tekrar, yanlış tür, iptal, katman, proje içe aktarma, iç kurgu taşıma ve yeniden bağlama.
- 31 dilde anahtar kapsamı, boş/yer tutucu metin, yeni uyarıda İngilizce fallback ve Türkçe tam metin: PASS.
- 124 ekran/boyut/dil kontrolü: PASS; sayfa taşması ve JavaScript hatası yok. Açılabilir ayrıntılar Enter ile açılıp kapanıyor. İmza uyarısı kapalı details içinde değil; indirme bağlantısıyla erişilebilirlik ilişkisi doğru.

Aşağıdaki her dilde aynı yeni metin/anahtar kontrolü, iki ekranın masaüstü ve mobil taşma kontrolü, klavye ayrıntı kontrolü ve görünür uyarı kontrolü yapıldı. RTL sütunu yalnız ilgili yeni metnin yönünü doğrular; mevcut genel yerleşim değiştirilmedi.

| Dil kodu | Yeni metin / fallback | Masaüstü + mobil | Klavye / görünür uyarı | RTL |
|---|---|---|---|---|
| tr | PASS | PASS | PASS | Uygulanamaz |
| en | PASS | PASS | PASS | Uygulanamaz |
| de | PASS | PASS | PASS | Uygulanamaz |
| es | PASS | PASS | PASS | Uygulanamaz |
| pt | PASS | PASS | PASS | Uygulanamaz |
| nl | PASS | PASS | PASS | Uygulanamaz |
| fr | PASS | PASS | PASS | Uygulanamaz |
| it | PASS | PASS | PASS | Uygulanamaz |
| ru | PASS | PASS | PASS | Uygulanamaz |
| ar | PASS | PASS | PASS | PASS |
| uk | PASS | PASS | PASS | Uygulanamaz |
| az | PASS | PASS | PASS | Uygulanamaz |
| tk | PASS | PASS | PASS | Uygulanamaz |
| uz | PASS | PASS | PASS | Uygulanamaz |
| kk | PASS | PASS | PASS | Uygulanamaz |
| ky | PASS | PASS | PASS | Uygulanamaz |
| ug | PASS | PASS | PASS | PASS |
| tt | PASS | PASS | PASS | Uygulanamaz |
| ba | PASS | PASS | PASS | Uygulanamaz |
| gag | PASS | PASS | PASS | Uygulanamaz |
| crh | PASS | PASS | PASS | Uygulanamaz |
| kaa | PASS | PASS | PASS | Uygulanamaz |
| kum | PASS | PASS | PASS | Uygulanamaz |
| nog | PASS | PASS | PASS | Uygulanamaz |
| sah | PASS | PASS | PASS | Uygulanamaz |
| cv | PASS | PASS | PASS | Uygulanamaz |
| tyv | PASS | PASS | PASS | Uygulanamaz |
| kjh | PASS | PASS | PASS | Uygulanamaz |
| alt | PASS | PASS | PASS | Uygulanamaz |
| cjs | PASS | PASS | PASS | Uygulanamaz |
| krc | PASS | PASS | PASS | Uygulanamaz |

## Çalıştırılmayanlar ve kalan sınırlar

- Ana dili konuşan kişiyle dil/üslup doğrulaması yapılmadı; özellikle bölgesel diller yayın öncesi dil incelemesinden geçirilmeli. Otomatik kapsam testleri dilsel doğruluk garantisi değildir.
- Önceden var olan TR/EN ağırlıklı yardım metinlerinin diğer dillerde İngilizce fallback davranışı değiştirilmedi. Yeni üç metin anahtarı 31 dilin tamamında var; tüm sitenin tam çevrilmiş olduğu iddia edilmez.
- Gerçek ekran okuyucu, Safari/Firefox, fiziksel mobil cihaz ve canlı hesap akışı test edilmedi. Bu iş için backend/native testleri yeniden çalıştırılmadı; backend/native değişikliği yok.
- Referans `libfile_cb5fffcd8b38819186abd7492f5c7ca3`: desteklenen Library aktarımının ilk denemesi ağ kısıtında başarısız oldu. Aynı yerel hedefe tek sınırlı retry dosya öznitelikleri aşamasında `os.setxattr` Windows desteği bulunmadığından başarısız oldu. Nihai yerel dosya oluşmadı, referans görüntü incelenmiş sayılmadı.
- İstenen frontend-design / Impeccable distill rehberleri mevcut repo ve yerel beceri dizinlerinde bulunamadı; paket kurulmadı.
- Library yükleme rehberi ve güncel üç yardımcı yeniden erişilebilir olduğunda dokuz görsel için desteklenen toplu yükleme denendi. Yardımcı `Library prepare_uploads is not available` hatasıyla hazırlıkta durdu; hiçbir başarılı Library dosyası sonucu dönmedi. Başlatılan akış doğrudan yazmayla değiştirilmedi veya izin kısıtı aşılmadı. Library teslimi hâlâ engelli; son görseller yerelde korunuyor.

## Yerel kanıtlar

Çalışma alanının `web-distill-evidence` kardeş dizininde:
- `before-home-1440.png`, `after-home-1440.png`, `before-home-390.png`, `after-home-390.png`.
- `before-desktop-1440.png`, `after-desktop-1440.png`, `before-desktop-390.png`, `after-desktop-390.png`.
- `before-edit-1440.png`, `after-edit-1440.png`, `before-edit-390.png`, `after-edit-390.png`.
- `after-ar-*.png` ve `after-ug-*.png`: RTL görünüm kanıtları.
- `before-results.json`, `after-results.json`, `all-locales-results.json` ve tekrar çalıştırılabilir `capture.cjs`, `all-locales.cjs`.

## Kullanıcı / sonraki adım

Yerel önce/sonra görselleri ve çeviriler gözden geçirilmeli. Library aktarım desteği düzeldiğinde bu mevcut görseller aynı desteklenen akışla kaydedilebilir. Bu sadeleştirme henüz yayımlanmadı; mevcut canlı site değişmedi. Kullanıcı dosyaları silinmedi ve açık kullanıcı uygulamaları kapatılmadı.
