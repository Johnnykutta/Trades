import yfinance as yf
import pandas as pd

ASSETS = {
    "EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X",
    "USD/JPY": "JPY=X",
    "AUD/USD": "AUDUSD=X",
    "USD/CAD": "CAD=X",
    "USD/CHF": "CHF=X",
    "BTC/USD": "BTC-USD",
    "ETH/USD": "ETH-USD",
    "SOL/USD": "SOL-USD"
}

PERIODS = {
    "1m": "7d",
    "5m": "60d",
    "15m": "60d",
    "1h": "730d"
}

def fetch_candles(symbol: str, timeframe: str):
    """Fetch public market candles. Returns (DataFrame, error_message)."""
    try:
        df = yf.download(
            tickers=symbol,
            period=PERIODS[timeframe],
            interval=timeframe,
            auto_adjust=True,
            progress=False,
            threads=False
        )
        if df is None or df.empty:
            return None, "No candles returned by the public data provider."

        # yfinance may return multi-level columns depending on version.
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        required = ["Open", "High", "Low", "Close"]
        if not all(col in df.columns for col in required):
            return None, "Market data is missing required OHLC columns."

        df = df[required].copy()
        for col in required:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        df = df.dropna()
        if len(df) < 60:
            return None, f"Not enough candles for analysis ({len(df)} received; need at least 60)."

        return df, None
    except Exception as exc:
        return None, f"Data request failed: {str(exc)[:140]}"
