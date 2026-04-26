"""
XAU MANIA - Strategy Engine
EMA21 Pullback + RSI Filter + EMA200 Trend (H1 Intraday)

ENTRY BUY (ALL must be true):
  1. Close > EMA 200  (uptrend)
  2. RSI(14) < 55     (not overbought)
  3. Green candle      (close > open)
  4. Low <= EMA 21     (pullback touches EMA21)
  5. Close > EMA 21    (bounces back above)

ENTRY SELL (ALL must be true):
  1. Close < EMA 200  (downtrend)
  2. RSI(14) > 45     (not oversold)
  3. Red candle        (close < open)
  4. High >= EMA 21    (pullback touches EMA21)
  5. Close < EMA 21    (rejects back below)

RISK:
  SL = 3.0 x ATR(14)
  TP = SL x 1.5 (RR 1:1.5)
"""

import html
import numpy as np
import pandas as pd
from datetime import datetime
from typing import Optional, Dict, Any
from config import (
    EMA_FAST_PERIOD,
    EMA_SLOW_PERIOD,
    RSI_PERIOD,
    ATR_PERIOD,
    RSI_BUY_MAX,
    RSI_SELL_MIN,
    SL_ATR_MULTIPLIER,
    TP_RR_RATIO,
    FLOW_REQUIRE_CONFIRM,
    FLOW_MIN_CONFIDENCE,
)
from ai_learning.evolution import load_dynamic_params
from utils.logger import setup_logger

logger = setup_logger("strategy.engine")


