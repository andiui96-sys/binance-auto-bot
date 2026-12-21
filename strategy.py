from dataclasses import dataclass
from typing import Optional
import pandas as pd


@dataclass
class PositionState:
    """Tracks an active spot position and trailing take-profit state."""

    symbol: str
    entry_price: float
    quantity: float
    highest_price: float
    trailing_active: bool = False
    entry_time: str = ""


def evaluate_entry(
    df: pd.DataFrame,
    rsi_oversold: float = 32.0,
    use_trend_filter: bool = True,
) -> tuple[bool, str]:
    """Evaluate buy signal on the most recently closed candle (index -2).

    Using index -2 avoids acting on an incomplete, still-forming candle.
    """
    if len(df) < 3:
        return False, "Insufficient candle data"

    candle = df.iloc[-2]
    if pd.isna(candle["rsi"]) or pd.isna(candle["bb_lower"]) or pd.isna(candle["ema_trend"]):
        return False, "Indicators warming up"

    close = float(candle["close"])
    rsi = float(candle["rsi"])
    bb_lower = float(candle["bb_lower"])
    ema_trend = float(candle["ema_trend"])

    if use_trend_filter and close < ema_trend:
        return False, f"Trend filter blocked: close {close:.2f} < EMA {ema_trend:.2f}"

    if rsi <= rsi_oversold and close <= bb_lower:
        return True, f"BUY signal: RSI={rsi:.2f} <= {rsi_oversold}, close={close:.2f} <= BB_lower={bb_lower:.2f}"

    return False, f"No entry: RSI={rsi:.2f}, close={close:.2f}, BB_lower={bb_lower:.2f}"


def evaluate_exit(
    position: PositionState,
    current_price: float,
    latest_rsi: Optional[float],
    stop_loss_pct: float = 0.025,
    take_profit_activate_pct: float = 0.02,
    trailing_stop_pct: float = 0.008,
    rsi_overbought: float = 70.0,
) -> tuple[bool, str, PositionState]:
    """Update trailing state and determine whether to exit the position."""
    if current_price > position.highest_price:
        position.highest_price = current_price

    pnl_pct = (current_price - position.entry_price) / position.entry_price

    # 1. Hard Stop Loss
    if pnl_pct <= -stop_loss_pct:
        return True, f"STOP LOSS hit ({pnl_pct * 100:.2f}%)", position

    # 2. Activate Trailing Take Profit once minimum target is reached
    if not position.trailing_active and pnl_pct >= take_profit_activate_pct:
        position.trailing_active = True

    # 3. Trailing Stop Exit
    if position.trailing_active:
        pullback_pct = (position.highest_price - current_price) / position.highest_price
        if pullback_pct >= trailing_stop_pct:
            return True, f"TRAILING TP hit (PnL {pnl_pct * 100:.2f}%, peak {position.highest_price:.2f})", position

    # 4. Overbought RSI Exit (only if in profit above ~0.3% to cover fees)
    if latest_rsi is not None and not pd.isna(latest_rsi):
        if latest_rsi >= rsi_overbought and pnl_pct >= 0.005:
            return True, f"RSI OVERBOUGHT exit (RSI={latest_rsi:.2f}, PnL {pnl_pct * 100:.2f}%)", position

    return False, f"Holding (PnL {pnl_pct * 100:.2f}%, trailing={position.trailing_active})", position
