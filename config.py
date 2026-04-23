"""
Bot configuration — edit this file before running.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ── Required ──────────────────────────────────────────────────────────────────
# Get your token from @BotFather on Telegram, then add it to .env
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN is not set. Add it to your .env file.")

# ── Optional ──────────────────────────────────────────────────────────────────
# How often (in minutes) to broadcast signals to all users' watchlists
SIGNAL_INTERVAL_MINUTES = int(os.getenv("SIGNAL_INTERVAL_MINUTES", "60"))

# Default watchlist for new users
DEFAULT_WATCHLIST = ["btc", "eth", "sol"]

# File to persist user watchlists
DATA_FILE = os.getenv("DATA_FILE", "user_data.json")

# ── Optional ──────────────────────────────────────────────────────────────────
# How often (in minutes) to broadcast signals to all users' watchlists
SIGNAL_INTERVAL_MINUTES = int(os.getenv("SIGNAL_INTERVAL_MINUTES", "60"))

# Default watchlist for new users
DEFAULT_WATCHLIST = ["btc", "eth", "sol"]

# File to persist user watchlists
DATA_FILE = os.getenv("DATA_FILE", "user_data.json")
