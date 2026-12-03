import pandas as pd
import numpy as np

def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    x = df.copy()
    close = x["Close"]
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    x["RSI"] = 100 - (100 / (1 + rs))
    x["EMA9"] = close.ewm(span=9, adjust=False).mean()
    x["EMA21"] = close.ewm(span=21, adjust=False).mean()
    x["EMA50"] = close.ewm(span=50, adjust=False).mean()

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    x["MACD"] = ema12 - ema26
    x["MACD_SIGNAL"] = x["MACD"].ewm(span=9, adjust=False).mean()

    mid = close.rolling(20).mean()
    std = close.rolling(20).std()
    x["BB_UPPER"] = mid + 2 * std
    x["BB_LOWER"] = mid - 2 * std

    prev_close = close.shift(1)
    tr = pd.concat([
        x["High"] - x["Low"],
        (x["High"] - prev_close).abs(),
        (x["Low"] - prev_close).abs()
    ], axis=1).max(axis=1)
    x["ATR"] = tr.rolling(14).mean()
    return x.dropna()

def analyze_timeframe(df, asset, timeframe):
    x = add_indicators(df)
    if len(x) < 3:
        return {
            "asset": asset, "timeframe": timeframe, "direction": "WAIT",
            "score": 0, "reason": "Not enough clean indicator data.",
            "rsi": None, "price": None, "research_expiry": "Not available"
        }

    now = x.iloc[-1]
    prev = x.iloc[-2]
    price = float(now["Close"])
    rsi = float(now["RSI"])

    bullish = [
        now["EMA9"] > now["EMA21"] and price > now["EMA50"],
        now["MACD"] > now["MACD_SIGNAL"],
        50 < rsi < 70,
        price > prev["Close"],
        price > now["BB_UPPER"] if pd.notna(now["BB_UPPER"]) else False
    ]
    bearish = [
        now["EMA9"] < now["EMA21"] and price < now["EMA50"],
        now["MACD"] < now["MACD_SIGNAL"],
        30 < rsi < 50,
        price < prev["Close"],
        price < now["BB_LOWER"] if pd.notna(now["BB_LOWER"]) else False
    ]

    bull_score = int(sum(bool(v) for v in bullish))
    bear_score = int(sum(bool(v) for v in bearish))

    # Bollinger breakout is intentionally only one vote, not sufficient by itself.
    if bull_score >= 4 and bull_score > bear_score:
        direction = "BUY"
        score = bull_score
        reason = "Bullish EMA structure, momentum and price confirmation."
    elif bear_score >= 4 and bear_score > bull_score:
        direction = "SELL"
        score = bear_score
        reason = "Bearish EMA structure, momentum and price confirmation."
    else:
        direction = "WAIT"
        score = max(bull_score, bear_score)
        reason = "Mixed conditions; wait for stronger confirmation."

    expiry_map = {"1m": "Research only: review next 1–2 candles",
                  "5m": "Research only: review next 1–2 candles",
                  "15m": "Research only: review next candle",
                  "1h": "Research only: review next candle"}

    return {
        "asset": asset,
        "timeframe": timeframe,
        "direction": direction,
        "score": score,
        "reason": reason,
        "rsi": round(rsi, 2),
        "price": price,
        "research_expiry": expiry_map.get(timeframe, "Not available")
    }

def choose_best_signal(results):
    """Choose the strongest technical setup; never convert WAIT into a trade."""
    usable = [r for r in results if r.get("direction") in ("BUY", "SELL", "WAIT")]
    if not usable:
        return results[0]
    rank = {"1h": 4, "15m": 3, "5m": 2, "1m": 1}
    usable.sort(key=lambda r: (r["score"], rank.get(r["timeframe"], 0)), reverse=True)
    best = usable[0]

    # Require agreement from a higher timeframe before showing a directional signal.
    if best["direction"] in ("BUY", "SELL"):
        higher = [r for r in usable if rank.get(r["timeframe"], 0) > rank.get(best["timeframe"], 0)]
        if higher and not any(r["direction"] == best["direction"] for r in higher):
            best = dict(best)
            best["direction"] = "WAIT"
            best["reason"] += " Higher-timeframe agreement is missing."
    return best
