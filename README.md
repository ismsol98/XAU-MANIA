<h1 align="center">🏆 XAU MANIA v5.4</h1>
<h3 align="center">Institutional-Grade Autonomous AI Gold Trading Agent</h3>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue" alt="Python">
  <img src="https://img.shields.io/badge/Binance-Futures_Ready-F3BA2F?logo=binance" alt="Binance">
  <img src="https://img.shields.io/badge/AI_Engine-LLM_Integrated-purple" alt="AI">
  <img src="https://img.shields.io/badge/Status-Fully_Autonomous-success" alt="Status">
</p>

**XAU MANIA** adalah bot trading AI otonom khusus untuk **XAU/USD (Emas)** dengan arsitektur tingkat *Hedge Fund*. Versi 5.4 kini telah menjadi sistem **Fully Autonomous** yang mampu membaca pergerakan bandar (*Order Flow*), mengeksekusi *trade* otomatis ke Binance Futures, mengelola risiko secara dinamis, dan mengirimkan grafik visual langsung ke genggaman Anda via Telegram.

---

## ✨ Fitur Unggulan V5.4

### 🏦 1. Institutional Order Flow (Live WebSocket)
Tidak lagi hanya bergantung pada indikator klasik. XAU MANIA membaca *Order Book Depth*, *Aggregated Trades*, dan *Delta Volume* langsung dari Binance secara *real-time* untuk mengetahui ke mana "Big Players" memindahkan uang mereka.

### 🤖 2. Fully Autonomous Execution (Binance Futures)
*Plug and Play!* Dilengkapi dengan mesin eksekusi canggih berbasis `ccxt`. Bot akan secara otomatis mengeksekusi order BUY/SELL, memasang Stop Loss, dan Take Profit ke akun **Binance Futures** Anda (Mendukung Live maupun Demo/Testnet).

### 🛡️ 3. Dynamic Risk & "Smart Exit"
- **Auto-Breakeven:** Saat profit sudah mencapai 50% perjalanan, bot otomatis menaikkan Stop Loss ke titik *Entry* (Anti-Rugi).
- **Smart Exit:** Jika indikator mendeteksi bandar raksasa tiba-tiba memutar arah berlawanan, bot akan memotong posisi dan mengamankan profit sekecil apa pun sebelum Stop Loss tersentuh!

### 📸 4. Visual Chart Snapshots
Setiap kali AI membuka posisi, Anda akan menerima gambar grafik (*candlestick*) dengan indikator EMA dan titik Entry/SL/TP langsung di Telegram Anda.

### 🧬 5. Self-Healing Auto-Tuning
Bot melakukan evaluasi terhadap hasil *trading* mingguannya sendiri. Jika rasio *winrate* menurun akibat kondisi pasar yang *choppy*, AI akan otomatis memperlebar atau mempersempit *multiplier* ATR dan *Take Profit* agar beradaptasi dengan volatilitas pasar emas saat ini.

### 📰 6. ForexFactory News Monitor & AI Brain
AI memiliki fitur *Morning Briefing*, *Auto-Pause* menjelang rilis berita *High Impact*, dan Analisis AI Instan terhadap dampak rilis data aktual ke pergerakan emas.

---

## 🚀 Instalasi Super Cepat (Plug & Play)

XAU MANIA dirancang khusus untuk berjalan mulus 24/7 di **Ubuntu VPS**.

### 1. Persiapan Terminal
Jalankan baris berikut di VPS Anda untuk mengunduh bot:
```bash
git clone https://github.com/ismsol98/XAU-MANIA.git
cd XAU-MANIA

# Buat virtual environment & aktifkan
python3 -m venv venv
source venv/bin/activate

# Install semua kebutuhan module tingkat lanjut
pip install -r requirements.txt
```

### 2. Kredensial & Konfigurasi (.env)
Copy file contoh konfigurasi dan buka untuk diedit:
```bash
cp .env.example .env
nano .env
```
Isikan data Anda:
```ini
# --- Telegram ---
TELEGRAM_BOT_TOKEN="token_bot_telegram_dari_botfather"
TELEGRAM_CHAT_ID="id_telegram_anda"

# --- Binance Futures Execution ---
# Dapatkan kunci gratis di: https://testnet.binancefuture.com
BINANCE_API_KEY="API_KEY_ANDA"
BINANCE_SECRET_KEY="SECRET_KEY_ANDA"
BINANCE_TESTNET=true
CRYPTO_SYMBOL=XAUUSDT
CRYPTO_LOT_SIZE=0.01

# --- AI Brain ---
OPENROUTER_API_KEY="api_key_ai_anda"
```

### 3. Nyalakan Mesin!
Agar bot Anda hidup 24/7 tanpa harus menjaga laptop tetap menyala, gunakan PM2:
```bash
# Install PM2 jika belum ada
sudo npm install -g pm2

# Mulai dan Kunci XAU MANIA
pm2 start ecosystem.config.js
pm2 save

# Tonton bot Anda bekerja!
pm2 logs xau-mania
```

---

## 💬 Berinteraksi dengan AI

Selain *Auto-Trade*, Anda bisa *chatting* langsung dengan AI di Telegram Anda:
- `/status` — Cek status bot, server, dan tren saat ini.
- `/position` — Pantau posisi trading yang sedang terbuka beserta Unrealized PnL.
- `/orderflow` — Dashboard Order Flow realtime (Volume Delta & Liquidity).
- `/pnl` — Laporan Profit & Loss dari hasil auto-trade.
- `/winrate` — Statistik rasio kemenangan dan akurasi bot.
- `/price` — Cek Harga XAU/USD secara Realtime.
- `/news` — Menampilkan jadwal berita ekonomi USD (ForexFactory) hari ini.
- `/backtest` — Mengeksekusi modul backtester berdasarkan data historis.
- `/memory` — Melihat memori historis trade yang disimpan oleh AI.
- `/lessons` — Membaca analisis dan kesimpulan pembelajaran AI dari trade sebelumnya.
- `/evolve` — Cek status evolusi AI dan penyesuaian parameter otomatis (Self-Healing).
- **Natural Chat:** Cukup ketik pesan biasa seperti: *"Gimana kondisi Gold malam ini menjelang NFP?"*, dan AI akan membedah pasar untuk Anda.

## Jika ada error tvDatafeed, kamu bisa pakai ini :
https://github.com/xeonvs/tvdatafeed
---
*Trade smarter, not harder.* 🏆
