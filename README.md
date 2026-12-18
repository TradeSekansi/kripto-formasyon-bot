# TradeSekansı — Kripto Formasyon Botu v2.2.1

Binance Spot USDT paritelerini tarayan, yalnızca **kapanmış mumlarla** çalışması tasarlanan Python botu. Telegram'a formasyon grafiği ve olay açıklaması gönderir. Borsada emir vermez, API anahtarı istemez.

> **V2.2:** 45 çevrimdışı yazılım testi, 168 ideal şekil ve 5 paritede 1.550 günlük kapalı mum karşılaştırması tamamlandı. Bütün formasyonların gerçek piyasa doğruluğu kanıtlanmadı. Canlı Binance / Telegram / GitHub Actions entegrasyonu henüz doğrulanmadı; strateji kârlılığı test edilmedi. İlk çalışma mutlaka deneme (dry-run) olmalı.

## Önce güvenlik

Eski projede açık kaynak içinde Telegram token'ı bulunuyordu. BotFather'dan eski token'ı iptal edip yeni token üretin. Yeni anahtarı GitHub Secrets dışında bir yere yazmayın. Bu ZIP'te eski token veya sohbet kimliği yoktur. Bot token'ı bulunmadığında canlı çalışma başlamaz.

## iPhone üzerinden kullanım

Bu paket önce inceleme ve test için hazırlanmıştır; mevcut GitHub deposu değiştirilmemiştir.

GitHub'a aktarım aşamasında eski Python dosyaları ve eski workflow'lar ile birlikte çalıştırmayın. Yeni dosyalar depo kökünde olmalı; .github gizli klasörü de aktarılmalı. Eski otomasyonu devre dışı bırakmak, çift bildirimleri önlemek için önemlidir. Mevcut depo yedeklenmeli; yeni sürüm ayrı dalda doğrulanmalıdır. Kodu elle düzenlemeniz gerekmiyor.

