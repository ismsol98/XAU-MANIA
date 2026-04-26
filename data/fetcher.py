"""
XAU MANIA - Market Data Fetcher (TradingView)
Fetches XAUUSD H1 data from TradingView via tvDatafeed.
"""

import time
import pandas as pd
from typing import Optional
from config import XAU_SYMBOL, XAU_EXCHANGE, STRATEGY_TIMEFRAME, SCALP_TIMEFRAME
from utils.logger import setup_logger
from tvDatafeed import TvDatafeed, Interval
import logging

logging.getLogger("tvDatafeed").setLevel(logging.ERROR)

logger = setup_logger("data.fetcher")

INTERVAL_MAP = {
    "1min": Interval.in_1_minute,
    "5min": Interval.in_5_minute,
    "15min": Interval.in_15_minute,
    "1h": Interval.in_1_hour,
    "4h": Interval.in_4_hour,
    "1day": Interval.in_daily,
}

_tv: Optional[TvDatafeed] = None


def _get_tv() -> TvDatafeed:
    """Lazy-init singleton TvDatafeed connection."""
    global _tv
    if _tv is None:
        _tv = TvDatafeed()
    return _tv


def fetch_ohlcv(
    interval: str = "1h",
    n_bars: int = 300,
) -> Optional[pd.DataFrame]:
    """
    Fetch XAUUSD OHLCV data from TradingView with retry.

    Returns DataFrame with columns: datetime, open, high, low, close, volume
    """
    global _tv
    tv_interval = INTERVAL_MAP.get(interval)
    if tv_interval is None:
        logger.error(f"Unknown interval: {interval}")
        return None

    for attempt in range(3):
        try:
            tv = _get_tv()
            df = tv.get_hist(
                symbol=XAU_SYMBOL,
                exchange=XAU_EXCHANGE,
                interval=tv_interval,
                n_bars=n_bars,
            )

            if df is None or df.empty:
                if attempt < 2:
                    logger.debug(f"No data, retry {attempt + 1}")
                    _tv = None
                    time.sleep(2)
                    continue
                logger.warning(f"No data from TradingView for {XAU_SYMBOL} {interval}")
                return None

            df = df.copy().reset_index()

            if "symbol" in df.columns:
                df = df.drop(columns=["symbol"])

            for col in ["open", "high", "low", "close", "volume"]:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors="coerce")

            if "volume" not in df.columns:
                df["volume"] = 0
            df.loc[:, "volume"] = df["volume"].fillna(0)

            df = df.sort_values("datetime").tail(n_bars).reset_index(drop=True)
            logger.info(f"Fetched {len(df)} candles {XAU_SYMBOL} {interval}")
            return df

        except Exception as e:
            logger.error(f"Fetch error (attempt {attempt + 1}): {e}")
            _tv = None
            if attempt < 2:
                time.sleep(2)

    return None


def fetch_strategy_data() -> Optional[pd.DataFrame]:
    """Fetch H1 data for the EMA21 Pullback strategy. Needs 250+ bars for EMA200."""
    return fetch_ohlcv(interval=STRATEGY_TIMEFRAME, n_bars=300)


def fetch_scalp_data() -> Optional[pd.DataFrame]:
    """Fetch M5 data for the Momentum + EMA Ribbon scalping strategy."""
    return fetch_ohlcv(interval=SCALP_TIMEFRAME, n_bars=200)


def fetch_current_price() -> Optional[float]:
    """Fetch the latest XAUUSD price from M1."""
    df = fetch_ohlcv(interval="1min", n_bars=1)
    if df is not None and not df.empty:
        return float(df["close"].iloc[-1])
    return None

