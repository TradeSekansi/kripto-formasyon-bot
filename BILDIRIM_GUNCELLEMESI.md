# V2.2.1 — Telegram bildirim güncellemesi
18 Aralık 2026

- Her mesaj tek Telegram fotoğrafı ve fotoğraf açıklaması olarak gönderilir. Görselin üst bölümünde gerçek kapanmış mum/hacim grafiği, ilgili formasyonun gerçek sınır çizgileri ve olay seviyesi bulunur. Alt bölümde ana formasyonun bağımsız temsili çizimi yer alır; temsili çizim fiyat tahmini değildir.
- 15 formasyon için ayrı, özgün şema vardır. Alternatif formasyon adları (varsa) metinde, alternatif ayrıntılar JSON'dadır; tek şemada birden fazla farklı formasyonu karıştırmaz.
- Varsayılan bildirimler NEAR, BREAK, RETEST (yukarı yön) olarak değiştirildi. NEAR sadece kapanmış mumla; gün içi canlı fiyat uyarısı değil. GitHub'da önceden belirlenmiş ALERT_STAGES değişkeni varsa bu varsayılanı geçersiz kılar. Kullanıcı açıklamasında belirtildi.
- Retest zayıf/uzak ilk kırılımdan da üretilebilir; mesaj ilk kırılımın aşamasını gösterir.
- V2.2 formasyon motoru bire bir korunmuştur; önceki geometri raporu bu motorun sonuçlarını anlatır. Bu güncellemede kârlılık veya yeni veri testi yapılmadı.
- 49/49 çevrimdışı yazılım testi başarılı. 15 şema görsel olarak kontrol edildi. Kırılıma yakın mesajının sahte Telegram bağlantısıyla (mock) tek fotoğraf olarak gönderildiği ve ikinci taramada tekrarlanmadığı doğrulandı. Gerçek Telegram, Binance ve GitHub Actions bağlantıları doğrulanmadı. Bu rapor ilk yerel bildirim güncellemesi sırasındaki durumu özetler. Daha sonra ayrı test dalında 49 test geçti; canlı gönderim Secrets eksikliği nedeniyle tamamlanmadı.
- Örnek: kullanıcının AVAXUSDT günlük geçmiş verisinde 8 Mayıs 2026 mumunun kapanışıyla oluşan onaylı yukarı simetrik üçgen. Bu geçmiş örnektir, güncel bir sinyal değildir.
