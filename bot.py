"""
Crypto Trading Signals Bot for Telegram
Uses CoinGecko API (free, no key) + technical analysis to send BUY/SELL/HOLD signals.
"""

import logging
import json
import os
import tempfile
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import TimedOut, NetworkError
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    CallbackQueryHandler,
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from signals import get_signal, get_price
from config import BOT_TOKEN, SIGNAL_INTERVAL_MINUTES, DEFAULT_WATCHLIST, DATA_FILE

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


# ─── User data helpers ───────────────────────────────────────────────────────

def load_data() -> dict:
    if not os.path.exists(DATA_FILE):
        return {}

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError as e:
        logger.warning(f"Data file is invalid JSON ({DATA_FILE}); starting fresh. Error: {e}")
        return {}
    except OSError as e:
        logger.warning(f"Could not read data file ({DATA_FILE}); starting fresh. Error: {e}")
        return {}


def save_data(data: dict):
    os.makedirs(os.path.dirname(DATA_FILE) or ".", exist_ok=True)

    fd, tmp_path = tempfile.mkstemp(prefix="data_", suffix=".json", dir=os.path.dirname(DATA_FILE) or ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, DATA_FILE)
    finally:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except OSError:
            pass


def get_user_watchlist(chat_id: str, data: dict) -> list:
    return data.get(chat_id, {}).get("watchlist", DEFAULT_WATCHLIST.copy())


# ─── Signal message builder ──────────────────────────────────────────────────

def build_signal_message(coin: str) -> str:
    result = get_signal(coin)
    if "error" in result:
        return f"❌ Could not fetch data for *{coin.upper()}*: {result['error']}"

    emoji = {"BUY": "🟢", "SELL": "🔴", "HOLD": "🟡"}.get(result["signal"], "⚪")
    trend_arrow = "📈" if result["price_change_24h"] >= 0 else "📉"

    msg = (
        f"{emoji} *{result['coin'].upper()} Signal: {result['signal']}*\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"💰 Price: `${result['price']:,.4f}`\n"
        f"{trend_arrow} 24h Change: `{result['price_change_24h']:+.2f}%`\n"
        f"📊 RSI (14): `{result['rsi']:.1f}`\n"
        f"📉 EMA 9: `${result['ema9']:,.4f}`\n"
        f"📈 EMA 21: `${result['ema21']:,.4f}`\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📝 _{result['reason']}_\n"
        f"🕐 `{datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}`"
    )
    return msg


# ─── Command handlers ─────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("📊 Get BTC Signal", callback_data="signal_btc"),
         InlineKeyboardButton("📊 Get ETH Signal", callback_data="signal_eth")],
        [InlineKeyboardButton("📋 My Watchlist", callback_data="watchlist")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "👋 *Welcome to CryptoSignals Bot!*\n\n"
        "I analyze crypto markets using RSI and EMA crossovers to send you *BUY / SELL / HOLD* signals.\n\n"
        "📌 *Commands:*\n"
        "`/signal <coin>` — Get signal (e.g. `/signal BTC`)\n"
        "`/watchlist` — View your watchlist\n"
        "`/add <coin>` — Add coin to watchlist\n"
        "`/remove <coin>` — Remove coin from watchlist\n"
        "`/broadcast` — Get signals for all watchlist coins\n"
        "`/price <coin>` — Quick price check\n\n"
        "⚡ Auto-signals are sent every hour for your watchlist.",
        parse_mode="Markdown",
        reply_markup=reply_markup,
    )


async def signal_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/signal BTC`", parse_mode="Markdown")
        return

    coin = context.args[0].lower()
    msg = await update.message.reply_text(f"⏳ Analyzing *{coin.upper()}*...", parse_mode="Markdown")
    signal_msg = build_signal_message(coin)
    await msg.edit_text(signal_msg, parse_mode="Markdown")


async def price_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/price BTC`", parse_mode="Markdown")
        return

    coin = context.args[0].lower()
    result = get_price(coin)
    if "error" in result:
        await update.message.reply_text(f"❌ {result['error']}")
        return

    change = result["price_change_24h"]
    arrow = "📈" if change >= 0 else "📉"
    await update.message.reply_text(
        f"{arrow} *{coin.upper()}*\n"
        f"💰 `${result['price']:,.4f}`\n"
        f"24h: `{change:+.2f}%`",
        parse_mode="Markdown",
    )


