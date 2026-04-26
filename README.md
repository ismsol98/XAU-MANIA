# 🏆 XAU MANIA — Autonomous AI Gold Trading Agent

**XAU MANIA** adalah bot trading AI otonom khusus untuk XAU/USD (Emas) dengan arsitektur **Dual-Strategy** yang berjalan secara paralel. Agent ini dilengkapi dengan fitur pemantauan rilis berita ForexFactory (USD), manajemen posisi (TP/SL) otomatis, dan dapat berkomunikasi interaktif melalui Telegram menggunakan LLM.

## ✨ Fitur Utama

- **Dual-Strategy Engine**:
  - 📊 **Intraday (H1):** EMA21 Pullback + RSI + EMA200 Trend. Cocok untuk menangkap tren harian yang kuat.
  - ⚡ **Scalping (M5):** Momentum + EMA Ribbon (5, 9, 21). Dirancang untuk eksekusi cepat saat terjadi ledakan momentum.
- **📰 ForexFactory News Monitor**: Terintegrasi secara real-time. Memiliki fitur _Morning Briefing_ setiap jam 06:00 WIB, Auto-Pause menjelang rilis berita *High Impact*, dan Analisis AI Instan terhadap dampak rilis data actual ke XAU/USD.
- **🧠 AI Brain (LLM)**: Dapat diajak berkomunikasi secara bebas di Telegram. AI mengetahui status _floating position_ secara real-time, statistik winrate, serta berita ekonomi terbaru.
- **🛡️ Risk Management Ketat**: SL dinamis menggunakan ATR (Average True Range) dengan skema Risk:Reward yang paten (1:1.5 untuk Intraday, 1:2 untuk Scalping).
- **📱 Telegram Rich Interface**: Menyediakan command seperti `/position`, `/news`, `/pnl`, dan `/status` dengan format tampilan yang elegan dan detail.

---

## 🚀 Cara Instalasi (Plug and Play)

Bot ini dirancang untuk dijalankan di server **Ubuntu VPS (24/7)**, namun juga bisa berjalan di komputer lokal (Mac/Windows).

### 1. Persiapan Awal
Pastikan Anda sudah menginstal **Python 3.10+** dan **Git**.
```bash
# Clone repository
git clone https://github.com/ismsol98/XAU-MANIA.git
cd XAU-MANIA

# Buat virtual environment & aktifkan
python3 -m venv venv
source venv/bin/activate

# Install semua kebutuhan module
pip install -r requirements.txt
```

### 2. Konfigurasi (.env)
Ganti nama file konfigurasi *dummy* menjadi aktif:
```bash
cp .env.example .env
```
Lalu, isi token dan API Key Anda di file `.env` menggunakan teks editor (misalnya `nano .env`):
```ini
# Telegram Bot
TELEGRAM_BOT_TOKEN="token_bot_telegram_dari_botfather"
TELEGRAM_CHAT_ID="id_grup_atau_user_anda"

# AI Provider (OpenRouter / Groq)
OPENROUTER_API_KEY="api_key_anda"
GROQ_API_KEY="api_key_opsional_sebagai_cadangan"
```

### 3. Cara Menjalankan Bot
Untuk menjalankan dan mengunci bot agar hidup 24/7 di VPS, sangat direkomendasikan menggunakan **PM2**:
```bash
# Install PM2 (jika belum ada)
sudo npm install -g pm2

# Jalankan XAU MANIA
pm2 start ecosystem.config.js
pm2 save

# Untuk melihat logs (memantau pergerakan bot secara real-time)
pm2 logs xau-mania
```

---

## 💬 Daftar Command Telegram

Anda dapat mengirimkan perintah berikut kepada bot di Telegram:
- `/status` — Cek status mesin strategi dan kondisi pasar saat ini.
- `/position` — Menampilkan posisi terbuka beserta **Unrealized PnL** secara real-time.
- `/news` — Menampilkan jadwal berita USD (High, Medium, Low impact) hari ini.
- `/pnl` — Ringkasan performa finansial bot.
- `/winrate` — Laporan rasio kemenangan dan akurasi bot.
- `/price` — Cek harga aktual XAU/USD.
- `/backtest` — Mengeksekusi modul *backtester* berdasarkan data historis.
- `/help` — Menampilkan menu bantuan lengkap.

**Tips:** Anda tidak harus menggunakan command. Cukup ketik "Halo AI, bagaimana prospek emas malam ini berdasarkan news?", dan AI akan otomatis membaca data pasar dan berita untuk memberikan analisa khusus kepada Anda.

---

## 🔒 Keamanan
- Repository ini **TIDAK** menyertakan file database (`*.db`) historis trading Anda atau file `.env`. Kredensial dan data Anda tetap aman.
- Gunakan akses SSH-Key saat mendeploy bot ke VPS agar server tetap terlindungi dari akses ilegal.

*Dibuat untuk trader emas cerdas.* 🏆
