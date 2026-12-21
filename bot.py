import argparse
import csv
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import ccxt
import pandas as pd
import requests

from config import BotConfig, load_config
from indicators import add_indicators
from strategy import PositionState, evaluate_entry, evaluate_exit

BASE_DIR = Path(__file__).resolve().parent
STATE_FILE = BASE_DIR / "state.json"
JOURNAL_FILE = BASE_DIR / "journal.csv"
LOG_DIR = BASE_DIR / "logs"


def setup_logging() -> logging.Logger:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("binance_bot")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        fh = logging.FileHandler(LOG_DIR / "bot.log", encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(sh)
        logger.addHandler(fh)
    return logger


def send_telegram(cfg: BotConfig, message: str, logger: logging.Logger) -> None:
    if not cfg.telegram_bot_token or not cfg.telegram_chat_id:
        return
    try:
        url = f"https://api.telegram.org/bot{cfg.telegram_bot_token}/sendMessage"
        requests.post(
            url,
            json={"chat_id": cfg.telegram_chat_id, "text": message},
            timeout=10,
        )
    except Exception as exc:
        logger.warning("Failed to send Telegram notification: %s", exc)


def create_exchange(cfg: BotConfig) -> ccxt.binance:
    if not cfg.api_key or not cfg.api_secret or cfg.api_key == "your_api_key_here":
        raise ValueError("BINANCE_API_KEY and BINANCE_API_SECRET must be configured in .env")

    exchange = ccxt.binance(
        {
            "apiKey": cfg.api_key,
            "secret": cfg.api_secret,
            "enableRateLimit": True,
            "options": {"defaultType": "spot"},
        }
    )
    if cfg.is_testnet:
        exchange.set_sandbox_mode(True)
    exchange.load_markets()
    return exchange


def load_state() -> dict:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if STATE_FILE.exists():
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if data.get("daily_date") != today:
            data["daily_date"] = today
            data["daily_pnl_usdt"] = 0.0
        return data
    return {"daily_date": today, "daily_pnl_usdt": 0.0, "position": None}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def append_journal(
    symbol: str,
    side: str,
    entry_price: float,
    exit_price: Optional[float],
    quantity: float,
    pnl_usdt: Optional[float],
    pnl_pct: Optional[float],
    reason: str,
    mode: str,
) -> None:
    """Append a trade record to journal.csv for performance evaluation."""
    file_exists = JOURNAL_FILE.exists()
    with JOURNAL_FILE.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(
                [
                    "timestamp_utc",
                    "symbol",
                    "side",
                    "entry_price",
                    "exit_price",
                    "quantity",
                    "pnl_usdt",
                    "pnl_pct",
                    "reason",
                    "mode",
                ]
            )
        writer.writerow(
            [
                datetime.now(timezone.utc).isoformat(),
                symbol,
                side,
                f"{entry_price:.4f}",
                f"{exit_price:.4f}" if exit_price is not None else "",
                f"{quantity:.8f}",
                f"{pnl_usdt:.4f}" if pnl_usdt is not None else "",
                f"{pnl_pct * 100:.2f}%" if pnl_pct is not None else "",
                reason,
                mode,
            ]
        )


def fetch_ohlcv_df(exchange: ccxt.binance, symbol: str, timeframe: str, limit: int = 250) -> pd.DataFrame:
    raw = exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
    df = pd.DataFrame(raw, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    return df


def run_cycle(exchange: ccxt.binance, cfg: BotConfig, state: dict, logger: logging.Logger) -> dict:
    if state["daily_pnl_usdt"] <= -cfg.max_daily_loss_usdt:
        logger.warning(
            "Daily loss limit reached (%.2f USDT <= -%.2f USDT). Kill switch active.",
            state["daily_pnl_usdt"],
            cfg.max_daily_loss_usdt,
        )
        return state

    df = fetch_ohlcv_df(exchange, cfg.symbol, cfg.timeframe, limit=max(250, cfg.ema_trend_period + 30))
    df = add_indicators(
        df,
        rsi_period=cfg.rsi_period,
        bb_period=cfg.bb_period,
        bb_std=cfg.bb_std,
        ema_period=cfg.ema_trend_period,
    )

    ticker = exchange.fetch_ticker(cfg.symbol)
    current_price = float(ticker["last"])
    latest_rsi = float(df.iloc[-2]["rsi"]) if not pd.isna(df.iloc[-2]["rsi"]) else None

    pos_data: Optional[dict] = state.get("position")

    if pos_data is None:
        should_buy, reason = evaluate_entry(
            df,
            rsi_oversold=cfg.rsi_oversold,
            use_trend_filter=cfg.use_trend_filter,
        )
        logger.info("[%s | Price=%.2f] %s", cfg.symbol, current_price, reason)
        if should_buy:
            raw_qty = cfg.order_size_usdt / current_price
            qty = float(exchange.amount_to_precision(cfg.symbol, raw_qty))
            order = exchange.create_market_buy_order(cfg.symbol, qty)
            fill_price = float(order.get("average") or order.get("price") or current_price)
            filled_qty = float(order.get("filled") or qty)
            pos = PositionState(
                symbol=cfg.symbol,
                entry_price=fill_price,
                quantity=filled_qty,
                highest_price=fill_price,
                trailing_active=False,
                entry_time=datetime.now(timezone.utc).isoformat(),
            )
            state["position"] = pos.__dict__
            save_state(state)
            append_journal(
                symbol=cfg.symbol,
                side="BUY",
                entry_price=fill_price,
                exit_price=None,
                quantity=filled_qty,
                pnl_usdt=None,
                pnl_pct=None,
                reason=reason,
                mode="TESTNET" if cfg.is_testnet else "LIVE",
            )
            msg = f"BUY {cfg.symbol} qty={filled_qty} @ {fill_price:.2f} ({'TESTNET' if cfg.is_testnet else 'LIVE'})"
            logger.info(msg)
            send_telegram(cfg, msg, logger)
    else:
        pos = PositionState(**pos_data)
        should_sell, reason, updated_pos = evaluate_exit(
            pos,
            current_price=current_price,
            latest_rsi=latest_rsi,
            stop_loss_pct=cfg.stop_loss_pct,
            take_profit_activate_pct=cfg.take_profit_activate_pct,
            trailing_stop_pct=cfg.trailing_stop_pct,
            rsi_overbought=cfg.rsi_overbought,
        )
        state["position"] = updated_pos.__dict__
        save_state(state)
        logger.info("[%s | Price=%.2f] %s", cfg.symbol, current_price, reason)

        if should_sell:
            qty = float(exchange.amount_to_precision(cfg.symbol, updated_pos.quantity))
            order = exchange.create_market_sell_order(cfg.symbol, qty)
            exit_price = float(order.get("average") or order.get("price") or current_price)
            pnl_usdt = (exit_price - updated_pos.entry_price) * qty
            pnl_pct = (exit_price - updated_pos.entry_price) / updated_pos.entry_price
            state["daily_pnl_usdt"] += pnl_usdt
            state["position"] = None
            save_state(state)
            append_journal(
                symbol=cfg.symbol,
                side="SELL",
                entry_price=updated_pos.entry_price,
                exit_price=exit_price,
                quantity=qty,
                pnl_usdt=pnl_usdt,
                pnl_pct=pnl_pct,
                reason=reason,
                mode="TESTNET" if cfg.is_testnet else "LIVE",
            )
            msg = (
                f"SELL {cfg.symbol} qty={qty} @ {exit_price:.2f} | "
                f"PnL={pnl_usdt:+.2f} USDT | Reason: {reason}"
            )
            logger.info(msg)
            send_telegram(cfg, msg, logger)

    return state


def main() -> None:
    parser = argparse.ArgumentParser(description="Binance Spot Filtered Mean Reversion Bot")
    parser.add_argument("--once", action="store_true", help="Run a single check cycle and exit")
    args = parser.parse_args()

    logger = setup_logging()
    cfg = load_config()
    logger.info(
        "Starting bot | mode=%s | symbol=%s | timeframe=%s | size=%.2f USDT",
        "TESTNET" if cfg.is_testnet else "LIVE",
        cfg.symbol,
        cfg.timeframe,
        cfg.order_size_usdt,
    )

    exchange = create_exchange(cfg)
    state = load_state()

    if args.once:
        run_cycle(exchange, cfg, state, logger)
        return

    while True:
        try:
            state = load_state()
            state = run_cycle(exchange, cfg, state, logger)
        except ccxt.NetworkError as exc:
            logger.warning("Network error (will retry): %s", exc)
        except ccxt.ExchangeError as exc:
            logger.error("Exchange error: %s", exc)
        except Exception as exc:
            logger.exception("Unexpected error: %s", exc)

        time.sleep(cfg.poll_interval_seconds)


if __name__ == "__main__":
    main()