async def watchlist_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    chat_id = str(update.effective_chat.id)
    wl = get_user_watchlist(chat_id, data)

    coins_text = "\n".join([f"  • `{c.upper()}`" for c in wl])
    await update.message.reply_text(
        f"📋 *Your Watchlist*\n\n{coins_text}\n\n"
        "Add: `/add SOL` | Remove: `/remove SOL`",
        parse_mode="Markdown",
    )


async def add_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/add SOL`", parse_mode="Markdown")
        return

    coin = context.args[0].lower()
    data = load_data()
    chat_id = str(update.effective_chat.id)

    if chat_id not in data:
        data[chat_id] = {"watchlist": DEFAULT_WATCHLIST.copy()}

    wl = data[chat_id].setdefault("watchlist", DEFAULT_WATCHLIST.copy())

    if coin in wl:
        await update.message.reply_text(f"⚠️ `{coin.upper()}` is already in your watchlist.", parse_mode="Markdown")
        return

    # Validate coin exists
    result = get_price(coin)
    if "error" in result:
        await update.message.reply_text(f"❌ Coin `{coin.upper()}` not found on CoinGecko.", parse_mode="Markdown")
        return

    wl.append(coin)
    save_data(data)
    await update.message.reply_text(f"✅ Added `{coin.upper()}` to your watchlist!", parse_mode="Markdown")


async def remove_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/remove SOL`", parse_mode="Markdown")
        return

    coin = context.args[0].lower()
    data = load_data()
    chat_id = str(update.effective_chat.id)
    wl = get_user_watchlist(chat_id, data)

    if coin not in wl:
        await update.message.reply_text(f"⚠️ `{coin.upper()}` is not in your watchlist.", parse_mode="Markdown")
        return

    wl.remove(coin)
    if chat_id not in data:
        data[chat_id] = {}
    data[chat_id]["watchlist"] = wl
    save_data(data)
    await update.message.reply_text(f"🗑️ Removed `{coin.upper()}` from your watchlist.", parse_mode="Markdown")


async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    chat_id = str(update.effective_chat.id)
    wl = get_user_watchlist(chat_id, data)

    await update.message.reply_text(f"📡 Fetching signals for {len(wl)} coins...", parse_mode="Markdown")

    for coin in wl:
        msg = build_signal_message(coin)
        await update.message.reply_text(msg, parse_mode="Markdown")


# ─── Inline button handler ────────────────────────────────────────────────────

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data.startswith("signal_"):
        coin = query.data.replace("signal_", "")
        await query.edit_message_text(f"⏳ Analyzing *{coin.upper()}*...", parse_mode="Markdown")
        signal_msg = build_signal_message(coin)
        await query.edit_message_text(signal_msg, parse_mode="Markdown")

    elif query.data == "watchlist":
        data = load_data()
        chat_id = str(query.message.chat.id)
        wl = get_user_watchlist(chat_id, data)
        coins_text = "\n".join([f"  • `{c.upper()}`" for c in wl])
        await query.edit_message_text(
            f"📋 *Your Watchlist*\n\n{coins_text}",
            parse_mode="Markdown",
        )


# ─── Scheduled broadcast ─────────────────────────────────────────────────────

async def scheduled_broadcast(app: Application):
    """Sends signals to all users for their watchlists."""
    data = load_data()
    logger.info(f"Running scheduled broadcast for {len(data)} users")

    for chat_id, user_data in data.items():
        wl = user_data.get("watchlist", DEFAULT_WATCHLIST)
        for coin in wl:
            try:
                msg = build_signal_message(coin)
                await app.bot.send_message(chat_id=int(chat_id), text=msg, parse_mode="Markdown")
            except Exception as e:
                logger.error(f"Failed to send to {chat_id}: {e}")


# ─── Error handler ────────────────────────────────────────────────────────────

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    error = context.error
    if isinstance(error, TimedOut):
        logger.warning("Request timed out (transient) — will retry automatically.")
        return
    if isinstance(error, NetworkError):
        logger.warning(f"Network error (transient): {error}")
        return
    logger.error("Unhandled exception:", exc_info=error)


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .connect_timeout(30)
        .read_timeout(30)
        .write_timeout(30)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("signal", signal_command))
    app.add_handler(CommandHandler("price", price_command))
    app.add_handler(CommandHandler("watchlist", watchlist_command))
    app.add_handler(CommandHandler("add", add_command))
    app.add_handler(CommandHandler("remove", remove_command))
    app.add_handler(CommandHandler("broadcast", broadcast_command))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_error_handler(error_handler)

    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        scheduled_broadcast,
        "interval",
        minutes=SIGNAL_INTERVAL_MINUTES,
        args=[app],
    )
    scheduler.start()

    logger.info("🚀 CryptoSignals Bot is running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
