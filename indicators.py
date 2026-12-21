import pandas as pd


def add_indicators(
    df: pd.DataFrame,
    rsi_period: int = 14,
    bb_period: int = 20,
    bb_std: float = 2.0,
    ema_period: int = 200,
) -> pd.DataFrame:
    """Compute RSI (Wilder), Bollinger Bands, and EMA on an OHLCV DataFrame."""
    out = df.copy()
    close = out["close"].astype(float)

    # Wilder's RSI
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1 / rsi_period, min_periods=rsi_period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / rsi_period, min_periods=rsi_period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, float("nan"))
    out["rsi"] = 100.0 - (100.0 / (1.0 + rs))
    out.loc[avg_loss == 0, "rsi"] = 100.0

    # Bollinger Bands
    sma = close.rolling(window=bb_period, min_periods=bb_period).mean()
    std = close.rolling(window=bb_period, min_periods=bb_period).std(ddof=0)
    out["bb_mid"] = sma
    out["bb_upper"] = sma + (bb_std * std)
    out["bb_lower"] = sma - (bb_std * std)

    # Macro Trend Filter (EMA)
    out["ema_trend"] = close.ewm(span=ema_period, adjust=False).mean()
    return out
