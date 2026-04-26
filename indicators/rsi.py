"""
XAU MANIA - RSI Indicator
Computes RSI(14) using the 'ta' library for accuracy.
"""

import pandas as pd
import ta
from typing import Optional
from utils.logger import setup_logger

logger = setup_logger("indicators.rsi")


def compute_rsi(df: pd.DataFrame, period: int = 14) -> Optional[pd.Series]:
    """
    Compute RSI indicator on a DataFrame with a 'close' column.
    
    Args:
        df: DataFrame with 'close' column
        period: RSI period (default 14)
    
    Returns:
        pandas Series of RSI values, or None on error
    """
    if df is None or df.empty or len(df) < period + 1:
        logger.warning("Insufficient data for RSI calculation")
        return None

    try:
        rsi = ta.momentum.RSIIndicator(close=df["close"], window=period)
        rsi_values = rsi.rsi()
        logger.debug(f"RSI computed: latest={rsi_values.iloc[-1]:.2f}")
        return rsi_values
    except Exception as e:
        logger.error(f"RSI calculation error: {e}")
        return None


def get_latest_rsi(df: pd.DataFrame, period: int = 14) -> Optional[float]:
    """Get the most recent RSI value."""
    rsi_series = compute_rsi(df, period)
    if rsi_series is not None and not rsi_series.empty:
        val = rsi_series.iloc[-1]
        if pd.notna(val):
            return round(float(val), 2)
    return None


def compute_volume_analysis(df: pd.DataFrame, lookback: int = 5) -> dict:
    """
    Analyze volume: check if current volume is below average of last N candles.
    
    Returns:
        {
            'current_volume': float,
            'avg_volume': float,
            'is_below_average': bool
        }
    """
    if df is None or len(df) < lookback + 1:
        return {"current_volume": 0, "avg_volume": 0, "is_below_average": False}

    current_vol = float(df["volume"].iloc[-1])
    # Average of previous N candles (excluding current)
    avg_vol = float(df["volume"].iloc[-(lookback + 1):-1].mean())

    return {
        "current_volume": current_vol,
        "avg_volume": round(avg_vol, 2),
        "is_below_average": current_vol < avg_vol,
    }


def analyze_candle_rejection(df: pd.DataFrame) -> dict:
    """
    Analyze the latest candle for rejection patterns.
    
    Returns:
        {
            'is_bullish_rejection': bool,
            'is_bearish_rejection': bool,
            'body_size': float,
            'upper_wick': float,
            'lower_wick': float,
            'candle_range': float,
            'wick_body_ratio': float
        }
    """
    if df is None or df.empty:
        return {
            "is_bullish_rejection": False,
            "is_bearish_rejection": False,
            "body_size": 0,
            "upper_wick": 0,
            "lower_wick": 0,
            "candle_range": 0,
        }

    candle = df.iloc[-1]
    o, h, l, c = candle["open"], candle["high"], candle["low"], candle["close"]

    body_size = abs(c - o)
    candle_range = h - l

    if candle_range == 0:
        return {
            "is_bullish_rejection": False,
            "is_bearish_rejection": False,
            "body_size": 0,
            "upper_wick": 0,
            "lower_wick": 0,
            "candle_range": 0,
        }

    # Determine real body boundaries
    body_top = max(o, c)
    body_bottom = min(o, c)

    upper_wick = h - body_top
    lower_wick = body_bottom - l

    # ── Bullish Rejection ────────────────────────────
    # Lower wick >= 2x body OR lower wick > 50% range
    # Body must be small (< 40% of range)
    is_bullish = False
    if body_size > 0:
        is_bullish = (
            (lower_wick >= 2 * body_size or lower_wick > 0.5 * candle_range)
            and body_size < 0.4 * candle_range
        )
    elif lower_wick > 0.5 * candle_range:
        # Doji with long lower wick
        is_bullish = True

    # ── Bearish Rejection ────────────────────────────
    # Upper wick >= 2x body OR upper wick > 50% range
    # Body must be small (< 40% of range)
    is_bearish = False
    if body_size > 0:
        is_bearish = (
            (upper_wick >= 2 * body_size or upper_wick > 0.5 * candle_range)
            and body_size < 0.4 * candle_range
        )
    elif upper_wick > 0.5 * candle_range:
        # Doji with long upper wick
        is_bearish = True

    return {
        "is_bullish_rejection": is_bullish,
        "is_bearish_rejection": is_bearish,
        "body_size": round(body_size, 4),
        "upper_wick": round(upper_wick, 4),
        "lower_wick": round(lower_wick, 4),
        "candle_range": round(candle_range, 4),
    }
