# 📈 Kripto Formasyon Tarayıcı & Telegram Grafik Botu (GitHub Actions Uyumlu)

Bilgisayar veya ücretli sunucu olmadan, **tamamen telefondan ve GitHub Actions üzerinden** 7/24 çalışan kripto formasyon tarama ve Telegram görselli bildirim botu.

## 📱 Telefondan Kurulum Rehberi (Bilgisayarsız)

### 1. Telegram Bot Token ve Chat ID Alın
1. Telegram'da **@BotFather** ile sohbet açıp `/newbot` yazın, botunuza bir ad verin ve verilen **Token** bilgisini kopyalayın.
2. Oluşturduğunuz bota Telegram'dan girip **Başlat (Start)** tuşuna basın.
3. Telefon tarayıcısında şu adresi açın (`<TOKEN>` yerine kendi token'ınızı yazın):
   `https://api.telegram.org/bot<TOKEN>/getUpdates`
4. Açılan metinde `"chat":{"id": 123456789}` kısmındaki sayıyı kopyalayın (bu sizin **Chat ID** değerinizdir).

### 2. GitHub Deposu Oluşturun ve Dosyaları Yükleyin
1. Telefon tarayıcısından **github.com**'a girin (masaüstü görünümü gerekmez) ve **New repository** ile yeni bir **Private (Gizli)** repo açın (örneğin `kripto-formasyon-bot`).
2. İndirdiğiniz zip dosyasını telefonunuzun **Dosyalar** uygulamasında açın.
3. GitHub'da reponuzun içinde **Add file → Upload files** seçeneğine dokunun ve klasör içindeki tüm Python dosyaları ile `requirements.txt` dosyasını yükleyip **Commit changes** deyin.
4. `.github/workflows/` klasörü telefonlarda gizli klasör olarak görünmeyebilir. Eğer yüklenmediyse GitHub'da **Add file → Create new file** diyerek şu iki dosya yolunu tek tek oluşturup içeriklerini yapıştırın:
   - `.github/workflows/pattern-scanner.yml`
   - `.github/workflows/test-telegram.yml`

### 3. Telegram Bilgilerini GitHub Secrets'a Ekleyin
1. Reponuzda **Settings → Secrets and variables → Actions** menüsüne girin.
2. **New repository secret** ile şu iki gizli anahtarı ekleyin:
   - `TELEGRAM_BOT_TOKEN` → BotFather'dan aldığınız token
   - `TELEGRAM_CHAT_ID` → Kendi Chat ID numaranız
3. *(İsteğe bağlı)* Aynı sayfadaki **Variables** sekmesinden `SYMBOLS` (örn. `BTCUSDT,ETHUSDT,SOLUSDT`) ve `TIMEFRAMES` (örn. `15m,1h,4h`) değerlerini istediğiniz zaman telefondan değiştirebilirsiniz.

### 4. Telefondan Tek Dokunuşla Test Edin
1. Reponuzda **Actions** sekmesine girin (gerekirse *Enable workflows* butonuna dokunun).
2. Soldan **Telegram Bağlantısını Test Et** akışını seçip **Run workflow** tuşuna basın.
3. 30–60 saniye içinde Telegram'ınıza *"Kripto Formasyon Botu bağlandı!"* mesajı gelecektir.
4. Artık **Kripto Formasyon Tarayıcı (Telegram Bot)** akışı her **15 dakikada bir** otomatik çalışıp yeni oluşan formasyonları mum grafiğiyle birlikte Telegram'a gönderecektir.

## ⚙️ Teknik Notlar

- **GitHub Actions + Binance Erişimi**: GitHub sunucuları ABD bölgesinde olduğu için normal `api.binance.com` zaman zaman 451 bölge engeli verebilir. Bu nedenle bot, Binance'in resmi küresel piyasa verisi adresi olan `data-api.binance.vision` üzerinden veri çeker ve gerekirse otomatik yedek adreslere geçer.
- **Tekrar Bildirim Engelleme**: Gönderilen formasyonlar `alerts_state.db` içinde tutulur ve GitHub Actions önbelleği (`actions/cache`) ile bir sonraki tura aktarılır.

## ⚠️ Uyarı

Bu araç yalnızca teknik analiz otomasyonu ve bilgilendirme amaçlıdır; yatırım tavsiyesi değildir.