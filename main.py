"""
XAU MANIA — Main Entry Point
Strategy: EMA21 Pullback + RSI + EMA200 Trend (H1)

Usage:
    python main.py
"""

import asyncio
import signal
import sys
from utils.logger import setup_logger
from utils.database import init_db
from bot.telegram_bot import create_bot_application
from signal_engine.scanner import SignalScanner
from data.news_monitor import news_monitor
from data.orderflow import orderflow_ws
from execution.binance_engine import binance_engine
from notification.telegram_notif import send_telegram_message
from config import ORDERFLOW_ENABLED

logger = setup_logger("main")


def main():
    """Main entry point — starts bot + scanner."""
    logger.info("═══════════════════════════════════════════════")
    logger.info("   XAU MANIA — AI Trading Signal Agent")
    logger.info("   Strategy 1: EMA21 Pullback (H1 Intraday)")
    logger.info("   Strategy 2: Momentum + EMA Ribbon (M5 Scalp)")
    logger.info("   Starting up...")
    logger.info("═══════════════════════════════════════════════")

    # 1. Initialize database
    init_db()
    logger.info("Database ready")

    # 2. Send startup notification
    flow_status = "ON" if ORDERFLOW_ENABLED else "OFF"
    send_telegram_message(
        "🚀 <b>XAU MANIA v5.0</b> — Agent Started!\n"
        "📊 Strategy 1: EMA21 Pullback (H1 Intraday)\n"
        "⚡ Strategy 2: Momentum + EMA Ribbon (M5 Scalp)\n"
        f"🔄 Order Flow Filter: {flow_status}\n"
        "🤖 Binance Futures Auto-Execution: Ready\n"
        "🛡️ Dynamic Risk (Smart Exit): ON\n"
        "📸 Visual Chart Snapshot: ON\n"
        "🕐 Scan interval: 3 min\n"
        "Use /status to check or /help for commands.",
        parse_mode="HTML",
    )

    # 3. Create Telegram bot
    app = create_bot_application()
    logger.info("Telegram bot ready")

    # 4. Create scanner
    scanner = SignalScanner()

    # 5. Run bot with scanner as background task
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    async def run_all():
        """Run bot polling and scanner concurrently."""
        await app.initialize()
        await app.start()

        await app.updater.start_polling(
            drop_pending_updates=True,
            allowed_updates=["message"],
        )

        logger.info("Telegram bot polling started")
        logger.info("Signal scanner starting...")

        scanner_task = asyncio.create_task(scanner.start())
        news_task = asyncio.create_task(news_monitor.start())

        # Start Binance Engine
        await binance_engine.connect()

        # Start Order Flow WebSocket (if enabled)
        flow_task = None
        if ORDERFLOW_ENABLED:
            flow_task = asyncio.create_task(orderflow_ws.start())
            logger.info("Order Flow WebSocket starting...")
        else:
            logger.info("Order Flow disabled (set ORDERFLOW_ENABLED=true to enable)")

        stop_event = asyncio.Event()

        def handle_signal(sig_num, frame):
            logger.info(f"Received signal {sig_num}, shutting down...")
            stop_event.set()

        signal.signal(signal.SIGINT, handle_signal)
        signal.signal(signal.SIGTERM, handle_signal)

        try:
            await stop_event.wait()
        except (KeyboardInterrupt, SystemExit):
            pass
        finally:
            logger.info("Shutting down gracefully...")
            scanner_task.cancel()
            news_task.cancel()
            if flow_task:
                flow_task.cancel()
                await orderflow_ws.stop()
            await app.updater.stop()
            await app.stop()
            await app.shutdown()
            logger.info("Shutdown complete")

    try:
        loop.run_until_complete(run_all())
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    finally:
        loop.close()


if __name__ == "__main__":
    main()
