# TradeSekansı V2.2 — Geometri ve sınıflandırma düzeltmesi
18 Aralık 2026 | Yerel test sürümü | GitHub'a aktarılmadı.

## Karar
V2.1'in sınıflandırma denetiminde bulunan 6 farklı etiket, 3 belirsiz yapı ve fincan-kulp yanlış kabulleri düzeltildi. Yeni motor aynı etiket kurallarını uygulayan denetimden geçiyor; bu gerçek piyasa doğruluğunun %100 olduğu anlamına gelmez. Kârlılık optimizasyonu yapılmadı. Önerilen sonraki adım, yeni ve uzman tarafından etiketlenmiş örneklerle kör doğrulama ve canlı dry-run.

## 1. Kodda değişenler
- Üst ve alt çizginin toplam hareketi ilk formasyon genişliğine bölünür. Mutlak ATR eğimiyle isimlendirme yapılmaz. Gerçek fitil temaslı çizgi ve ortak çizgi seçimi korunur.
- İlk genişliğe göre %10'a kadar hareket yatay kabul edilir. Kanal için genişlik değişimi en fazla ±%15; üçgen/takoz için en az %20 daralma. %15–20 daralma geçiş bölgesi, uygun olmayan eğim eşleşmesi ve belirgin genişleme kesin sınıflandırılmaz. ATR minimum genişlik, temas, kırılım ve retest ölçülerinde kullanılmaya devam eder.
- Dört temaslı kanal/üçgen/takoz/bayrak **temel yapı**, beş veya daha fazla temaslı yapı **çok temaslı** olarak JSON ve grafik/Telegram'da ayrılır. Dört temas otomatik olarak reddedilmez; 5+ temas başarı olasılığı anlamına gelmez. Eski en az 2 üst + 2 alt temas, en az üç geçiş ve temasların zamana yayılması kontrolleri korunur.
- Çift tepe/dip farkı, önceki 0,85 ATR sınırının yanında formasyon derinliğinin en fazla %25'i olmalıdır.
- CUP için geçmişte en az 10 mumluk ölçülebilir yükseliş (%45 fincan derinliği veya 1,5 ATR'nin büyüğü), benzer kenar yükseklikleri ve dipte iki ayrı yamaçta yuvarlaklık/bekleme şartı getirildi. Keskin V dip kontrolü yalnız merkezdeki mum sayısına bırakılmadı. Sol ve sağ yamaçların normalize kapanış eğrileri ayrı ayrı doğrusal V ile karşılaştırılır. Bunlar deneysel mühendislik eşikleridir, evrensel teknik analiz standardı değildir.
- Aynı mum/yön ve aynı fiyat seviyesine sahip adaylar, veya küçük pencerenin en az %60'ı örtüşüp seviyeleri 0,35 ATR içinde olan adaylar tek olay olarak gruplanır. Ana etiket mevcut geometrik kalite sırasından gelir; alternatif çizgilerin tarihi/temasları/seviyeleri JSON'da ayrı tutulur ve Telegram'da farklı etiketler belirtilir. Gelecekteki getiri ile etiket seçilmez. Retest/failed tek ana seviye üzerinden takip edilir. Önceki durum anahtarına uygun olarak gerçekten farklı seviyelerde aynı tür/yön/mum varsa yalnız en iyi ana olay yayınlanır; bu kapsam sınırlamasıdır.
- Mevcut kapanmış mum, pivot onayı, hacim, kırılım tamponu, retest, zaman dilimi, Telegram ve GitHub Actions yapısı korundu. Otomatik işlem emri yoktur.

## 2. Aynı gerçek verilerle önce/sonra
Binance BTCUSDT, ETHUSDT, SOLUSDT, XRPUSDT, AVAXUSDT; TradingView hacimli günlük CSV. 1.550 kapanmış mum. Başlangıçlar 10–12 Şubat 2026, son mum 17 Aralık 2026; 18 Aralık açılmış fakat kapanmamış mum hariç tutuldu. İki yönlü varsayılan sıkı tarama. Önceki 49 yapı bu veri üzerinde tekrar üretildi.

| Ölçüm | V2.1 | V2.2 |
|---|---:|---:|
| Ana olay üretmiş benzersiz yapı | 49 | 43 |
| Ana + birleştirilmiş alternatif benzersiz yapı | 49 | 51 |
| Aynı geometrik ölçütlerle uyumlu ana yapı | 40 | 43 |
| Farklı etiketli ana yapı | 6 | 0 |
| Belirsiz / inceleme gerektiren ana yapı | 3 | 0 |
| Ana ve alternatif sınır yapısı (kanal/üçgen/takoz) | 44 | 47 |
| Oluşum + onaya kadar gövde kesişimi | 0 | 0 |
| Oluşum + onaya kadar fitil kesişimi | 0 | 0 |
| BREAK + WEAK + EXTENDED | 44 | 36 |
| BREAK (hacim/mum onaylı) | 15 | 11 |
| Birbirine yakın aynı yön/mum kırılım çifti (yeni gruplama ölçütü) | 7 | 0 |
| NEAR + kırılım + RETEST + FAILED toplam olay | 125 | 104 |

51 yapının 47'si sınır çifti (35 temel 4 temaslı, 12 en az 5 temaslı), 4'ü çift tepe/diptir. 43 ana yapının 39'u sınır çifti, 4'ü çift tepe/diptir. Aynı kırılımın alternatif çizgisi ayrı bir işlem sinyali değildir.

Uyum sayısı 43/43 ana, 51/51 tüm yapı: motor ve denetim aynı yeniden tanımlanmış geometrik eşikleri kullanır. Bu nedenle bu bir **kurala uygunluk/regresyon testi**, bağımsız precision/recall veya gelecekteki başarı ölçümü değildir. Formasyon olarak algılanmayan gerçek yapıları sayacak uzman etiket seti bulunmuyor. Kesişim denetimi çizginin oluşum başlangıcından pivot onayına kadardır; kırılım mumu ve sonrasındaki uzantı kesişimleri bu sayıya dahil değildir. Dönüş formasyonlarının geçersizlik seviyeleri, sınır çizgisi denetimiyle karıştırılmaz.

### Gerçek olaydaki değişim per parite
| Parite | Eski kırılım | Yeni kırılım |
|---|---:|---:|
| AVAX | 10 | 8 |
| BTC | 6 | 7 |
| ETH | 5 | 6 |
| SOL | 6 | 4 |
| XRP | 17 | 11 |

Kırılım tanımı: BREAK, WEAK, EXTENDED. 36 eski ayrı parite/tarih/yön grubunun 32'si yeni sürümde korunuyor. Yeni gruplar yok; dört grup artık bulunmuyor: AVAX 17 Aralık yukarı; SOL 27 Mart ve 2 Nisan aşağı; XRP 8 Kasım aşağı. Bu dört kayıp fırsatın kârlı olup olmadığı test edilmedi. Aynı gündeki farklı seviyeli/geometrili olay sayıları ayrıca değişti. Daha az sinyal, daha iyi kazanç anlamına gelmez.

## 3. Eski dokuz şüpheli yapının denetimi
Aşağıdaki ikinci sütun V2.1'de saklanan orijinal çizgilerin V2.2 kurallarıyla yeniden değerlendirilmesidir; tam tarayıcı yeniden çalıştırıldığında başka bir pivot penceresi seçebilir veya sinyal çıkmayabilir.

| Eski etiket / ilk olay tarihi | Aynı geometriye V2.2 kararı | Yeniden tam tarama |
|---|---|---|
| AVAX 19.08, yükselen üçgen | Simetrik üçgen | Aynı gün simetrik üçgen (değişen pivot penceresi) |
| ETH 30.10, yatay kanal | Alçalan kanal | Aynı pivot, aynı gün alçalan kanal |
| SOL 17.03, yatay kanal | Yükselen kanal | Aynı pivot, aynı gün yükselen kanal |
| XRP 06.10, simetrik üçgen | Yükselen üçgen | Eski pencere sinyali çıkmadı; aynı gün farklı yükselen takoz |
| XRP 01.08, yatay kanal | Alçalan kanal | Aynı pivot alçalan kanal; aynı gün birleşik olayda alternatif çizgi |
| XRP 29.10, yatay kanal | Alçalan üçgen | Aynı pivot, aynı gün alçalan üçgen |
| AVAX 16.12, alçalan kanal | Sınıflandırılmadı | O gün bu olay yok |
| XRP 05.11, alçalan kanal | Sınıflandırılmadı | Eski şekil yok; farklı takozun başarısızlık olayı var |
| SOL 27.03, çift tepe | Derinliğe göre tepe farkı %26,3; reddedildi | Eski çift tepe yok; önceki kanal retest olayı var |

Kesin düzeltme iddiası eski çizgilerin geometrik kuralına ilişkindir; örneğin XRP 6 Ekim'de aynı eski pencere için yeni yükselen üçgen bildirimi gönderildiği iddia edilmez.

## 4. Kontrollü doğrulama
| Test | Eski | Yeni |
|---|---:|---:|
| 168 ideal geometrik vaka: beklenen etiket | 146 | 168 |
| 168 ideal vaka: farklı etiket | 10 | 0 |
| 168 ideal vaka: ret | 12 | 0 |
| 15 sentetik pozitif sınıfın doğru ana kırılım etiketi | 15 | 15 |
| Pozitif örneklerde aynı mum/yön ek ana kırılım etiketi | 6 | 0 |
| 3 yanlış CUP örneğini reddetme | 0 | 3 |
| Otomatik yazılım testi | 34/34 | 45/45 |

Ek kontroller: 8 sınıf × 5 fiyat ölçeği × 3 oluşum süresi (120 vaka); eski kanal/takoz eşik çakışmaları; belirsiz/genişleyen şekillerin reddi; farklı dip konumunda U/V ayrımı; alternatif çizgilerin tek olaya eklenmesi ve farklı seviyelerin ayrılması; çıktı metadata ve ileriye bakış kontrolleri.

143 gerçek veri önekinde (örneklenen tarihler ve bütün olay tarihleri) tam seriyle aynı ana/alternatif olay imzaları üretildi. Ayrıca 15 sentetik serinin bütün uygun önekleri önceki testte doğrulanıyor. Bu sonuç eklenen mumların önceki olay etiketini ve seviyesini değiştirmediğini bu testlerde gösterir; her olası veri ve rolling pencere için mutlak repaint garantisi değildir.

## 5. Geometri eşik duyarlılığı — 24 kombinasyon
Yataylık %8/10/12; paralellik %12/15/18; daralma %18/20/22. Çakışan paralellik/daralma kombinasyonları çıkarıldı. Varsayılan 36 kırılım olayı (32 ayrı parite/tarih/yön grubu); varyantlar 32–36 olay. Varsayılanın 32 tarih/yön grubundan 29–32'si, 36 tarih/yön/ana etiket birleşiminden 32–36'sı komşu eşiklerde korunuyor. Yeni tarih/yön grubu 0–1. Bu veri setinde sonuç tek bir eşik değerine tamamen bağımlı görünmüyor; farklı veri ve formasyonlarda duyarlılık artabilir. Getiriye göre eşik seçilmedi.

## 6. Dosyalar ve tekrar üretme
- `examples/validation_v22/before.json`, `after.json`: iki sürümün karşılaştırılabilir sonuçları, gerçek yapıların çizgileri/temasları ve olaylar.
- `examples/validation_v22/sensitivity.json`: 24 eşik denemesi.
- `examples/validation_v22/negative_and_positive.json`: kontrollü CUP ve 15 olumlu formasyon denetimi.
- `examples/validation_v22/charts/`: AVAX, ETH, SOL ve XRP'nin aynı olay tarihindeki önce/sonra grafikleri.
- `examples/validation_v22/test_log.txt`: 45 otomatik yazılım testi.
- `tests/test_classification_v22.py`: yeni kalıcı regresyon testleri.
- `examples/validate_v22.py`, `examples/sensitivity_v22.py`, `examples/disputed_charts_v22.py`: yeniden üretim araçları.

Python 3.12; NumPy ve Matplotlib mevcut ortamda kullanıldı. Ham kullanıcı CSV'leri pakete eklenmedi. Tekrar çalıştırmak için CSV klasörü gerekir; V2.1 motoru ile eski sonuç tekrar üretmek için PYTHONPATH önce V2.1 köküne ayarlanabilir.

## 7. Kontrol edilemeyenler
- Gerçek insan etiketli bağımsız kör veri, kaçırılan formasyonlar, gerçek piyasa precision/recall.
- OBO/TOBO, bayraklar ve fincan-kulp bu güncel gerçek veri örneğinde olay üretmedi; sentetikte çalışıyor ancak gerçek piyasa doğrulaması yok.
- Yeni ve görülmemiş dönemler, gerçek dakikalık/saatlik/haftalık çeşitlilik, canlı veri sağlayıcı ve Telegram teslimi, GitHub Actions çalışması.
- Kârlılık, komisyon sonrası getiri ve al-tut karşılaştırması: bu geometri düzeltme işinde yeniden test edilmedi. Eski V2 araştırmaları V2.2'ye ait değildir.
- GitHub deposu değiştirilmedi.

Öneri: yeni sürümü önce ayrı bir GitHub dalında kuru tarama (dry-run) ile çalıştırın. Doğru şekilleri test etmek için özellikle 4 temaslı adayları elle inceleyin; sonra daha önce görülmemiş veriyle ölçüm yapın.
