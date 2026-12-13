# Media Studio Pro geliştirme ortamı

Çalıştırılan tek kaynak kökteki StudioPro.py dosyasıdır. app/StudioPro.py korunmuş aynadır;
run_dev.py bu ikinci kopyayı import etmez. Kaynak değişiklikleri kökte yapılır.
run_dev.py sadece test penceresinin adını, ayar/geçmiş/çıktı yollarını ve süreç PATH'ini ayarlar;
pano takibini kapatır. Çerezler test ortamına bağlanmaz. Normalizasyon ve indirme mantığı aynı kalır.

## Çalıştırma (projenin ana klasöründen PowerShell)

```powershell
.\development\.venv\Scripts\python.exe -u .\development\run_dev.py
```

Test penceresi zaten açıksa ikinci kopyayı açmayın. Pencerenin kapatma düğmesiyle kapatabilirsiniz.
İlk otomatik başlatmanın günlükleri logs/startup.stdout.log ve logs/startup.stderr.log içindedir.

## Medya testine hazırlık

media/ klasörüne kendi test videonuzun KOPYASINI, örneğin real-sample.mp4 adıyla koyun.
Yerel sunucu yalnızca media/ içeriğini 127.0.0.1 üzerinden sunar; proje/çerez/yedek klasörlerini sunmaz.
Sunucu başlamadıysa ayrı terminalde:

```powershell
.\development\.venv\Scripts\python.exe -u .\development\serve_media.py
```

Uygulama bağlantısı: http://127.0.0.1:8765/real-sample.mp4
fixtures-smoke.mp4 teknik doğrulama için üretilmiş sentetik videodur; gerçek konuşma/müzik testi yerine geçmez.
Sunucu terminalden başlatıldıysa Ctrl+C ile durdurulur. Otomatik başlatmanın PID kaydı state/server.pid içindedir.

## İlk gerçek medya testleri

1. MP4 video, normalizasyon kapalı, tam indirme.
2. 0–3 ve 6–9 saniye: iki kesit; toplam yaklaşık 6 saniye, sıra ve A/V senkronu.
3. Kesitlerin sırasını değiştirip tekrar kontrol.
4. Yalnızca bir kesitte normalizasyon; dosya adındaki / kaynaklı hata olasılığını kaydet.
5. İki kesitte ayrı normalizasyon; -17 LUFS ve dB alanına -17 ayrı testlerdir.
6. Kaynak/çıktı kesitlerinde integrated LUFS, true peak ve sample peak ölçümlerini ayrı değerlendir.

Her testte ayarlar, FFmpeg stderr ve çıktı süresi/akışları kaydedilmeli. Hatalı indirme dalı ham geçici
dosyayı silebildiği için test medyasının aslı bu çıktı klasöründe bulunmamalı.

## Ortam kayıtları

- environment.json: kullanılan Python, FFmpeg/FFprobe konum ve sürümleri
- original-python-packages.json: ana Python ortamının salt okunur paket dökümü
- requirements.txt: mevcut kurulumdan alınan doğrudan bağımlılık sürümleri
- requirements.lock.txt: sanal ortamın kurulum sonrası paket dökümü
- logs/fixture-probe.json: FFprobe medya doğrulaması
- state/: test ayarları ve geçmişi
- output/: yalnızca test çıktıları

Geliştirme ortamı taşınabilir değildir; .venv mevcut Python kurulumuna bağlıdır.
Python/FFmpeg veya sistem PATH'i değiştirilmedi.