1. GitHub projesinde **Settings → Secrets and variables → Actions** menüsünü açın.
2. **Secrets** bölümünde yeni `TELEGRAM_BOT_TOKEN` ve `TELEGRAM_CHAT_ID` kayıtlarını oluşturun. Konu başlıklı Telegram grubunda isteğe bağlı `TELEGRAM_THREAD_ID` girin.
3. **Actions → Formasyon v2 çevrimdışı testler** bölümünde son çalışmanın yeşil olduğunu kontrol edin.
4. **Actions → Telegram v2 bağlantı testi → Run workflow**. Bu, gerçek bir test mesajı gönderir.
5. **Actions → Kripto Formasyon v2 (Telegram) → Run workflow**. İlk deneme için pariteleri `BTCUSDT,ETHUSDT,SOLUSDT`, zaman dilimini `1d` bırakın ve **dry_run açık** olsun.
6. Çalışma bittiğinde **Artifacts** bölümündeki tarama raporunu indirin. Kapanmış mum, seviye ve grafikler birbiriyle uyuşuyorsa ikinci denemede dry_run kapatılabilir.
7. Zamanlama varsayılan olarak her gün 00:10 UTC (Türkiye'de 03:10). GitHub Actions zamanlaması kesin saat garantisi vermez.

### Ayarlar (Actions → Variables)

| Değişken | Varsayılan | Anlamı |
| --- | --- | --- |
| SYMBOLS | boş | Aktif spot USDT çiftleri, likidite filtresinden sonra |
| TIMEFRAMES | 1d | 15m,30m,1h,2h,4h,6h,8h,12h,1d |
| MIN_QUOTE_USDT | 1000000 | Son 24 saat USDT işlem hacmi; 0 yaparsanız eşik kaldırılır |
| WORKERS | 6 | Eşzamanlı veri istekleri |
| CANDLE_LIMIT | 360 | Her parite için çekilen mum, 280–1000 |
| CATCHUP_BARS | 5 | Cursor varsa kaç geçmiş mumun telafi edileceği, 1–20 |
| ALERT_STAGES | NEAR,BREAK,RETEST | Telegram'a gidecek olaylar |
| WICK_TOLERANCE_ATR | 0 | Sıfırda formasyonun fitilini dahi kesmez; gürültü toleransı istenirse 0–0,12 ATR (gövde hiçbir zaman kesilemez) |
| SIDE | long | long: yalnızca yukarı; both: iki yönlü teknik gözlem |
| MAX_ALERTS | 50 | Tur başına en fazla grafik/bildirim denemesi (1–200) |

Seçilen tüm pariteler, elle belirtilenler dahil, aktif Spot USDT ve 24 saatlik hacim filtresinden geçer. Bilinen sabit coin bazları elenir; liste yeni sabit coinler çıktıkça güncellenebilir. Uygun olmayan pariteler özet raporunda sayılır.

**Önemli zaman dilimi tercihi:** Varsayılan otomatik iş günlük mumlar içindir. 4h taramayı otomatikleştirmek için cron'u `10 */4 * * *`, 1h için `10 * * * *` yapmanız gerekir. 15m için `10,25,40,55 * * * *` düşünülebilir, ancak yoğunluk ve API sınırları nedeniyle önce küçük bir liste ile test edin. Birden fazla zaman dilimi etkinleştirildiğinde gerek duyduğunuz en kısa dilime göre zamanlayın. Kısa zaman dilimleri günlük cron'da tüm kapanışları yakalamaz; 5 mumluk telafi de eksik kalabilir. GitHub Actions gerçek zamanlı bir servis değildir.

## Formasyonlar

15 sınıf: Çift Dip, Çift Tepe, OBO, Ters OBO, Yükselen Üçgen, Alçalan Üçgen, Simetrik Üçgen, Yükselen Takoz, Alçalan Takoz, Yükselen Kanal, Alçalan Kanal, Yatay Kanal, Boğa Bayrağı, Ayı Bayrağı, Fincan ve Kulp.

VCP ve harmonik formasyonlar bilinçli olarak bu sürüme eklenmedi. Onlar için ayrı kurallar ve geçmiş doğrulama gerekir.

### Formasyon motoru

- Yerel **fitil** pivotu solda 3 ve sağda 3 mum ile onaylanır; pivot ancak sağdakiler kapandığında bilinir. Geçmişe sinyal koyulmaz.
- Aynı yönlü yeni pivot daha uçtaysa değiştirilir; daha önce doğmuş formasyonun geometrisi değişmez.
- Üçgen, takoz ve kanallar iki tarafın gerçek onaylı fitil pivot çiftlerinden **birlikte** optimize edilir. Bağımsız en iyi iki çizginin yanlış kombinasyonu zorlanmaz. Her tarafta en az iki aralıklı temas, toplamda en az üç destek/direnç geçişi, uçların temaslarla temsil edilmesi ve şekil eğimleri kontrol edilir.
- Yeni sınıflandırıcı ilk formasyon genişliğine göre eğimleri ölçer: yataylık %10, kanal genişlik değişimi en fazla ±%15, daralma en az %20. Geçiş bölgesi ve genişleyen yapılar kesin sınıflandırılmaz. ATR yalnız minimum boyut ve temas/kırılım gibi volatiliteye bağlı şartlarda kullanılır.
- Dört temaslı sınır yapıları temel, beş ve üzeri çok temaslı olarak raporlanır; temas sayısı bir başarı olasılığı değildir.
- Varsayılan sıkı mod: oluşum başlangıcından pivot onayına kadar **gövde ve fitil kesişimi yok** (yalnız kayan nokta hata payı). İsteğe bağlı küçük fitil toleransı dahi gövde ihlaline izin vermez. Kırılım öncesi tek yönlü yapının ters sınırı ihlal edilirse eski formasyon iptal edilir.
- Grafiklerde düz çizgi gerçek oluşum, kesik çizgi ileri uzantıdır; uzantı ilk kırılımda durur. Retest sabit kırılım seviyesini kullanır. İşaretler gerçek fitil fiyatında, yakın temaslar ayrı gösterilir. Kırılım mumunun çizgiyi kesmesi doğal olarak beklenir. İleri uzantı oluşumun parçası değildir; hatalı canlı fiyat projeksiyonu garantisi yoktur.
- Çift dip/tepe boyun çizgisi iki oluşum **arasındaki** ekstremumdur. OBO/TOBO iki boyun pivotundan hesaplanır. Fincan uzunluğu ve kulp gerçek pivotlarıyla saklanır. Çift tepe/dip farkı kendi derinliğinin %25’iyle de sınırlıdır. Fincan-kulp için önceki yükseliş ve iki ayrı yamaçta yuvarlak dip kontrolü vardır; keskin V kabul edilmez.
- Formasyonun doğuş tarihi pivot onay tarihidir. Kırılım için **en erken bir sonraki kapanış** geçerlidir. Onaylanmamış formasyonların geçmiş kırılımları geriye dönük sinyal olmaz.
- 180 mumluk formasyon üst sınırı, 32 mumluk aktif izleme yaşı, 12 mumluk retest süresi. Parametreler deneysel, kârlılık için optimize edilmemiştir.

### Bildirim görünümü

Her Telegram bildirimi tek portre görseli ile gönderilir: üstte gerçek mum ve hacim grafiği, altta ana formasyonun temsili şeması. Şema fiyat verisi veya tahmin değildir. Mesaj açıklaması kırılım bilgilerini ve varsa alternatif geometrinin adını içerir. Varsayılan olarak NEAR, BREAK ve RETEST (yalnız yukarı yön) açıktır. GitHub Variables içinde önceden ALERT_STAGES tanımlandıysa yeni varsayılanı geçersiz kılar; NEAR,BREAK,RETEST olarak güncellenmelidir. Retest, önceden zayıf kırılımdan da gelebilir ve ilk kırılımın aşaması açıklamada belirtilir.

### Olaylar

| Kod | Açıklama |
| --- | --- |
| NEAR | Fiyat çizginin doğru tarafında, 0,65 ATR içinde |
| BREAK | Çizgiye göre kapalı mum geçişi; hacim >=1,30x, mum yönü ve kapanış konumu uygun |
| WEAK | Gerçek kapanış geçişi ancak hacim/mum kalitesi koşulu eksik |
| EXTENDED | Kırılım sonrası uzaklık 2 ATR'den fazla; kesin takip fırsatı değil |
| RETEST | Sonraki mumlarda sabit kırılım seviyesine dönüş ve doğru tarafta kapanış; ilk kırılımın kalitesi ayrıca gösterilir |
| FAILED | Derin fitil veya seviyenin ters tarafında kapanış nedeniyle retestten önce takip iptali |

ATR referansı kırılımda önceki kapalı mumun ATR'sidir; çizgi geçiş tamponu formasyon doğuşundaki ATR'nin 0,12 katıdır. Hacim, önceki 20 **mumun** ortalamasına bölünür. Retest seviyesi ilk kırılımın sabit seviyesidir (eğimli çizgi sonradan yeniden hesaplanmaz). Retestten sonra ilgili izleme biter; sonraki işlem yönetimi bu botun kapsamı değildir.

Kanal yapısının aşağı kırılımı sadece SIDE=both ile bildirilir; bu, spotta short emri anlamına gelmez. Formasyon kalitesi çizgisel bir sıralamadır, olasılık veya alım-satım puanı değildir.

### Rapor ve tekrar kontrolü

- `output/summary.json`: Taranan, yetersiz veri, hata, elenen, olay, bildirim ve ertelenen sayıları.
- `output/events.json`: Seviye, fiyat, ATR, hacim, oluşum ve onay zamanı; gönderim seçilmese bile tespit edilen son olaylar.
- `output/charts/`: Olay anındaki donmuş geometriyle kapanmış mum ve hacim grafiği.
- SQLite, yalnız başarılı bildirimin anahtarını ve son taranan mumu yazar. İlk tarama sadece son kapanmış mumu kullanır. İlerleyen turlarda en fazla CATCHUP_BARS geçmiş mum telafi edilir. Bildirim sınırına gelirse raporda ertelenenler gösterilir, ilgili paritenin cursor'u ileri alınmaz.
- Aynı mum/yön ve aynı seviyedeki veya örtüşen pencerelerde yakın seviyedeki yapılar tek olay olarak birleştirilir. Ana şekil geometrik kaliteye göre seçilir; alternatiflerin tam çizgileri ve seviyeleri JSON’da `alternative_patterns` alanında saklanır. Retest/failure tek ana kırılım seviyesinden izlenir. Eski sürümle uyumlu olarak aynı tür/yön/mum için en yüksek kaliteli tek ana olay tutulur; farklı seviyeli aynı tür fırsatlar bu nedenle elenebilir. Dış bildirim filtresi ek güvence olarak devam eder.
- GitHub cache kalıcı veritabanı garantisi vermez: kayıp/temizleme halinde tekrar bildirimi veya kaçırılan geçmiş olay olabilir. Telegram bağlantısı belirsiz kesilirse gerçek teslim ile DB yazımı atomik değildir. Tam bir "exactly once" garantisi yoktur.
- Dry-run, SQLite veritabanını ve Telegram'ı değiştirmez; en fazla 10 örnek grafik üretir.

## Testler / araştırma

- Yerel çalıştırma: `python -m unittest discover -s tests -v`
- Örnek CPU testi: modül yolundan `PYTHONPATH=. python examples/benchmark.py`
- CSV backtest: `python -m formasyon.backtest tarihsel.csv --timeframe 1d --output output/backtest.json`
- CSV sütunları: open_time_ms, open, high, low, close, volume, isteğe bağlı quote_volume. Kronolojik, aralıksız ve kapanmış mumlardan oluşmalı.
- Son %30 dönem ayrıdır; %0,20 gidiş-dönüş komisyon, sonraki açılışta giriş, gap'te açılış fiyatı, stop/hedef aynı mumda stop önceliği. Basit bir araştırma protokolüdür, portföy simülasyonu değildir.
- `examples/legacy_v2/sentetik_cift_dip.png` gerçek işlem sinyali değildir.
- `examples/legacy_v2/btc_historical_backtest.json` eski sürümün tek parite araştırmasıdır; V2.2 sonucu değildir.
- V2.2 sonuçları için `TEST_RAPORU.md`, `KAYNAKLAR.md` ve `examples/validation_v22/`.
- Verileri yeniden karşılaştırmak: `PYTHONPATH=. python examples/validate_v22.py --data /csv-klasoru --cutoff 2026-12-18 --output output/validation.json --prefix`. Orijinal TradingView CSV’leri gerekli; paket içinde yer almaz.
- Eşik duyarlılığı: `PYTHONPATH=. python examples/sensitivity_v22.py --data /csv-klasoru --cutoff 2026-12-18 --output output/sensitivity.json`.

**Riskler:** sabit eşikler piyasa ve zaman dilimine göre başarısız olabilir. Güncel evren ile geçmiş backtest evreni farklıdır. Likidite, spread ve kayma geçmişte tüm evren için modellenmemiştir. Test sonucu yatırım önerisi veya garanti değildir.

Arşiv: GEOMETRI_TEST_RAPORU.md ve examples/geometry/ V2.1 geometri denetimidir. V2_ESKI_TEST_RAPORU.md ve examples/legacy_v2/ V2 arşividir. Hiçbiri V2.2 işlem performansı değildir.

## Bu dal yalnızca Telegram testi
`telegram-v221-test` dalı bir kez gönderilecek açıkça TEST olarak etiketli sentetik grafik mesajını dener. Otomatik piyasa taraması, zamanlanmış iş veya gerçek işlem emri yok. Ana dal değişmez.
