"""
XAU MANIA - Visual Chart Renderer
Generates beautiful candlestick charts with entry, SL, TP, and EMA lines.
"""

import os
import io
from pathlib import Path
import pandas as pd
import mplfinance as mpf
from config import BASE_DIR
from utils.logger import setup_logger

logger = setup_logger("utils.chart_renderer")


def generate_signal_chart(df: pd.DataFrame, signal: dict) -> str:
    """
    Generates a chart image for a trading signal and saves it to a file.
    Returns the absolute path to the generated PNG file.
    """
    try:
        # Prepare data (use last 60 candles for zooming in)
        plot_df = df.tail(60).copy()
        
        # Ensure index is datetime
        if not pd.api.types.is_datetime64_any_dtype(plot_df.index):
            plot_df.index = pd.to_datetime(plot_df.index)

        # Style configuration
        mc = mpf.make_marketcolors(up='#00ff00', down='#ff0000',
                                   edge='inherit', wick='inherit',
                                   volume='in', ohlc='inherit')
        s = mpf.make_mpf_style(marketcolors=mc, gridstyle=':', y_on_right=True,
                               facecolor='#1e1e1e', edgecolor='#ffffff',
                               figcolor='#121212', rc={'text.color': '#ffffff', 'axes.labelcolor': '#ffffff', 'xtick.color': '#ffffff', 'ytick.color': '#ffffff'})

        # Additional plots (EMAs)
        addplots = []
        strategy = signal.get("strategy", "UNKNOWN")
        
        if strategy == "INTRADAY":
            # Plot EMA 21 and EMA 200
            if "ema21" in plot_df.columns:
                addplots.append(mpf.make_addplot(plot_df['ema21'], color='#ffeb3b', width=1.5))
            if "ema200" in plot_df.columns:
                addplots.append(mpf.make_addplot(plot_df['ema200'], color='#2196f3', width=2.0))
        else: # SCALP
            # Plot Ribbon
            if "ema5" in plot_df.columns:
                addplots.append(mpf.make_addplot(plot_df['ema5'], color='#00e5ff', width=1.5))
            if "ema9" in plot_df.columns:
                addplots.append(mpf.make_addplot(plot_df['ema9'], color='#ff4081', width=1.5))
            if "ema21" in plot_df.columns:
                addplots.append(mpf.make_addplot(plot_df['ema21'], color='#ffeb3b', width=1.5))

        # Horizontal lines for Entry, SL, TP
        entry_price = float(signal["entry_price"])
        sl_price = float(signal["stop_loss"])
        tp_price = float(signal["take_profit"])

        hlines = dict(
            hlines=[tp_price, entry_price, sl_price],
            colors=['#00ff00', '#2196f3', '#ff0000'],
            linestyle=['--', '-', '--'],
            linewidths=[2, 1.5, 2]
        )

        # Output path
        chart_dir = BASE_DIR / "data" / "charts"
        chart_dir.mkdir(exist_ok=True, parents=True)
        img_path = str(chart_dir / f"signal_{int(pd.Timestamp.now().timestamp())}.png")

        title = f"{signal['type']} {signal.get('strategy', 'XAU')} @ {entry_price:.2f}"
        
        # Plot and save
        mpf.plot(plot_df, type='candle', style=s,
                 addplot=addplots,
                 hlines=hlines,
                 title=title,
                 figsize=(10, 6),
                 tight_layout=True,
                 savefig=img_path)

        return img_path

    except Exception as e:
        logger.error(f"Failed to generate chart: {e}")
        return ""
