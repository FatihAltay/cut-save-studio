# Gizlilik / Privacy

Cut Save Studio bir masaüstü uygulamasıdır. Hesap, telemetri, reklam veya analiz
yoktur. Dosyaların bilgisayarından çıkmaz.

Uygulamanın kendiliğinden yaptığı ağ bağlantıları:

| Ne zaman | Nereye | Ne gönderilir |
|---|---|---|
| Bir bağlantı açtığında | O bağlantının sitesi (yt-dlp üzerinden) | Sitenin her tarayıcıdan aldığı istekler |
| 6 saatte bir (indirme bileşeni) | `api.github.com`, `github.com/yt-dlp/yt-dlp` | Hiçbir kişisel bilgi; yalnız genel sürüm bilgisi istenir |
| "Yeni sürümü denetle" | `api.github.com` (bu projenin Releases sayfası) | Hiçbir kişisel bilgi |
| "Sponsorları çıkar" düğmesi | `sponsor.ajay.app` (SponsorBlock) | Yalnız video kimliği |
| Göz atma şeridi | Videonun sitesinin küçük resim sunucusu | Sitenin her tarayıcıdan aldığı istekler |

Hata kayıtları yalnız bilgisayarına yazılır ve hiçbir yere gönderilmez.

*English: no accounts, telemetry, ads or analytics. Network access is limited to
the sites you open, the public GitHub release metadata for updates, and
SponsorBlock (video ID only) when you press its button. Crash records stay on
your computer.*
