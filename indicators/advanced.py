import pandas as pd
import ta
from typing import Optional, Dict

def calculate_advanced_indicators(df: pd.DataFrame) -> Optional[pd.DataFrame]:
    """Calculate advanced indicators like Bollinger Bands and ATR."""
    if df is None or len(df) < 20:
        return None
        
    try:
        # Bollinger Bands (Mean Reversion)
        bb = ta.volatility.BollingerBands(close=df["close"], window=20, window_dev=2.5)
        df["bb_upper"] = bb.bollinger_hband()
        df["bb_lower"] = bb.bollinger_lband()
        
        # ATR for dynamic volatility-based SL/TP
        df["atr"] = ta.volatility.AverageTrueRange(high=df["high"], low=df["low"], close=df["close"], window=14).average_true_range()
        
        return df
    except Exception as e:
        import logging
        logging.getLogger("indicators.advanced").error(f"Error calculating advanced indicators: {e}")
        return None
