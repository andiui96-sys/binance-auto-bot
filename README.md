# Binance Spot Auto-Trade Bot (Filtered Mean Reversion)

Bot trading Spot Binance menggunakan strategi **Filtered Mean Reversion + Trailing Take Profit**:
- **Entry (Beli):** `RSI(14) <= 32` dan `Close <= Lower Bollinger Band(20, 2)`, dengan filter tren `Close >= EMA(200)` agar tidak membeli saat pasar sedang *crash* berkepanjangan.
- **Exit (Jual):**
  1. **Hard Stop Loss** (-2.5%)
  2. **Trailing Take Profit** (aktif di +2.0%, lalu ikut naik dan jual jika harga turun 0.8% dari puncak)
  3. **RSI Overbought** (`RSI >= 70` saat posisi sudah profit >= +0.5%)
- **Kill Switch Harian:** Bot berhenti membuka posisi baru jika rugi harian melewati `MAX_DAILY_LOSS_USDT`.
- **Trading Journal:** Setiap transaksi `BUY` dan `SELL` otomatis tercatat di `journal.csv` untuk evaluasi *win rate* dan *PnL*.

## Cara Setup Mode Trial Lokal (Laptop)

1. Buka [Binance Spot Testnet](https://testnet.binance.vision/) dan login menggunakan GitHub.
2. Klik **Generate HMAC_SHA256 Key** untuk mendapatkan `API Key` dan `Secret Key` simulasi.
3. Salin `.env.example` menjadi `.env`, lalu isi `BINANCE_API_KEY` dan `BINANCE_API_SECRET`. Pastikan `TRADING_MODE=testnet`.
4. Jalankan sekali uji coba:
   ```powershell
   .\venv\Scripts\python.exe bot.py --once
   ```
5. Jalankan terus-menerus:
   ```powershell
   .\venv\Scripts\python.exe bot.py
   ```

## Cara Menjalankan Gratis 24/7 di GitHub Actions

1. Buat **Private Repository** baru di GitHub (misalnya `binance-auto-bot`).
2. Push seluruh isi folder ini ke repository tersebut (**pastikan `.env` tidak ikut ter-push**—sudah otomatis diabaikan oleh `.gitignore`).
3. Di repository GitHub Anda, buka **Settings > Secrets and variables > Actions > New repository secret**, lalu tambahkan:
   - `BINANCE_API_KEY`
   - `BINANCE_API_SECRET`
   - *(Opsional)* `TELEGRAM_BOT_TOKEN` dan `TELEGRAM_CHAT_ID`
4. Buka tab **Actions** di GitHub, pilih **Binance Spot Trial Bot**, lalu klik **Run workflow** untuk uji coba pertama.
5. Setelah berjalan, bot akan otomatis mengecek pasar tiap jam dan menyimpan `state.json` serta `journal.csv` kembali ke repository Anda.
