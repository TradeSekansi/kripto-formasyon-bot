# TradeSekansı Kripto Formasyon v2.0 — Araştırma ve Test Raporu
**18 Aralık 2026 | Paket: bağımsız yeni sürüm | GitHub'a aktarılmadı**

## 1. Sonuç

Çalışan bir çevrimdışı test sürümü hazırlandı. Kod, eski projeye yama yapılmadan sıfırdan yazıldı. 15 formasyon için tanımlı kurallar, kapanmış mumlarla ardışık olay tarama, canlı çalışma için Binance/Telegram bağlantı kodu, durum kaydı, çizim ve testler bulunur.

**Canlı entegrasyon ve yatırım güvenilirliği onaylanmış değildir.** Aşağıdaki yapay örnekler formasyonların doğru tasarlanmış örneklerde beklenen sonuca ulaştığını gösterir; gerçek piyasadaki duyarlılık ve yanlış pozitif oranını ölçmez.

## 2. Kaynak kararları

- pytrendline (MIT): gerçek fitil/pivot temasları ve ihlal toleransı yararlı; tam kübik tarama 500+ parite için tercih edilmedi.
- stock-pattern (GPL-3.0): kırılım öncesi tanım ve grafik fikri yararlı. Bağımlılık veya kaynak kopyası yok.
- TechnicalAnalysisAutomation (MIT): teğet geometri ve pivot fikirleri referans, uygulama özgün.
- TradingPatternScanner (CC BY-NC-SA 4.0): ticari kullanım kısıtı ve merkezli yumuşatma riski nedeniyle bağımlılık yok.
- Ek incelenenler: trendln (MIT), precise-patterns (GPL-3.0, erken geliştirme), mplfinance (BSD tarzı). Bu sürüm için doğrudan import gerekmedi.
- Tam kaynak ve lisans bağlantıları pakette KAYNAKLAR.md içinde. VCP ve harmonik modeller yeni, ayrı doğrulama yapılana kadar eklenmedi.

## 3. Çevrimdışı doğrulama

**30/30 unittest testi geçti.** Python 3.12.16, NumPy 2.3.5, Matplotlib 3.10.8. Güncelleme sonrası final test logu examples/test_log.txt.

- 15/15 formasyon yapay pozitif örneğinde beklenen yönde BREAK tespit edildi: DB, DT, IHS, HS, üç üçgen, iki takoz, üç kanal, iki bayrak ve CUP.
- Çift dip/tepe boyun çizgisi ortadaki ekstremuma eşit. Fincan/kulp örneğinde sol/sağ rim ve kulp ayrı; 60 mumluk fincan geometrisi saklandı.
- 15 örnekte her uygun veri öneki ile tam veri sonuçları karşılaştırıldı; olay kimliği, fiyat seviyesi ve ATR toleransında fark gözlenmedi.
- Sağ pivot onayı gelmeden pivot mevcut değil; kırılım formasyon doğuşundan sonraki mumda.
- Açık ve kapanış sınırındaki mumlar ayrıldı; boşluk, bozuk OHLC ve eski veri reddedildi.
- Fitil penetrasyonu, geometrik kesişme, düşük hacimli WEAK, retest sonrası gecikme, derin başarısız retest, long-only, düz fiyat negatif örneği ve aynı tip aynı mum tekrarları test edildi.
- SQLite tekrar engelleme / cursor, eksik Telegram anahtarı, test mesajı yükü, PNG oluşturma ve hata gizleme testleri geçti.
- Sahte Binance ve Telegram ile tam dry-run, normal bildirim, ikinci çalışmada tekrar engelleme, ilk çalışmada gönderim hatasının sonraki turda telafisi, Binance 418 durumunda yeni isteklerin durması ve tüm paritelerde veri hatasında işin başarısız çıkması doğrulandı.
- Backtestte sonraki açılışta giriş, aynı mum stop önceliği, gap stop ve komisyon testi geçti.
- Python sözdizimi ve 3 workflow dosyasının YAML ayrıştırması geçti. GitHub Actions koşullarının gerçek koşucuda yürütülmesi test edilmedi.

## 4. Performans

522 adet yapay fiyat serisi × 360 kapanmış mum = 187.920 mum.
Yerel **yalnız formasyon motoru** ölçümü: **13,496 saniye**.
Toplam 8.834 tarihsel olay, yalnızca kıyaslama çıktısıdır; canlı bildirim sayısı ya da başarılı sinyal anlamına gelmez.
Bu ölçüm tek çalışma, rastgele/yapay fiyatlar, ağ ve Telegram olmadan alınmıştır. Eski sistemin gerçek 19 dakika 41 saniyelik GitHub turuyla doğrudan hız oranı hesaplanamaz. Ağ, API sınırları, bağımlılık kurulumu, grafik ve gönderim süreleri dahil değildir.
Reprodüksiyon: examples/benchmark.py ve examples/benchmark_log.txt.

## 5. Tek pariteli gerçek geçmiş veri denemesi

