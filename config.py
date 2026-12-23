import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class BotConfig:
    """Configuration for the Binance Spot Filtered Mean Reversion bot."""

    trading_mode: str
    paper_exchange: str
    paper_fee_pct: float
    api_key: str
    api_secret: str
    symbol: str
    timeframe: str
    order_size_usdt: float
    use_trend_filter: bool
    rsi_period: int
    rsi_oversold: float
    rsi_overbought: float
    bb_period: int
    bb_std: float
    ema_trend_period: int
    stop_loss_pct: float
    take_profit_activate_pct: float
    trailing_stop_pct: float
    max_daily_loss_usdt: float
    poll_interval_seconds: int
    telegram_bot_token: str
    telegram_chat_id: str
    telegram_heartbeat: bool

    @property
    def is_paper(self) -> bool:
        return self.trading_mode.lower() == "paper"

    @property
    def is_testnet(self) -> bool:
        return self.trading_mode.lower() == "testnet"

    @property
    def mode_label(self) -> str:
        mode = self.trading_mode.lower()
        if mode == "live":
            return "LIVE"
        if mode == "paper":
            return "PAPER"
        return "TESTNET"


def load_config() -> BotConfig:
    """Load bot configuration from environment variables with safe defaults."""
    return BotConfig(
        trading_mode=os.getenv("TRADING_MODE", "testnet").strip(),
        paper_exchange=os.getenv("PAPER_EXCHANGE", "kraken").strip().lower(),
        paper_fee_pct=float(os.getenv("PAPER_FEE_PCT", "0.00075")),
        api_key=os.getenv("BINANCE_API_KEY", "").strip(),
        api_secret=os.getenv("BINANCE_API_SECRET", "").strip(),
        symbol=os.getenv("SYMBOL", "BTC/USDT").strip(),
        timeframe=os.getenv("TIMEFRAME", "1h").strip(),
        order_size_usdt=float(os.getenv("ORDER_SIZE_USDT", "50")),
        use_trend_filter=os.getenv("USE_TREND_FILTER", "true").strip().lower() == "true",
        rsi_period=int(os.getenv("RSI_PERIOD", "14")),
        rsi_oversold=float(os.getenv("RSI_OVERSOLD", "32")),
        rsi_overbought=float(os.getenv("RSI_OVERBOUGHT", "70")),
        bb_period=int(os.getenv("BB_PERIOD", "20")),
        bb_std=float(os.getenv("BB_STD", "2.0")),
        ema_trend_period=int(os.getenv("EMA_TREND_PERIOD", "200")),
        stop_loss_pct=float(os.getenv("STOP_LOSS_PCT", "0.025")),
        take_profit_activate_pct=float(os.getenv("TAKE_PROFIT_ACTIVATE_PCT", "0.02")),
        trailing_stop_pct=float(os.getenv("TRAILING_STOP_PCT", "0.008")),
        max_daily_loss_usdt=float(os.getenv("MAX_DAILY_LOSS_USDT", "20")),
        poll_interval_seconds=int(os.getenv("POLL_INTERVAL_SECONDS", "60")),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
        telegram_heartbeat=os.getenv("TELEGRAM_HEARTBEAT", "false").strip().lower() == "true",
    )
