# Kaynak araştırması ve tasarım kararları — 18.12.2026

Bu paket sıfırdan yazılmış özgün bir Python uygulamasıdır. Aşağıdaki depoların kaynak kodu paket içine kopyalanmadı, paketler çalışma zamanı bağımlılığı yapılmadı. Fikirler karşılaştırıldı ve geometrik/ardışık yöntemler bağımsız olarak uygulandı.

| Proje | Lisans (depo verisi) | Karar |
| --- | --- | --- |
| [pytrendline](https://github.com/ednunezg/pytrendline) | MIT | Gerçek tepe/dip temasları ve tolerans yaklaşımı benimsendi. README'nin açıkladığı kübik tarama yerine, son 4–10 onaylı pivot içinden sınırlı çift taraması. |
| [stock-pattern](https://github.com/BennyThadikaran/stock-pattern) | GPL-3.0 | Kırılım öncesi formasyon tespiti faydalı referans. GPL yükümlülüklerini gerektiren kaynak aktarımı yapılmadı; VCP/harmonik eklenmedi. |
| [TechnicalAnalysisAutomation](https://github.com/neurotrader888/TechnicalAnalysisAutomation) | MIT | Onaylı swing ve çizgi geometrisi fikirleri; depodaki eski NumPy bağımlılığı/farklı parça kodları yerine özgün uygulama. |
| [TradingPatternScanner](https://github.com/white07S/TradingPatternScanner) | CC BY-NC-SA 4.0 (pyproject.toml) | Doğrudan entegrasyon yok. Merkezli yumuşatma/simetrik filtreler, gelecekteki mumların etkisi ile yanlış geriye dönük sonuç verebilir; ardışık onay kullanılmalı. Yapay veri doğruluk yüzdeleri gerçek piyasa kanıtı değil. |
| [trendln](https://github.com/GregoryMorse/trendln) | MIT | Ek kaynak. Destek/direnç çizgisi alternatifleri; bağımlılık ve formasyon döngüsü nedeniyle eklenmedi. |
| [precise-patterns](https://github.com/BennyThadikaran/precise-patterns) | GPL-3.0 | Ek kaynak. Gerçek zamanlı yaklaşım ilgi çekici ancak README erken geliştirme olarak tanımlıyor; doğrudan bağlanmadı. |
| [mplfinance](https://github.com/matplotlib/mplfinance) | BSD tarzı | Grafik alternatifi. Donmuş olay geometrisini doğrudan Matplotlib ile çizebilmek için eklenmedi. |

Lisans metadata'sı GitHub API ve ilgili depoların README/pyproject dosyalarından kontrol edildi. Lisans adı tek başına hukuki değerlendirme yerine geçmez. Mevcut eski proje bir MIT lisans bildirimi içeriyor; bu bağımsız yeni sürümü kamuya açık yayımlamadan önce kullanıcı yeni kodun lisansını kararlaştırmalıdır. Eski telif bildirimi eski proje geçmişinden silinmemelidir.

## Resmî dokümanlar

- Binance [Spot REST API](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md): exchangeInfo, klines, 24hr ticker, server time.
- Binance [Market Data Only](https://github.com/binance/binance-spot-api-docs/blob/master/faqs/market_data_only.md) — anahtarsız piyasa verisi alan adı.
- Binance [genel API bilgisi ve istek limitleri](https://developers.binance.com/en/docs/products/spot/rest-api) — 429/418, Retry-After.
- GitHub [önbellek güvenliği ve sınırlamalar](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching).
- GitHub [zamanlama gecikmeleri](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows).
- Telegram [bot anahtarı](https://core.telegram.org/bots/tutorial).
- GitHub [açığa çıkmış gizli bilgilerin iptali](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).

## Gerçek geçmiş veri denemesi

- [BTCUSDT günlük CSV — simonfester/binance-ohlc-downloader](https://github.com/simonfester/binance-ohlc-downloader/blob/main/BTCUSDT-1d-2018-2023.csv)
- Git blob kimliği: 2841ea8348ef9dc087dc0156a6285248b61ef47b
- 1.857 benzersiz günlük mum, 2018-01-01–2023-01-31. Dosya kronolojik olarak sıralandı; tekrar ve günlük boşluk saptanmadı. Kaynak üçüncü tarafın Binance arşivinden çektiğini belirttiği eski veri; resmî ham arşivle bire bir karşılaştırma yapılmadı.
- Ham veri ZIP içine kopyalanmadı; yalnız kendi ürettiğimiz test sonuçları var. Tekrar üretmek için yukarıdaki CSV'yi indirip `python examples/repro_history.py kaynak.csv temiz.csv` ve sonra `python -m formasyon.backtest temiz.csv --timeframe 1d` çalıştırılabilir.
- Binance'in kendi geçmiş arşivi: [binance-public-data](https://github.com/binance/binance-public-data). 2025 sonrası spot arşiv zaman damgaları mikro saniyeye geçmiştir; bu CSV okuyucusu açıkça milisaniye bekler.

## V2.2 sınıflandırma düzeltmelerinin tanım dayanağı

Önceki incelemede kullanılan nitel formasyon tanımları: [kanal](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/chart-patterns/price-channel), [takoz](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/chart-patterns/falling-wedge), [yükselen üçgen](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/chart-patterns/ascending-triangle), [simetrik üçgen](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/chart-patterns/symmetrical-triangle), [çift tepe](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/chart-patterns/double-top-reversal), [fincan-kulp](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/chart-patterns/cup-with-handle). Yüzdesel eşikler kaynakların evrensel standardı değildir; deneysel mühendislik tercihleridir.
