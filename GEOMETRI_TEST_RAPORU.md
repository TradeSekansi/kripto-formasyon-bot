# TradeSekansı V2.1 — Geometri odaklı çizim motoru
18 Aralık 2026 | GitHub deposu değiştirilmedi.

## Amaç
Kârlılığa göre formasyon seçmek değil; gerçek fitil temaslarına dayanarak doğru destek/direnç sınırlarını çizmek. İşlem filtresi (RVOL 1,30, mum kapanışı, kırılım tamponu, retest, risk) değişmedi. Yeni motor geometrik geçersizlik nedeniyle bazı eski olayları üretmez; önceki kârlılık sonuçları yeni sürüme taşınamaz.

## Matematiksel değişiklikler
- V2 iki tarafın en iyi çizgisini bağımsız seçiyor, sonra şekli sınıflandırıyordu. V2.1 sınırlı pivot penceresindeki bütün uygun üst/alt çiftleri birlikte değerlendiriyor. Her çizgi gerçek teyitli fitil pivotundan geçiyor, en az iki ayrı temas, yayılım, temas hatası ve fitil sapması kontrol ediliyor.
- En az üç ardışık sınır değişimi ve pencere uçlarının temasla temsil edilmesi gerekiyor. Destek/direnç eğimi, daralma ve paralellik önceki formasyon koşullarına göre sınıflandırılıyor. Skor, gelecekteki getiriyle optimize edilmedi.
- Sıkı varsayılan: gerçek oluşum ve son pivotun sağındaki teyit mumlarında gövde **ve fitil** çizgiyi kesemez. Floating-point için yalnızca sayısal epsilon kullanılır. Küçük fitil gürültüsü istenirse WICK_TOLERANCE_ATR=0–0.12; gövde her durumda kesilemez. Varsayılan sıfır.
- Tek yönlü formasyonda kırılım öncesi karşı yapısal sınır delinirse eski formasyon düşer. Örneğin BTC/USDT Mart–Nisan 2026 eski çift dip, daha düşük dip oluştuğu halde kırılım gösteriyordu; V2.1 bu yapıyı iptal etti.
- Benzer yapıları birleştirirken örtüşme büyük pencereye oranlanır; iki sınır birkaç tarihte karşılaştırılır, farklı ölçekler gereksiz elenmez. Daha önce doğmuş yapı geçmişe doğru yeniden çizilmez.
- Grafik: düz çizgi oluşum; kesik çizgi kırılıma uzatma. Uzatma ilk kırılımda durur; retest varsa sabit kırılım seviyesi çizilir. Temas noktaları gerçek mum fitilinde gösterilir, yakın temas çizgi üzerinde sahte temas noktası değildir. Boyun çizgisi ve invalidasyon ayrılır; fincanda yapay V çizilmez; bayrakta direk gerçek pivotlarla gösterilir.
- JSON olay raporunda çizgi başlangıç zamanı ve fiyatı, mum başına eğim, gerçek fitil/çizgi fiyatları ve yapısal pivot tarihleri bulunur.

## Veri ve yöntem
- Kullanıcının 2026 hacimli BTC/ETH/SOL/XRP/AVAX günlük Binance dosyaları: 1.550 kapanmış mum, 18 Aralık açık mum hariç. AVAX aynı iki dosyadan uzun olanı kullanıldı.
- Önceki araştırmada kullanılan üçüncü taraf Binance OHLCV arşivi: 40 altcoin + BTC, 68.619 mum; https://github.com/mdeacey/binance-crypto-coins-prices . Kaynağın resmi borsadan birebir doğrulaması yapılmadı.
- 46 veri dizisi, toplam 70.169 mum. Her iki motor, aynı veri, aynı iki yönlü tarama, benzersiz ve en az bir olay üretmiş geometriler. Yalnız kanal, üçgen, takoz, bayrak olmak üzere 10 sınıfın iki sınırı denetlendi. Reversal 5 sınıfın sentetik örnekleri ayrıca test edildi; bunlar iki sınır kesişim sayısına dahil değil.
- Oluşum başlangıcı–son yapısal pivot (bayrakta direk değil sıkışma başlangıcı) ve pivot onayına kadarki kısa uzantı ayrı ölçüldü. Kesişim: ATR normalizasyonu sonrası 1e-8 üstü gerçek pozitif penetrasyon. Kırılım mumundaki kesişim ve sonraki öngörü çizgileri bu ölçümün dışında.

## Karşılaştırma
| Ölçüt | V2 | V2.1 sıkı |
|---|---:|---:|
| Benzersiz olaylı formasyon | 6.579 | 2.685 |
| Oluşumda gövde kesişimi | 256 | 0 |
| Oluşumda fitil kesişimi | 2.431 | 0 |
| Pivot onay kuyruğunda gövde kesişimi | 833 | 0 |
| Pivot onay kuyruğunda fitil kesişimi | 2.394 | 0 |
| 2026 kullanıcı verisinde benzersiz çizim | 137 | 44 |
| 2026 çizimlerinde gövde kesişimi | 7 | 0 |
| 2026 çizimlerinde fitil kesişimi | 59 | 0 |
| Ortalama geometrik temas sayısı (toleranslı temas dahil) | 4,197 | 4,257 |

Sıkı mod yaklaşık %59,2 daha az çizim üretiyor. Bu, hatalı çizgileri dışlama karşılığında geçerli sayılabilecek gürültülü şekilleri kaçırma ihtimalidir. 0 geometrik ihlal, formasyon adının mutlaka doğru olduğu anlamına gelmez. İnsan tarafından etiketlenmiş tüm gerçek grafiklerin karşılaştırması yapılmadı; hassasiyet/duyarlılık veya kârlılık kanıtı değildir.

## Testler
- 34/34 yerel Python unittest başarılı, 15 sentetik formasyon sınıfı korunuyor.
- Sentetik prefix testleri ve 5 güncel paritede 100/175/250/tüm mum öneklerinde 20 ayrı yeniden tarama: geçmiş olay kimliği, seviyesi ve donmuş çizgiler aynı. Bu, denenen sabit başlangıç pencerelerinde nedensellik kanıtıdır; gerçek zamanlı değişen veri kaynağı veya pencere kayması için evrensel garanti değildir.
- Ek testler: küçük fitil toleransında dahi gövde ihlali reddi, birinci bağımsız aday uymadığında ikinci çizginin birlikte seçilmesi, yeni düşük dip ile eski çift dip iptali, sentetik çizgilerin onaya kadar gövdeyi kesmemesi.
- Beş gerçek grafik görsel kontrol: AVAX alçalan kanal, AVAX alçalan takoz, SOL simetrik üçgen, XRP alçalan kanal, XRP çift tepe. Bunlar examples/geometry klasöründe.
- Kâr/zarar backtesti bu sürümde tekrar çalıştırılmadı; canlı Binance/Telegram/GitHub Actions bağlantısı test edilmedi. Kullanıcıya ZIP ve rapor verildi; GitHub'a yüklenmedi.

## Kanıt ve tekrar
- examples/geometry/audit_v2.json ve audit_v21.json: her geometrinin zaman/eğri ihlal ölçümleri.
- examples/geometry_audit.py: dosyalardan yeniden ölçüm, ağ erişimi yok; komut açıklaması başta.
- examples/geometry/test_log.txt: test sonucu.
- Ham üçüncü taraf ve kullanıcı CSV dosyaları pakete eklenmedi. Bunlar önceki veri dosyalarıdır. Önceki v2 kârlılık raporları yeni motor için geçerli değildir.