def _compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Compute all indicators needed for the strategy."""
    out = df.copy()

    # EMA 21 (fast — pullback level)
    out["ema21"] = out["close"].ewm(span=EMA_FAST_PERIOD, adjust=False).mean()

    # EMA 200 (slow — trend direction)
    out["ema200"] = out["close"].ewm(span=EMA_SLOW_PERIOD, adjust=False).mean()

    # RSI 14
    delta = out["close"].diff()
    gain = delta.where(delta > 0, 0).rolling(window=RSI_PERIOD).mean()
    loss_s = (-delta.where(delta < 0, 0)).rolling(window=RSI_PERIOD).mean()
    rs = gain / loss_s
    out["rsi"] = 100 - (100 / (1 + rs))

    # ATR 14
    hl = out["high"] - out["low"]
    hc = (out["high"] - out["close"].shift()).abs()
    lc = (out["low"] - out["close"].shift()).abs()
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    out["atr"] = tr.rolling(window=ATR_PERIOD).mean()

    return out


def evaluate_market(df: pd.DataFrame, flow_state: Optional[Dict] = None) -> Optional[Dict[str, Any]]:
    """
    Evaluate the EMA21 Pullback strategy on H1 data.

    Args:
        df: OHLCV DataFrame with at least 250 rows (for EMA200)
        flow_state: Optional order flow state from Binance WebSocket

    Returns:
        Signal dict or None if no valid signal.
    """
    if df is None or len(df) < EMA_SLOW_PERIOD + 10:
        logger.warning(f"Insufficient data ({len(df) if df is not None else 0} bars, need {EMA_SLOW_PERIOD + 10})")
        return None

    # Compute indicators
    df = _compute_indicators(df)

    # Get the LATEST completed candle (index -1)
    last = df.iloc[-1]

    # Skip if ATR is too small or indicators not ready
    if pd.isna(last["atr"]) or last["atr"] < 0.5:
        logger.debug("ATR not ready or too small")
        return None
    if pd.isna(last["rsi"]) or pd.isna(last["ema200"]):
        logger.debug("Indicators not ready")
        return None

    price = float(last["close"])
    ema21 = float(last["ema21"])
    ema200 = float(last["ema200"])
    rsi = float(last["rsi"])
    atr = float(last["atr"])
    candle_open = float(last["open"])
    candle_high = float(last["high"])
    candle_low = float(last["low"])
    is_green = price > candle_open
    is_red = price < candle_open
    
    dyn_params = load_dynamic_params()
    sl_multiplier = dyn_params.get("sl_atr_multiplier", SL_ATR_MULTIPLIER)
    tp_ratio = dyn_params.get("tp_rr_ratio", TP_RR_RATIO)

    # Log current state
    trend = "UP" if price > ema200 else "DOWN"
    logger.debug(
        f"H1 | Price={price:.2f} EMA21={ema21:.2f} EMA200={ema200:.2f} "
        f"RSI={rsi:.1f} ATR={atr:.2f} Trend={trend}"
    )

    # ════════════════════════════════════════════════════
    #  CHECK BUY: Pullback bounce from EMA21 in uptrend
    # ════════════════════════════════════════════════════
    if (
        price > ema200          # 1. Uptrend
        and rsi < RSI_BUY_MAX   # 2. Not overbought
        and is_green             # 3. Bullish candle
        and candle_low <= ema21  # 4. Wick touched EMA21
        and price > ema21       # 5. Closed above EMA21
    ):
        # Order Flow confirmation filter
        if flow_state and FLOW_REQUIRE_CONFIRM:
            bias = flow_state.get("flow_bias", "NEUTRAL")
            conf = flow_state.get("confidence", 0)
            if bias == "BEARISH" and conf >= FLOW_MIN_CONFIDENCE:
                logger.info(f"BUY blocked by Order Flow: {bias} (conf={conf:.0%})")
                return None

        sl_dist = atr * sl_multiplier
        tp_dist = sl_dist * tp_ratio
        sl = round(price - sl_dist, 2)
        tp = round(price + tp_dist, 2)

        reason = _build_reason("BUY", price, ema21, ema200, rsi, atr, sl, tp)

        indicators = {
            "ema21": round(ema21, 2),
            "ema200": round(ema200, 2),
            "rsi": round(rsi, 1),
            "atr": round(atr, 2),
            "sl_distance": round(sl_dist, 2),
            "tp_distance": round(tp_dist, 2),
        }
        if flow_state and flow_state.get("connected"):
            indicators["flow_bias"] = flow_state.get("flow_bias", "N/A")
            indicators["flow_confidence"] = flow_state.get("confidence", 0)
            indicators["delta_5m"] = flow_state.get("delta_5m", 0)
            indicators["book_imbalance"] = flow_state.get("book_imbalance", 0)

        signal = {
            "type": "BUY",
            "entry_price": round(price, 2),
            "stop_loss": sl,
            "take_profit": tp,
            "timestamp": datetime.utcnow().isoformat(),
            "reason": reason,
            "indicators": indicators,
        }
        logger.info(f"BUY SIGNAL @ {price:.2f} | SL={sl} TP={tp} | Flow={flow_state.get('flow_bias','N/A') if flow_state else 'OFF'}")
        return signal

    # ════════════════════════════════════════════════════
    #  CHECK SELL: Pullback rejection from EMA21 in downtrend
    # ════════════════════════════════════════════════════
    if (
        price < ema200           # 1. Downtrend
        and rsi > RSI_SELL_MIN   # 2. Not oversold
        and is_red               # 3. Bearish candle
        and candle_high >= ema21  # 4. Wick touched EMA21
        and price < ema21        # 5. Closed below EMA21
    ):
        # Order Flow confirmation filter
        if flow_state and FLOW_REQUIRE_CONFIRM:
            bias = flow_state.get("flow_bias", "NEUTRAL")
            conf = flow_state.get("confidence", 0)
            if bias == "BULLISH" and conf >= FLOW_MIN_CONFIDENCE:
                logger.info(f"SELL blocked by Order Flow: {bias} (conf={conf:.0%})")
                return None

        sl_dist = atr * sl_multiplier
        tp_dist = sl_dist * tp_ratio
        sl = round(price + sl_dist, 2)
        tp = round(price - tp_dist, 2)

        reason = _build_reason("SELL", price, ema21, ema200, rsi, atr, sl, tp)

        indicators = {
            "ema21": round(ema21, 2),
            "ema200": round(ema200, 2),
            "rsi": round(rsi, 1),
            "atr": round(atr, 2),
            "sl_distance": round(sl_dist, 2),
            "tp_distance": round(tp_dist, 2),
        }
        if flow_state and flow_state.get("connected"):
            indicators["flow_bias"] = flow_state.get("flow_bias", "N/A")
            indicators["flow_confidence"] = flow_state.get("confidence", 0)
            indicators["delta_5m"] = flow_state.get("delta_5m", 0)
            indicators["book_imbalance"] = flow_state.get("book_imbalance", 0)

        signal = {
            "type": "SELL",
            "entry_price": round(price, 2),
            "stop_loss": sl,
            "take_profit": tp,
            "timestamp": datetime.utcnow().isoformat(),
            "reason": reason,
            "indicators": indicators,
        }
        logger.info(f"SELL SIGNAL @ {price:.2f} | SL={sl} TP={tp} | Flow={flow_state.get('flow_bias','N/A') if flow_state else 'OFF'}")
        return signal

    logger.debug("No signal — conditions not met")
    return None


def _build_reason(
    sig_type: str, price: float, ema21: float, ema200: float,
    rsi: float, atr: float, sl: float, tp: float,
) -> str:
    """Build human-readable reason string (HTML-safe)."""
    trend = "UPTREND" if price > ema200 else "DOWNTREND"
    action = "Pullback bounce dari EMA21" if sig_type == "BUY" else "Pullback rejection dari EMA21"

    lines = [
        f"Signal: {sig_type} (EMA21 Pullback)",
        f"",
        f"Trend: {trend} (Price {'>' if sig_type == 'BUY' else '<'} EMA200)",
        f"Price: {price:.2f}",
        f"EMA 21: {ema21:.2f}",
        f"EMA 200: {ema200:.2f}",
        f"RSI: {rsi:.1f}",
        f"ATR: {atr:.2f}",
        f"",
        f"Action: {action}",
        f"SL: {sl:.2f} (3x ATR = {atr * 3:.2f})",
        f"TP: {tp:.2f} (RR 1:1.5)",
    ]
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════
# STRATEGY 2: Momentum + EMA Ribbon Scalp (M5)
#
# ENTRY BUY:
#   1. EMA Ribbon bullish: EMA5 > EMA9 > EMA21
#   2. Momentum candle: body > 2x average body (10-period)
#   3. Green candle (close > open)
#   4. Close > EMA9 (confirming direction)
#
# ENTRY SELL:
#   1. EMA Ribbon bearish: EMA5 < EMA9 < EMA21
#   2. Momentum candle: body > 2x average body
#   3. Red candle (close < open)
#   4. Close < EMA9
#
# SL: 2.0x ATR | TP: SL x 2.0 (RR 1:2)
# ══════════════════════════════════════════════════════════════

from config import (
    SCALP_EMA5_PERIOD,
    SCALP_EMA9_PERIOD,
    SCALP_EMA21_PERIOD,
    SCALP_ATR_PERIOD,
    SCALP_BODY_LOOKBACK,
    SCALP_BODY_MULTIPLIER,
    SCALP_SL_ATR_MULTIPLIER,
    SCALP_TP_RR_RATIO,
)

scalp_logger = setup_logger("strategy.scalp")


def _compute_scalp_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Compute indicators for the scalping strategy."""
    out = df.copy()

    out["ema5"] = out["close"].ewm(span=SCALP_EMA5_PERIOD, adjust=False).mean()
    out["ema9"] = out["close"].ewm(span=SCALP_EMA9_PERIOD, adjust=False).mean()
    out["ema21"] = out["close"].ewm(span=SCALP_EMA21_PERIOD, adjust=False).mean()

    # ATR
    hl = out["high"] - out["low"]
    hc = (out["high"] - out["close"].shift()).abs()
    lc = (out["low"] - out["close"].shift()).abs()
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    out["atr"] = tr.rolling(window=SCALP_ATR_PERIOD).mean()

    # Body size and average
    out["body"] = (out["close"] - out["open"]).abs()
    out["avg_body"] = out["body"].rolling(window=SCALP_BODY_LOOKBACK).mean()

    return out


