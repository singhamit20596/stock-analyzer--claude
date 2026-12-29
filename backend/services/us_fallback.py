"""Backup US price history, from CNBC, for when Nasdaq doesn't answer.

Nasdaq's API sometimes stops answering automated requests altogether (seen
December 2026: no response from home, Netlify or anywhere else). Without a
backup, every US chart, daily P&L and price move goes blank. CNBC's chart feed
has the same daily bars for stocks, ETFs and the indexes.

Two years of daily bars, so 3Y/5Y stock charts show two years while this is
in use. After a Nasdaq timeout, Nasdaq is skipped for a while so pages don't
wait ~12s per stock for an answer that isn't coming.
"""
import time
from typing import Any, Dict, List

import httpx

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
# CNBC's "1Y" feed returns two years of daily bars.
URL = "https://ts-api.cnbc.com/harmony/app/charts/1Y.json?symbol={symbol}"
TIMEOUT = 12.0
CACHE_TTL = 6 * 3600
NASDAQ_SKIP_SECONDS = 600

# Nasdaq's symbol -> CNBC's, where they differ.
SYMBOLS = {"COMP": ".IXIC"}

_cache: Dict[str, tuple] = {}
_nasdaq_down_until = 0.0


def nasdaq_down() -> bool:
    return time.time() < _nasdaq_down_until


def mark_nasdaq_down() -> None:
    global _nasdaq_down_until
    _nasdaq_down_until = time.time() + NASDAQ_SKIP_SECONDS


def _num(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def daily_ohlcv(symbol: str) -> List[Dict[str, Any]]:
    """Daily OHLCV, oldest first, in the same shape as stock_detail's candles."""
    cnbc = SYMBOLS.get(symbol.upper(), symbol.upper())
    hit = _cache.get(cnbc)
    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]
    try:
        response = httpx.get(URL.format(symbol=cnbc), headers={"User-Agent": UA}, timeout=TIMEOUT)
        if response.status_code != 200:
            return []
        bars = ((response.json().get("barData") or {}).get("priceBars")) or []
    except Exception:
        return []
    candles = []
    for bar in bars:
        stamp = str(bar.get("tradeTime") or "")
        close = _num(bar.get("close"))
        if len(stamp) < 8 or close <= 0:
            continue
        candles.append({
            "time": f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}",
            "open": _num(bar.get("open")) or close,
            "high": _num(bar.get("high")) or close,
            "low": _num(bar.get("low")) or close,
            "close": close,
            "volume": _num(bar.get("volume")),
        })
    candles.sort(key=lambda c: c["time"])
    if candles:
        _cache[cnbc] = (time.time(), candles)
    return candles


def daily_closes(symbol: str, days: int) -> Dict[str, float]:
    """{YYYY-MM-DD: close} for roughly the last *days* days."""
    from datetime import date, timedelta
    start = (date.today() - timedelta(days=days)).isoformat()
    return {c["time"]: c["close"] for c in daily_ohlcv(symbol) if c["time"] >= start}
