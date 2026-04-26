"""
XAU MANIA - Telegram Notification
Sends formatted trading signals to Telegram.
All messages use HTML-safe escaping to prevent parse errors.
"""

import html
import requests
import pandas as pd
from typing import Optional
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, ENABLE_CHART_SNAPSHOT
from utils.logger import setup_logger

logger = setup_logger("notification.telegram")


def send_telegram_message(message: str, parse_mode: str = "HTML") -> bool:
    """Send a message to the configured Telegram chat."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.warning("Telegram not configured (missing token or chat ID)")
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True,
    }

    for attempt in range(3):
        try:
            resp = requests.post(url, json=payload, timeout=10)
            if resp.status_code == 200:
                logger.info("Telegram message sent")
                return True
            logger.warning(
                f"Telegram error (attempt {attempt+1}): "
                f"{resp.status_code} {resp.text[:200]}"
            )
        except requests.exceptions.RequestException as e:
            logger.error(f"Telegram network error (attempt {attempt+1}): {e}")

    return False


def send_telegram_photo(photo_path: str, caption: str, parse_mode: str = "HTML") -> bool:
    """Send a photo to the configured Telegram chat with a caption."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.warning("Telegram not configured")
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendPhoto"
    
    try:
        with open(photo_path, "rb") as photo:
            payload = {
                "chat_id": TELEGRAM_CHAT_ID,
                "caption": caption,
                "parse_mode": parse_mode,
            }
            files = {"photo": photo}
            
            resp = requests.post(url, data=payload, files=files, timeout=20)
            if resp.status_code == 200:
                logger.info(f"Telegram photo sent: {photo_path}")
                return True
            logger.warning(f"Telegram photo error: {resp.status_code} {resp.text[:200]}")
    except Exception as e:
        logger.error(f"Telegram photo network error: {e}")

    return False


def format_signal_message(signal: dict) -> str:
    """Format a trading signal into a Telegram message (HTML-safe)."""
    sig_type = signal["type"]
    strategy = signal.get("strategy", "INTRADAY")
    emoji = "🟢" if sig_type == "BUY" else "🔴"
    icon = "📈" if sig_type == "BUY" else "📉"

    ind = signal.get("indicators", {})
    sl_dist = ind.get("sl_distance", 0)
    tp_dist = ind.get("tp_distance", 0)

    # Strategy-specific info
    if strategy == "SCALP":
        strat_name = "Momentum + EMA Ribbon"
        strat_tf = "M5 (Scalping)"
        rr_label = "1:2"
        indicator_lines = (
            f"  EMA 5:   <code>{ind.get('ema5', 'N/A')}</code>\n"
            f"  EMA 9:   <code>{ind.get('ema9', 'N/A')}</code>\n"
            f"  EMA 21:  <code>{ind.get('ema21', 'N/A')}</code>\n"
            f"  ATR:     <code>{ind.get('atr', 'N/A')}</code>\n"
            f"  Body:    <code>{ind.get('body', 'N/A')}</code> (avg {ind.get('avg_body', 'N/A')})"
        )
    else:
        strat_name = "EMA21 Pullback + Trend"
        strat_tf = "H1 (Intraday)"
        rr_label = "1:1.5"
        indicator_lines = (
            f"  EMA 21:  <code>{ind.get('ema21', 'N/A')}</code>\n"
            f"  EMA 200: <code>{ind.get('ema200', 'N/A')}</code>\n"
            f"  RSI:     <code>{ind.get('rsi', 'N/A')}</code>\n"
            f"  ATR:     <code>{ind.get('atr', 'N/A')}</code>"
        )

    strat_badge = "⚡ SCALP" if strategy == "SCALP" else "📊 INTRADAY"

    msg = (
        f"{emoji} <b>XAU/USD {sig_type} SIGNAL</b> {icon}\n"
        f"🏷 <b>{strat_badge}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 <b>Entry:</b>  <code>{signal['entry_price']}</code>\n"
        f"🛡️ <b>Stop Loss:</b>  <code>{signal['stop_loss']}</code> ({sl_dist:.2f})\n"
        f"🎯 <b>Take Profit:</b>  <code>{signal['take_profit']}</code> ({tp_dist:.2f})\n"
        f"📊 <b>R:R</b> = {rr_label}\n"
        f"⏰ <b>Time:</b> {signal['timestamp']}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"<b>📋 Indicators:</b>\n"
        f"{indicator_lines}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📐 <b>Strategy:</b> {strat_name}\n"
        f"🕐 <b>Timeframe:</b> {strat_tf}\n"
        f"⚠️ <i>Signal only — not financial advice</i>\n"
        f"🤖 <i>XAU MANIA Agent v3.0</i>"
    )
    return msg


async def send_signal(signal: dict, df: Optional[pd.DataFrame] = None) -> bool:
    """Format and send a signal alert (with optional chart photo)."""
    msg = format_signal_message(signal)
    
    # Send chart if enabled and dataframe provided
    if ENABLE_CHART_SNAPSHOT and df is not None:
        from utils.chart_renderer import generate_signal_chart
        import asyncio
        
        loop = asyncio.get_event_loop()
        chart_path = await loop.run_in_executor(None, generate_signal_chart, df, signal)
        
        if chart_path:
            success = send_telegram_photo(chart_path, msg)
            if success:
                # Clean up image after sending
                import os
                try:
                    os.remove(chart_path)
                except Exception:
                    pass
                return True

    # Fallback to text message if chart fails or is disabled
    return send_telegram_message(msg)


def send_signal_sync(signal: dict) -> bool:
    """Synchronous version for non-async contexts."""
    msg = format_signal_message(signal)
    return send_telegram_message(msg)