Kaynak: [BTCUSDT-1d CSV](https://github.com/simonfester/binance-ohlc-downloader/blob/main/BTCUSDT-1d-2018-2023.csv), 1.857 benzersiz gün, 2018-01-01 – 2023-01-31. Kaynak üçüncü taraf, resmî arşiv uygunluğu bağımsız doğrulanmadı. Ham CSV pakette dağıtılmıyor; kaynak ve dönüştürme talimatı KAYNAKLAR.md dosyasında.

Parametreler değiştirilmeden %70/%30 kronolojik bölümleme; ayrım 23.07.2021. Test protokolü: sadece long ve BREAK, sonraki mum açılışında giriş, 1,8 ATR stop, 2R hedef, %0,20 gidiş-dönüş komisyon, aynı mumda stop önceliği, gap'te açılış fiyatı. İşlem başına sermayenin tamamı, tek pozisyon; maliyet dışında kayma/spread yok; açık işlem dönem sonunda kapanıştan tasfiye. Geri çekilme sadece kapanmış işlem özsermayesinden hesaplandı, gün içi maksimum kayıp değildir.

| Metrik | İlk dönem (%70) | Ayrı tutulan son dönem (%30) |
| --- | ---: | ---: |
| İşlem | 13 | 4 |
| Net bileşik getiri | +%63,41 | **-%30,48** |
| Al-tut (komisyon dahil) | +%134,94 | -%28,52 |
| Kapanmış işlem düşüşü | -%19,56 | -%30,48 |
| Kazanan işlem | %61,54 | %0,00 |
| En iyi 1 işlem hariç | +%31,52 | -%26,81 |
| En iyi 2 işlem hariç | +%15,09 | -%19,50 |

İki dönem de **30 işlemin altında — yetersiz örneklem.** Al-tut ilk dönemde botu geçti; ikinci dönemde bot daha fazla zarar etti. Son dönemde dört işlem de negatif. Kâr gösterilmediğinde bu bulgu saklanmadı. Holdout'ta 1,5 / 1,8 / 2,1 ATR stop alternatiflerinde net getiri sırasıyla -%26,06 / -%30,48 / -%34,70; üçünde de 4 işlem. Bu alternatifler raporlama içindir, son dönemden kazanan parametre seçilmedi. Parametre başarısının kanıtı değildir. Bu eski tek BTC veri seti tüm kripto piyasasını temsil edemez; mevcut likidite evreni geçmişte yeniden kurulmadı. Piyasada işlem açmak için kullanılmaya hazır bir strateji olarak değerlendirilmemeli.

Tam işlem listeleri: examples/btc_historical_backtest.json. 

Ek tarihsel nedensellik kontrolü: BTC serisinde 360 mumluk kayan pencereler, 11 mum aralıkla tam tarihsel hesapla karşılaştırıldı. Son mumun formasyon/olay/yön/seviye (6 ondalık) listesinde 137 karşılaştırmada gözlenen fark 0. Bu, her olası fiyat serisinde değişmezlik garantisi değildir; ATR ilk değerinin ve pencere sınırının diğer örneklerde etkisi olabilir.

## 6. Bilerek alınan tasarım kararları

- Likidite filtresi: 1 milyon USDT son 24 saatlik hacim; ayarlanabilir. Sabit coin dışlama listesi başlangıç listesidir, evrensel değil.
- Varsayılan 1d/long-only; yalnız BREAK ve RETEST Telegram, diğer olaylar tarama raporunda. RETEST'in ilk kırılım kalitesi metinde belirtilir.
- 3+3 pivot, 14 ATR, 20 mum RVOL, 0,12 ATR kırılım, 1,30x hacim, 2 ATR uzaklık, 12 mum retest, 180 mum formasyon üst sınırı; kullanıcı tarafından belirlenmedi, başlangıç eşikleridir. Çeşitli parite ve zaman dilimlerinde bağımsız test şart.
- 50 grafik/mesaj denemesi üst sınırı, 5 mum telafi penceresi ve 360 mum veri penceresi; uzun kesintilerde eksik zaman aralığı özet raporda belirtilir.
- Günlük otomasyon korunur; kısa zaman dilimlerine geçerken zamanlama değiştirilmelidir.
- Matplotlib dışında ek grafik veya formasyon kütüphanesi yok; Python standart HTTP istemcisi ve SQLite kullanılır. Otomatik emir, kaldıraç, özel Binance API anahtarı yok.
- Her iki yönde doğru taraf koşulu simetrik; çizgiyi kıran mum çizgi kurulumuna alınmaz. Çizgiler küçük ATR toleransıyla temas edebilir, sıfır fitil ihlali iddiası yoktur.
- Cache kaybında, zaman aşımında veya Telegram teslim/alındı kaydı arasında tam tekil bildirim garantisi yoktur. İlk tur sadece son kapanmış mum; eski botun DB'si taşınmadı.
- Yeni sürüm için kullanıcı kamuya açık lisans kararı vermedi; herhangi bir açık kaynak kaynak kodu kopyalanmadı. GitHub'da lisans ve eski telif bildirimi ayrıca ele alınmalıdır.

## 7. Test edilemeyenler / yayın öncesi zorunlu kontrol

- GitHub Actions ortamında yeni dosyaların gerçek kurulumu, bağımlılık yükleme, cache geri yükleme/kaydetme.
- Binance canlı verisi ve API limitlerinin gerçek koşucuda 500+ pariteye etkisi.
- Kullanıcının yeni Telegram token'ı ile gerçek fotoğraf ve konu kimliği.
- En az 30 işlem içeren, birden çok parite ve zaman dilimini kapsayan bağımsız modern tarihsel veri taraması; maliyet, seçilim ve delist etkileri.
- Gerçek insan etiketli pozitif/negatif grafik setinde formasyon precision/recall ölçümü.
- Çok küçük ve çok illikit paritelerde doğru davranış; uzun süreli oturumlarda gerçek gecikme.

**Karar:** İlk aşamada dry-run olarak çalıştırılabilir test paketi. Piyasa başarısı / ticari kullanıma hazır üretim yazılımı olarak kabul edilmemelidir. Gerçek otomasyon ancak yeni token ile bağlantı ve sınırlı tarama doğrulandıktan sonra açılmalı. GitHub'a hiçbir dosya push veya commit edilmedi.
