import unittest
import pandas as pd

from indicators import add_indicators
from strategy import PositionState, evaluate_entry, evaluate_exit


class TestStrategy(unittest.TestCase):
    def _make_df(self, closes: list[float]) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "timestamp": pd.date_range("2026-01-01", periods=len(closes), freq="1h"),
                "open": closes,
                "high": [c * 1.005 for c in closes],
                "low": [c * 0.995 for c in closes],
                "close": closes,
                "volume": [100.0] * len(closes),
            }
        )

    def test_entry_signal_triggers_on_dip_above_ema(self):
        # Long uptrend followed by a sharp short-term dip
        closes = [100.0 + i * 0.5 for i in range(210)]
        closes[-3] = 195.0
        closes[-2] = 185.0  # Closed candle (-2) dips sharply below lower BB & RSI < 32, still above EMA200
        closes[-1] = 186.0

        df = add_indicators(self._make_df(closes), rsi_period=14, bb_period=20, bb_std=2.0, ema_period=200)
        should_buy, reason = evaluate_entry(df, rsi_oversold=35.0, use_trend_filter=True)
        self.assertTrue(should_buy, msg=f"Expected buy signal, got: {reason}")

    def test_trend_filter_blocks_downtrend(self):
        closes = [200.0 - i * 0.4 for i in range(210)]
        closes[-2] = 105.0
        df = add_indicators(self._make_df(closes))
        should_buy, reason = evaluate_entry(df, rsi_oversold=35.0, use_trend_filter=True)
        self.assertFalse(should_buy)
        self.assertIn("Trend filter blocked", reason)

    def test_trailing_take_profit_and_stop_loss(self):
        pos = PositionState(symbol="BTC/USDT", entry_price=100.0, quantity=1.0, highest_price=100.0)

        # +2.5% activates trailing TP without exiting yet
        sell, _, pos = evaluate_exit(pos, current_price=102.5, latest_rsi=55.0)
        self.assertFalse(sell)
        self.assertTrue(pos.trailing_active)
        self.assertEqual(pos.highest_price, 102.5)

        # Pullback > 0.8% from 102.5 triggers trailing TP exit
        sell, reason, pos = evaluate_exit(pos, current_price=101.5, latest_rsi=52.0)
        self.assertTrue(sell)
        self.assertIn("TRAILING TP", reason)

        # Hard stop loss test (-3%)
        pos_sl = PositionState(symbol="BTC/USDT", entry_price=100.0, quantity=1.0, highest_price=100.0)
        sell_sl, reason_sl, _ = evaluate_exit(pos_sl, current_price=97.0, latest_rsi=40.0)
        self.assertTrue(sell_sl)
        self.assertIn("STOP LOSS", reason_sl)


if __name__ == "__main__":
    unittest.main()
