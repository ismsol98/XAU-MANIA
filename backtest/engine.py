"""
XAU MANIA - Backtesting Engine
Simulates the EMA21 Pullback + RSI + EMA200 Trend strategy on historical data.
"""

import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, Any
from config import (
    RSI_PERIOD,
    EMA_FAST_PERIOD,
    EMA_SLOW_PERIOD,
    ATR_PERIOD,
    RSI_BUY_MAX,
    RSI_SELL_MIN,
    SL_ATR_MULTIPLIER,
    TP_RR_RATIO,
    BACKTEST_DAYS,
)
from data.fetcher import fetch_ohlcv
from utils.logger import setup_logger

logger = setup_logger("backtest.engine")


def _compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Compute EMA21, EMA200, RSI, ATR."""
    out = df.copy()
    out["ema21"] = out["close"].ewm(span=EMA_FAST_PERIOD, adjust=False).mean()
    out["ema200"] = out["close"].ewm(span=EMA_SLOW_PERIOD, adjust=False).mean()

    delta = out["close"].diff()
    gain = delta.where(delta > 0, 0).rolling(RSI_PERIOD).mean()
    loss_s = (-delta.where(delta < 0, 0)).rolling(RSI_PERIOD).mean()
    out["rsi"] = 100 - (100 / (1 + gain / loss_s))

    hl = out["high"] - out["low"]
    hc = (out["high"] - out["close"].shift()).abs()
    lc = (out["low"] - out["close"].shift()).abs()
    out["atr"] = pd.concat([hl, hc, lc], axis=1).max(axis=1).rolling(ATR_PERIOD).mean()

    out["is_green"] = out["close"] > out["open"]
    out["is_red"] = out["close"] < out["open"]

    return out.dropna()


def run_backtest(days: int = None) -> Dict[str, Any]:
    """
    Run backtest on XAU/USD H1 data using EMA21 Pullback strategy.
    """
    days = days or BACKTEST_DAYS

    logger.info(f"Starting backtest: {days} days, EMA21 Pullback strategy")

    df = fetch_ohlcv(interval="1h", n_bars=days * 24)
    if df is None or len(df) < EMA_SLOW_PERIOD + 20:
        return {"error": "Insufficient historical data for backtest"}

    actual_days = (df["datetime"].iloc[-1] - df["datetime"].iloc[0]).days
    if actual_days == 0:
        actual_days = 1

    df = _compute_indicators(df)

    trades = []
    in_trade = False
    td = sl = tp = ep = 0

    for i in range(1, len(df)):
        row = df.iloc[i]

        if in_trade:
            if td == 1:
                if row["low"] <= sl:
                    trades.append({"type": "BUY", "entry": ep, "exit": sl,
                                   "pnl": sl - ep, "status": "LOSS",
                                   "entry_time": entry_time, "exit_time": str(row["datetime"])})
                    in_trade = False
                elif row["high"] >= tp:
                    trades.append({"type": "BUY", "entry": ep, "exit": tp,
                                   "pnl": tp - ep, "status": "WIN",
                                   "entry_time": entry_time, "exit_time": str(row["datetime"])})
                    in_trade = False
            else:
                if row["high"] >= sl:
                    trades.append({"type": "SELL", "entry": ep, "exit": sl,
                                   "pnl": ep - sl, "status": "LOSS",
                                   "entry_time": entry_time, "exit_time": str(row["datetime"])})
                    in_trade = False
                elif row["low"] <= tp:
                    trades.append({"type": "SELL", "entry": ep, "exit": tp,
                                   "pnl": ep - tp, "status": "WIN",
                                   "entry_time": entry_time, "exit_time": str(row["datetime"])})
                    in_trade = False
        else:
            atr = row["atr"]
            if atr < 0.5:
                continue

            # BUY: pullback bounce from EMA21 in uptrend
            if (row["close"] > row["ema200"] and row["rsi"] < RSI_BUY_MAX
                    and row["is_green"] and row["low"] <= row["ema21"]
                    and row["close"] > row["ema21"]):
                in_trade = True
                td = 1
                ep = row["close"]
                sl = ep - atr * SL_ATR_MULTIPLIER
                tp = ep + atr * SL_ATR_MULTIPLIER * TP_RR_RATIO
                entry_time = str(row["datetime"])

            # SELL: pullback rejection from EMA21 in downtrend
            elif (row["close"] < row["ema200"] and row["rsi"] > RSI_SELL_MIN
                  and row["is_red"] and row["high"] >= row["ema21"]
                  and row["close"] < row["ema21"]):
                in_trade = True
                td = -1
                ep = row["close"]
                sl = ep + atr * SL_ATR_MULTIPLIER
                tp = ep - atr * SL_ATR_MULTIPLIER * TP_RR_RATIO
                entry_time = str(row["datetime"])

    if not trades:
        return {
            "total_trades": 0,
            "message": "No trades triggered in backtest period",
            "days": days,
            "data_points": len(df),
        }

    wins = [t for t in trades if t["status"] == "WIN"]
    losses = [t for t in trades if t["status"] == "LOSS"]
    pnls = [t["pnl"] for t in trades]
    gross_profit = sum(t["pnl"] for t in wins) if wins else 0
    gross_loss = abs(sum(t["pnl"] for t in losses)) if losses else 1

    cumulative = np.cumsum(pnls)
    peak = np.maximum.accumulate(cumulative)
    drawdown = peak - cumulative
    max_dd = float(np.max(drawdown)) if len(drawdown) > 0 else 0

    results = {
        "total_trades": len(trades),
        "wins": len(wins),
        "losses": len(losses),
        "winrate": round(len(wins) / len(trades) * 100, 2),
        "total_pnl": round(sum(pnls), 2),
        "max_drawdown": round(max_dd, 2),
        "profit_factor": round(gross_profit / gross_loss, 2) if gross_loss > 0 else 0,
        "avg_win": round(np.mean([t["pnl"] for t in wins]), 2) if wins else 0,
        "avg_loss": round(np.mean([t["pnl"] for t in losses]), 2) if losses else 0,
        "days": actual_days,
        "data_points": len(df),
        "strategy": "EMA21 Pullback + RSI + EMA200",
        "trades": trades[-10:],
    }

    logger.info(
        f"Backtest done: {results['total_trades']} trades, "
        f"WR={results['winrate']}%, PF={results['profit_factor']}"
    )
    return results


def format_backtest_report(results: Dict) -> str:
    """Format backtest results for Telegram."""
    if "error" in results:
        return f"⚠️ Backtest Error: {results['error']}"

    if results["total_trades"] == 0:
        return (
            f"📊 <b>BACKTEST RESULTS ({results['days']} days)</b>\n"
            f"No trades triggered during this period."
        )

    return (
        f"📊 <b>BACKTEST — EMA21 Pullback Strategy</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📅 Period: {results['days']} days | {results['data_points']} candles\n\n"
        f"<b>Performance:</b>\n"
        f"  Total Trades: {results['total_trades']}\n"
        f"  ✅ Wins: {results['wins']}\n"
        f"  ❌ Losses: {results['losses']}\n"
        f"  📊 Winrate: {results['winrate']}%\n"
        f"  💰 Total PnL: ${results['total_pnl']}\n"
        f"  📉 Max DD: ${results['max_drawdown']}\n"
        f"  🏆 PF: {results['profit_factor']}\n\n"
        f"<b>Strategy:</b> EMA21 Pullback + RSI + EMA200\n"
        f"<b>SL:</b> {SL_ATR_MULTIPLIER}x ATR | <b>RR:</b> 1:{TP_RR_RATIO}\n\n"
        f"⚠️ <i>Past performance ≠ future results</i>"
    )