def evaluate_scalp(df: pd.DataFrame, flow_state: Optional[Dict] = None) -> Optional[Dict[str, Any]]:
    """
    Evaluate the Momentum + EMA Ribbon scalping strategy on M5 data.

    Args:
        df: OHLCV DataFrame with at least 30 rows
        flow_state: Optional order flow state from Binance WebSocket

    Returns:
        Signal dict or None if no valid signal.
    """
    if df is None or len(df) < 30:
        scalp_logger.warning(f"Insufficient M5 data ({len(df) if df is not None else 0} bars)")
        return None

    df = _compute_scalp_indicators(df)

    last = df.iloc[-1]

    # Check indicators are ready
    if pd.isna(last["atr"]) or last["atr"] < 0.1:
        scalp_logger.debug("Scalp ATR not ready")
        return None
    if pd.isna(last["ema21"]) or pd.isna(last["avg_body"]):
        scalp_logger.debug("Scalp indicators not ready")
        return None

    price = float(last["close"])
    ema5 = float(last["ema5"])
    ema9 = float(last["ema9"])
    ema21 = float(last["ema21"])
    atr = float(last["atr"])
    body = float(last["body"])
    avg_body = float(last["avg_body"])
    candle_open = float(last["open"])
    is_green = price > candle_open
    is_red = price < candle_open
    
    dyn_params = load_dynamic_params()
    sl_multiplier = dyn_params.get("scalp_sl_atr_multiplier", SCALP_SL_ATR_MULTIPLIER)
    tp_ratio = dyn_params.get("scalp_tp_rr_ratio", SCALP_TP_RR_RATIO)

    # EMA Ribbon check
    ribbon_bull = ema5 > ema9 > ema21
    ribbon_bear = ema5 < ema9 < ema21

    # Momentum check
    is_momentum = body > SCALP_BODY_MULTIPLIER * avg_body if avg_body > 0 else False

    scalp_logger.debug(
        f"M5 | Price={price:.2f} EMA5={ema5:.2f} EMA9={ema9:.2f} EMA21={ema21:.2f} "
        f"ATR={atr:.2f} Body={body:.2f}/{avg_body:.2f} "
        f"Ribbon={'BULL' if ribbon_bull else ('BEAR' if ribbon_bear else 'FLAT')}"
    )

    # ═══ BUY: Momentum candle in bullish ribbon ═══
    if ribbon_bull and is_momentum and is_green and price > ema9:
        # Order Flow confirmation filter
        if flow_state and FLOW_REQUIRE_CONFIRM:
            bias = flow_state.get("flow_bias", "NEUTRAL")
            conf = flow_state.get("confidence", 0)
            if bias == "BEARISH" and conf >= FLOW_MIN_CONFIDENCE:
                scalp_logger.info(f"SCALP BUY blocked by Order Flow: {bias} (conf={conf:.0%})")
                return None

        sl_dist = atr * sl_multiplier
        tp_dist = sl_dist * tp_ratio
        sl = round(price - sl_dist, 2)
        tp = round(price + tp_dist, 2)

        indicators = {
            "ema5": round(ema5, 2),
            "ema9": round(ema9, 2),
            "ema21": round(ema21, 2),
            "atr": round(atr, 2),
            "body": round(body, 2),
            "avg_body": round(avg_body, 2),
            "sl_distance": round(sl_dist, 2),
            "tp_distance": round(tp_dist, 2),
        }
        if flow_state and flow_state.get("connected"):
            indicators["flow_bias"] = flow_state.get("flow_bias", "N/A")
            indicators["flow_confidence"] = flow_state.get("confidence", 0)
            indicators["delta_5m"] = flow_state.get("delta_5m", 0)
            indicators["book_imbalance"] = flow_state.get("book_imbalance", 0)

        signal = {
            "type": "BUY",
            "strategy": "SCALP",
            "entry_price": round(price, 2),
            "stop_loss": sl,
            "take_profit": tp,
            "timestamp": datetime.utcnow().isoformat(),
            "reason": f"Momentum + EMA Ribbon BUY (Flow: {flow_state.get('flow_bias','OFF') if flow_state else 'OFF'})",
            "indicators": indicators,
        }
        scalp_logger.info(f"SCALP BUY @ {price:.2f} | SL={sl} TP={tp} | Flow={flow_state.get('flow_bias','N/A') if flow_state else 'OFF'}")
        return signal

    # ═══ SELL: Momentum candle in bearish ribbon ═══
    if ribbon_bear and is_momentum and is_red and price < ema9:
        # Order Flow confirmation filter
        if flow_state and FLOW_REQUIRE_CONFIRM:
            bias = flow_state.get("flow_bias", "NEUTRAL")
            conf = flow_state.get("confidence", 0)
            if bias == "BULLISH" and conf >= FLOW_MIN_CONFIDENCE:
                scalp_logger.info(f"SCALP SELL blocked by Order Flow: {bias} (conf={conf:.0%})")
                return None

        sl_dist = atr * sl_multiplier
        tp_dist = sl_dist * tp_ratio
        sl = round(price + sl_dist, 2)
        tp = round(price - tp_dist, 2)

        indicators = {
            "ema5": round(ema5, 2),
            "ema9": round(ema9, 2),
            "ema21": round(ema21, 2),
            "atr": round(atr, 2),
            "body": round(body, 2),
            "avg_body": round(avg_body, 2),
            "sl_distance": round(sl_dist, 2),
            "tp_distance": round(tp_dist, 2),
        }
        if flow_state and flow_state.get("connected"):
            indicators["flow_bias"] = flow_state.get("flow_bias", "N/A")
            indicators["flow_confidence"] = flow_state.get("confidence", 0)
            indicators["delta_5m"] = flow_state.get("delta_5m", 0)
            indicators["book_imbalance"] = flow_state.get("book_imbalance", 0)

        signal = {
            "type": "SELL",
            "strategy": "SCALP",
            "entry_price": round(price, 2),
            "stop_loss": sl,
            "take_profit": tp,
            "timestamp": datetime.utcnow().isoformat(),
            "reason": f"Momentum + EMA Ribbon SELL (Flow: {flow_state.get('flow_bias','OFF') if flow_state else 'OFF'})",
            "indicators": indicators,
        }
        scalp_logger.info(f"SCALP SELL @ {price:.2f} | SL={sl} TP={tp} | Flow={flow_state.get('flow_bias','N/A') if flow_state else 'OFF'}")
        return signal

    scalp_logger.debug("No scalp signal")
    return None

