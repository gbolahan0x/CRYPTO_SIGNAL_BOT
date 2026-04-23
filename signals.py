"""
Signal Engine — RSI + EMA Crossover strategy
Data source: CoinGecko public API (free, no key needed)
"""

import requests
import statistics
from typing import Union

# CoinGecko uses full names for IDs, but we support short tickers via this map.
COIN_ID_MAP = {
    "btc": "bitcoin",
    "eth": "ethereum",
    "sol": "solana",
    "bnb": "binancecoin",
    "xrp": "ripple",
    "ada": "cardano",
    "avax": "avalanche-2",
    "dot": "polkadot",
    "matic": "matic-network",
    "link": "chainlink",
    "doge": "dogecoin",
    "ltc": "litecoin",
    "uni": "uniswap",
    "atom": "cosmos",
    "near": "near",
    "apt": "aptos",
    "op": "optimism",
    "arb": "arbitrum",
    "sui": "sui",
    "ton": "the-open-network",
}

COINGECKO_BASE = "https://api.coingecko.com/api/v3"


def resolve_coin_id(ticker: str) -> str:
    """Resolve short ticker (e.g. 'btc') to CoinGecko ID (e.g. 'bitcoin')."""
    return COIN_ID_MAP.get(ticker.lower(), ticker.lower())


def fetch_ohlc(coin_id: str, days: int = 30) -> list[float]:
    """
    Fetch closing prices from CoinGecko market chart.
    Returns list of close prices (USD).
    """
    url = f"{COINGECKO_BASE}/coins/{coin_id}/market_chart"
    params = {"vs_currency": "usd", "days": days, "interval": "daily"}
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    # prices: [[timestamp_ms, price], ...]
    prices = [p[1] for p in data["prices"]]
    return prices


def fetch_current_price(coin_id: str) -> dict:
    """Fetch current price + 24h change from CoinGecko simple/price."""
    url = f"{COINGECKO_BASE}/simple/price"
    params = {
        "ids": coin_id,
        "vs_currencies": "usd",
        "include_24hr_change": "true",
    }
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    if coin_id not in data:
        raise ValueError(f"Coin '{coin_id}' not found")
    return {
        "price": data[coin_id]["usd"],
        "price_change_24h": data[coin_id].get("usd_24h_change", 0.0),
    }


# ─── Technical Indicators ─────────────────────────────────────────────────────

def compute_rsi(prices: list[float], period: int = 14) -> float:
    """Standard RSI calculation."""
    if len(prices) < period + 1:
        return 50.0  # neutral fallback

    deltas = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
    gains = [d if d > 0 else 0 for d in deltas]
    losses = [-d if d < 0 else 0 for d in deltas]

    avg_gain = statistics.mean(gains[-period:])
    avg_loss = statistics.mean(losses[-period:])

    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def compute_ema(prices: list[float], period: int) -> list[float]:
    """Exponential Moving Average."""
    if not prices:
        return []
    k = 2 / (period + 1)
    ema = [prices[0]]
    for price in prices[1:]:
        ema.append(price * k + ema[-1] * (1 - k))
    return ema


# ─── Signal Generator ─────────────────────────────────────────────────────────

def get_signal(ticker: str) -> dict:
    """
    Main signal function. Returns a dict with:
      signal: BUY | SELL | HOLD
      reason: human-readable explanation
      price, price_change_24h, rsi, ema9, ema21
    """
    coin_id = resolve_coin_id(ticker)

    try:
        prices = fetch_ohlc(coin_id, days=30)
        current = fetch_current_price(coin_id)
    except requests.exceptions.HTTPError as e:
        if e.response is not None and e.response.status_code == 429:
            return {"error": "Rate limited by CoinGecko. Try again in a minute."}
        return {"error": f"HTTP error: {e}"}
    except Exception as e:
        return {"error": str(e)}

    if len(prices) < 22:
        return {"error": "Not enough price history to compute indicators."}

    rsi = compute_rsi(prices, period=14)
    ema9_series = compute_ema(prices, period=9)
    ema21_series = compute_ema(prices, period=21)

    ema9 = ema9_series[-1]
    ema21 = ema21_series[-1]
    prev_ema9 = ema9_series[-2]
    prev_ema21 = ema21_series[-2]

    # ─── Signal Logic ────────────────────────────────────────────
    # BUY: RSI oversold (<35) OR bullish EMA crossover (EMA9 crosses above EMA21)
    # SELL: RSI overbought (>65) OR bearish EMA crossover (EMA9 crosses below EMA21)
    # HOLD: Everything else

    bullish_cross = prev_ema9 <= prev_ema21 and ema9 > ema21
    bearish_cross = prev_ema9 >= prev_ema21 and ema9 < ema21
    oversold = rsi < 35
    overbought = rsi > 65

    if bullish_cross and oversold:
        signal = "BUY"
        reason = f"Strong buy: EMA9 crossed above EMA21 with RSI oversold ({rsi:.1f})"
    elif bullish_cross:
        signal = "BUY"
        reason = f"Bullish EMA crossover — EMA9 (${ema9:,.2f}) crossed above EMA21 (${ema21:,.2f})"
    elif oversold:
        signal = "BUY"
        reason = f"RSI oversold at {rsi:.1f} — potential reversal zone"
    elif bearish_cross and overbought:
        signal = "SELL"
        reason = f"Strong sell: EMA9 crossed below EMA21 with RSI overbought ({rsi:.1f})"
    elif bearish_cross:
        signal = "SELL"
        reason = f"Bearish EMA crossover — EMA9 (${ema9:,.2f}) fell below EMA21 (${ema21:,.2f})"
    elif overbought:
        signal = "SELL"
        reason = f"RSI overbought at {rsi:.1f} — consider taking profits"
    else:
        signal = "HOLD"
        reason = f"No strong signal — RSI neutral ({rsi:.1f}), EMAs aligned"

    return {
        "coin": ticker,
        "signal": signal,
        "reason": reason,
        "price": current["price"],
        "price_change_24h": current["price_change_24h"],
        "rsi": rsi,
        "ema9": ema9,
        "ema21": ema21,
    }


def get_price(ticker: str) -> dict:
    """Quick price fetch."""
    coin_id = resolve_coin_id(ticker)
    try:
        return fetch_current_price(coin_id)
    except Exception as e:
        return {"error": str(e)}
