# 🤖 CryptoSignals Telegram Bot

A crypto trading signals bot built with Python. Sends **BUY / SELL / HOLD** alerts based on **RSI + EMA crossover** analysis using free CoinGecko data.

---

## ⚡ Quick Start

### 1. Create your bot
1. Open Telegram → search **@BotFather**
2. Send `/newbot` and follow the prompts
3. Copy your **bot token**

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Set your token
Either edit `config.py`:
```python
BOT_TOKEN = "your_token_here"
```

Or use an environment variable (recommended):
```bash
export BOT_TOKEN="your_token_here"
```

### 4. Run the bot
```bash
python bot.py
```

---

## 📋 Commands

| Command | Description |
|---|---|
| `/start` | Welcome message + quick buttons |
| `/signal BTC` | Get signal for a coin |
| `/price ETH` | Quick price check |
| `/watchlist` | View your watchlist |
| `/add SOL` | Add coin to watchlist |
| `/remove SOL` | Remove coin from watchlist |
| `/broadcast` | Get signals for all watchlist coins |

---

## 📊 Signal Strategy

Signals are based on two indicators:

**RSI (14-period)**
- RSI < 35 → Oversold → **BUY**
- RSI > 65 → Overbought → **SELL**

**EMA Crossover (9 vs 21)**
- EMA9 crosses above EMA21 → **BUY**
- EMA9 crosses below EMA21 → **SELL**

Combined signals (e.g. EMA crossover + RSI oversold) are flagged as *strong* signals.

---

## 🪙 Supported Coins

BTC, ETH, SOL, BNB, XRP, ADA, AVAX, DOT, MATIC, LINK, DOGE, LTC, UNI, ATOM, NEAR, APT, OP, ARB, SUI, TON

Any other CoinGecko coin ID also works (e.g. `/signal avalanche-2`).

---

## 🚀 Deploy to a Server

For 24/7 uptime, run on a VPS (e.g. DigitalOcean, AWS EC2, Render):

```bash
# Using screen
screen -S cryptobot
python bot.py

# Or as a systemd service (recommended for production)
```

### systemd service example
Create `/etc/systemd/system/cryptobot.service`:
```ini
[Unit]
Description=CryptoSignals Telegram Bot
After=network.target

[Service]
WorkingDirectory=/path/to/crypto_signals_bot
ExecStart=/usr/bin/python3 bot.py
Environment=BOT_TOKEN=your_token_here
Restart=always

[Install]
WantedBy=multi-user.target
```

Then:
```bash
sudo systemctl enable cryptobot
sudo systemctl start cryptobot
```

---

## 📝 Notes
- Data is sourced from **CoinGecko's free API** — no API key required
- CoinGecko free tier has rate limits (~10-30 req/min). The bot handles this gracefully.
- User watchlists are persisted in `user_data.json`
- Auto-broadcast interval is configurable via `SIGNAL_INTERVAL_MINUTES` in `config.py`

---

## 🔮 Possible Extensions
- [ ] Add MACD indicator
- [ ] Add Bollinger Bands
- [ ] Support multiple timeframes (1h, 4h, 1d)
- [ ] Add stop-loss/take-profit target suggestions
- [ ] Connect to Binance/Bybit for live order execution
- [ ] Admin panel for managing users
