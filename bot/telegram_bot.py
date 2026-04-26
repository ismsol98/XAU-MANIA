"""
XAU MANIA - Telegram Bot Command Handler
Handles all /commands and free-form chat via python-telegram-bot.
"""

import asyncio
import json
from telegram import Update, BotCommand, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
)
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
from data.fetcher import fetch_current_price
from utils.database import (
    get_signal_stats,
    get_open_signals,
    get_recent_signals,
)
from ai_learning.brain import (
    get_memory_report,
    generate_lessons,
    get_lessons_report,
    run_evolution,
    get_evolve_status,
    chat_with_ai,
)
from backtest.engine import run_backtest, format_backtest_report
from utils.logger import setup_logger

logger = setup_logger("bot.telegram")

# Max message length for Telegram
MAX_MSG = 4000


def _truncate(text: str) -> str:
    """Truncate message to Telegram limit."""
    if len(text) > MAX_MSG:
        return text[:MAX_MSG - 20] + "\n\n... (truncated)"
    return text


# ═══════════════════════════════════════════════════════════
# Command Handlers
# ═══════════════════════════════════════════════════════════


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command."""
    msg = (
        "🤖 <b>XAU MANIA v4.0 — AI Trading Agent</b>\n\n"
        "Bot Emas (XAU/USD) otomatis berbasis AI dengan dual-strategy + Order Flow.\n\n"
        "<b>Daftar Perintah:</b>\n"
        "/status — Cek status bot\n"
        "/position — Posisi trading yang sedang terbuka\n"
        "/orderflow — Dashboard Order Flow realtime\n"
        "/pnl — Laporan Profit & Loss\n"
        "/winrate — Statistik rasio kemenangan\n"
        "/price — Harga XAU/USD Realtime\n"
        "/news — Jadwal Berita Ekonomi USD (ForexFactory)\n"
        "/backtest — Jalankan backtest\n"
        "/memory — Memori historis trade\n"
        "/lessons — Analisis pembelajaran AI\n"
        "/evolve — Status evolusi AI\n\n"
        "💬 <i>Atau langsung ketik pesan apa saja untuk ngobrol dengan AI!</i>\n"
    )
    
    keyboard = [
        [
            InlineKeyboardButton("📊 Cek PnL", callback_data='cmd_pnl'),
            InlineKeyboardButton("🤖 Status Bot", callback_data='cmd_status')
        ],
        [
            InlineKeyboardButton("📰 Jadwal News", callback_data='cmd_news'),
            InlineKeyboardButton("💰 XAU Price", callback_data='cmd_price')
        ],
        [
            InlineKeyboardButton("📚 AI Lessons", callback_data='cmd_lessons'),
            InlineKeyboardButton("📈 Winrate", callback_data='cmd_winrate')
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.message:
        await update.message.reply_text(msg, parse_mode="HTML", reply_markup=reply_markup)
    elif update.callback_query:
        await update.callback_query.message.reply_text(msg, parse_mode="HTML", reply_markup=reply_markup)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    await cmd_start(update, context)


async def cmd_news(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /news command."""
    try:
        from data.news_monitor import news_monitor
        target = update.message or update.callback_query.message
        await target.reply_text("⏳ Mengambil jadwal berita...", parse_mode="HTML")
        loop = asyncio.get_event_loop()
        msg = await loop.run_in_executor(None, news_monitor.get_today_news_summary)
        await target.reply_text(msg, parse_mode="HTML")
    except ImportError:
        target = update.message or update.callback_query.message
        await target.reply_text("⚠️ News monitor not available in this version.")


async def cmd_orderflow(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /orderflow command — shows live order flow dashboard."""
    from data.orderflow import orderflow_ws

    target = update.message or update.callback_query.message
    state = orderflow_ws.get_flow_state()

    if not state.get("connected"):
        await target.reply_text(
            "🔄 <b>Order Flow — Disconnected</b>\n\n"
            "WebSocket ke Binance XAUUSDT belum terhubung.\n"
            "<i>Sistem akan otomatis reconnect.</i>",
            parse_mode="HTML"
        )
        return

    # Flow bias emoji
    bias = state.get("flow_bias", "NEUTRAL")
    if bias == "BULLISH":
        bias_emoji = "🟢 BULLISH"
    elif bias == "BEARISH":
        bias_emoji = "🔴 BEARISH"
    else:
        bias_emoji = "⚪ NEUTRAL"

    conf = state.get("confidence", 0)
    d1 = state.get("delta_1m", 0)
    d5 = state.get("delta_5m", 0)
    d15 = state.get("delta_15m", 0)
    bi = state.get("book_imbalance", 1.0)
    bid_total = state.get("bid_wall_total", 0)
    ask_total = state.get("ask_wall_total", 0)
    liq_buy = state.get("liq_buy_volume", 0)
    liq_sell = state.get("liq_sell_volume", 0)
    liq_count = len(state.get("recent_liquidations", []))

    # Book imbalance description
    if bi > 1.3:
        book_desc = "Buy walls dominant 🛡️"
    elif bi < 0.7:
        book_desc = "Sell walls dominant ⚔️"
    else:
        book_desc = "Balanced ⚖️"

    msg = (
        f"🔄 <b>ORDER FLOW — Binance XAUUSDT</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"<b>📊 Flow Bias:</b> {bias_emoji}\n"
        f"<b>🎯 Confidence:</b> {conf:.0%}\n\n"
        f"<b>📈 Volume Delta:</b>\n"
        f"  1m:  <code>{d1:+.4f}</code>\n"
        f"  5m:  <code>{d5:+.4f}</code>\n"
        f"  15m: <code>{d15:+.4f}</code>\n\n"
        f"<b>📕 Order Book (Top 10):</b>\n"
        f"  Imbalance: <code>{bi:.2f}</code> ({book_desc})\n"
        f"  Bid Total: <code>{bid_total:.4f}</code>\n"
        f"  Ask Total: <code>{ask_total:.4f}</code>\n\n"
        f"<b>💥 Liquidations (5m):</b>\n"
        f"  Events: {liq_count}\n"
        f"  Short Squeezed: <code>${liq_buy:.0f}</code>\n"
        f"  Long Flushed: <code>${liq_sell:.0f}</code>\n\n"
        f"<i>Data ini digunakan sebagai confirmation filter.\n"
        f"Jika flow berlawanan dengan sinyal, sinyal di-skip.</i>"
    )
    await target.reply_text(msg, parse_mode="HTML")


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /status command."""
    stats = get_signal_stats()
    open_sigs = get_open_signals()

    from data.orderflow import orderflow_ws
    flow_state = orderflow_ws.get_flow_state()
    flow_connected = flow_state.get("connected", False)

    msg = (
        f"🤖 <b>XAU MANIA v4.0 — Status</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📡 Engine: 🟢 RUNNING\n"
        f"📐 Strategy 1: EMA21 Pullback (H1) | RR 1:1.5\n"
        f"⚡ Strategy 2: Momentum + EMA Ribbon (M5) | RR 1:2\n"
        f"🔄 Order Flow: {'🟢 Connected' if flow_connected else '🔴 Disconnected'}\n\n"
        f"<b>Stats:</b>\n"
        f"  Total Trades: {stats['total_trades']}\n"
        f"  Open: {stats['open_positions']}\n"
        f"  ✅ Wins: {stats['wins']} | ❌ Losses: {stats['losses']}\n"
        f"  Winrate: {stats['winrate']}%\n"
        f"  PnL: ${stats['total_pnl']}\n"
        f"  Profit Factor: {stats['profit_factor']}\n"
    )
    if open_sigs:
        msg += f"\n<b>Open Positions ({len(open_sigs)}):</b>\n"
        for s in open_sigs:
            emoji = "🟢" if s["signal_type"] == "BUY" else "🔴"
            msg += f"  {emoji} {s['signal_type']} @ {s['entry_price']} → SL:{s['stop_loss']} TP:{s['take_profit']}\n"

    await update.message.reply_text(msg, parse_mode="HTML")


async def cmd_position(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /position command — shows rich card for each open position."""
    import json
    from data.fetcher import fetch_current_price

    open_sigs = get_open_signals()

    if not open_sigs:
        await update.message.reply_text(
            "📭 <b>No open positions.</b>\n\n"
            "Bot sedang menunggu sinyal valid dari:\n"
            "📐 EMA21 Pullback (H1) atau\n"
            "⚡ Momentum + EMA Ribbon (M5)",
            parse_mode="HTML"
        )
        return

    # Fetch live price once
    loop = asyncio.get_event_loop()
    live_price = await loop.run_in_executor(None, fetch_current_price)

    msg = f"📊 <b>Open Positions ({len(open_sigs)})</b>\n━━━━━━━━━━━━━━━━━━━━━━\n\n"

    for s in open_sigs:
        sig_type = s["signal_type"]
        strategy = s.get("strategy", "INTRADAY")
        entry = float(s["entry_price"])
        sl = float(s["stop_loss"])
        tp = float(s["take_profit"])
        sl_dist = abs(entry - sl)
        tp_dist = abs(tp - entry)

        emoji = "🟢" if sig_type == "BUY" else "🔴"
        strat_badge = "⚡ SCALP" if strategy == "SCALP" else "📊 INTRADAY"
        rr = "1:2" if strategy == "SCALP" else "1:1.5"

        # Live unrealized P&L
        if live_price:
            if sig_type == "BUY":
                unrealized = live_price - entry
            else:
                unrealized = entry - live_price
            pnl_str = f"{'🟢 +' if unrealized >= 0 else '🔴 '}{unrealized:.2f}"
            pnl_pct = (unrealized / sl_dist * 100) if sl_dist > 0 else 0
            pnl_str += f" ({pnl_pct:+.1f}% of SL)"
        else:
            pnl_str = "N/A"

        # Parse indicators
        try:
            ind = json.loads(s.get("indicator_snapshot", "{}"))
        except Exception:
            ind = {}

        msg += f"{emoji} <b>XAU/USD {sig_type}</b> • 🏷 <b>{strat_badge}</b>\n"
        msg += f"━━━━━━━━━━━━━━━━━━━━━━\n"
        msg += f"💰 <b>Entry:</b> <code>{entry}</code>\n"
        msg += f"🛡️ <b>Stop Loss:</b> <code>{sl}</code> ({sl_dist:.2f})\n"
        msg += f"🎯 <b>Take Profit:</b> <code>{tp}</code> ({tp_dist:.2f})\n"
        msg += f"📊 <b>R:R</b> = {rr}\n"
        if live_price:
            msg += f"💹 <b>Live Price:</b> <code>{live_price:.2f}</code>\n"
        msg += f"📈 <b>Unrealized PnL:</b> {pnl_str}\n"
        msg += f"⏰ <b>Opened:</b> {s['timestamp'][:19]}\n"

        if ind:
            msg += f"━━━━━━━━━━━━━━━━━━━━━━\n"
            msg += f"<b>📋 Indicators:</b>\n"
            if strategy == "SCALP":
                if "ema5" in ind:
                    msg += f"  EMA 5:  <code>{ind.get('ema5')}</code>\n"
                if "ema9" in ind:
                    msg += f"  EMA 9:  <code>{ind.get('ema9')}</code>\n"
                if "ema21" in ind:
                    msg += f"  EMA 21: <code>{ind.get('ema21')}</code>\n"
                if "atr" in ind:
                    msg += f"  ATR:    <code>{ind.get('atr')}</code>\n"
                if "body" in ind:
                    msg += f"  Body:   <code>{ind.get('body')}</code> (avg {ind.get('avg_body', 'N/A')})\n"
            else:
                if "ema21" in ind:
                    msg += f"  EMA 21:  <code>{ind.get('ema21')}</code>\n"
                if "ema200" in ind:
                    msg += f"  EMA 200: <code>{ind.get('ema200')}</code>\n"
                if "rsi" in ind:
                    msg += f"  RSI:     <code>{ind.get('rsi')}</code>\n"
                if "atr" in ind:
                    msg += f"  ATR:     <code>{ind.get('atr')}</code>\n"

        tf = "M5 (Scalping)" if strategy == "SCALP" else "H1 (Intraday)"
        strat_name = "Momentum + EMA Ribbon" if strategy == "SCALP" else "EMA21 Pullback + Trend"
        msg += f"📐 <b>Strategy:</b> {strat_name}\n"
        msg += f"🕐 <b>Timeframe:</b> {tf}\n\n"

    await update.message.reply_text(_truncate(msg), parse_mode="HTML")


async def cmd_pnl(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /pnl command."""
    stats = get_signal_stats()
    recent = get_recent_signals(10)

    msg = (
        f"💰 <b>Profit & Loss Report</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"💵 Total PnL: <b>${stats['total_pnl']}</b>\n"
        f"📊 Trades: {stats['total_trades']}\n"
        f"✅ Wins: {stats['wins']} | ❌ Losses: {stats['losses']}\n"
        f"🏆 Profit Factor: {stats['profit_factor']}\n"
        f"📉 Max Drawdown: ${stats['max_drawdown']}\n\n"
    )

    if recent:
        msg += "<b>Recent:</b>\n"
        for s in recent[:5]:
            emoji = "✅" if s["status"] == "WIN" else ("❌" if s["status"] == "LOSS" else "⏳")
            pnl = f"${s['pnl']}" if s.get("pnl") is not None else "—"
            msg += f"  {emoji} {s['signal_type']} @ {s['entry_price']} → {pnl}\n"

    await update.message.reply_text(_truncate(msg), parse_mode="HTML")


async def cmd_winrate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /winrate command."""
    stats = get_signal_stats()

    msg = (
        f"📊 <b>Win Rate Statistics</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🏆 Winrate: <b>{stats['winrate']}%</b>\n\n"
        f"  Total: {stats['total_trades']} trades\n"
        f"  ✅ Wins: {stats['wins']}\n"
        f"  ❌ Losses: {stats['losses']}\n"
        f"  💰 PnL: ${stats['total_pnl']}\n"
        f"  📈 Profit Factor: {stats['profit_factor']}\n"
    )
    await update.message.reply_text(msg, parse_mode="HTML")


async def cmd_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /price command."""
    await update.message.reply_text("⏳ Fetching price...")

    loop = asyncio.get_event_loop()
    price = await loop.run_in_executor(None, fetch_current_price)

    if price:
        msg = (
            f"💰 <b>XAU/USD Price</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"📊 <code>${price:.2f}</code>\n"
        )
    else:
        msg = "⚠️ Could not fetch price. API may be rate-limited."

    await update.message.reply_text(msg, parse_mode="HTML")


async def cmd_backtest(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /backtest command."""
    await update.message.reply_text("⏳ Running backtest (this may take a moment)...")

    loop = asyncio.get_event_loop()
    results = await loop.run_in_executor(None, run_backtest)

    report = format_backtest_report(results)
    await update.message.reply_text(_truncate(report), parse_mode="HTML")


async def cmd_memory(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /memory command."""
    report = get_memory_report()
    await update.message.reply_text(_truncate(report), parse_mode="HTML")


async def cmd_lessons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /lessons command."""
    await update.message.reply_text("🤔 AI is analyzing trade history...")

    loop = asyncio.get_event_loop()
    report = await loop.run_in_executor(None, generate_lessons)

    await update.message.reply_text(_truncate(report), parse_mode="HTML")


async def cmd_evolve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /evolve command."""
    report = get_evolve_status()
    await update.message.reply_text(_truncate(report), parse_mode="HTML")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle free-form chat messages using AI."""
    user_msg = update.message.text
    if not user_msg:
        return

    loop = asyncio.get_event_loop()
    response = await loop.run_in_executor(None, chat_with_ai, user_msg)

    await update.message.reply_text(_truncate(response))


# ═══════════════════════════════════════════════════════════
# Bot Setup
# ═══════════════════════════════════════════════════════════


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle inline keyboard button clicks."""
    query = update.callback_query
    await query.answer()  # Acknowledge the callback
    
    data = query.data
    
    # Map callback data to the respective functions
    if data == 'cmd_pnl':
        await cmd_pnl(update, context)
    elif data == 'cmd_status':
        await cmd_status(update, context)
    elif data == 'cmd_news':
        await cmd_news(update, context)
    elif data == 'cmd_orderflow':
        await cmd_orderflow(update, context)
    elif data == 'cmd_lessons':
        await cmd_lessons(update, context)
    elif data == 'cmd_price':
        await cmd_price(update, context)
    elif data == 'cmd_winrate':
        await cmd_winrate(update, context)
    elif data == 'cmd_evolve':
        await cmd_evolve(update, context)


async def post_init(app: Application):
    """Set bot commands after initialization."""
    commands = [
        BotCommand("start", "Menu Utama"),
        BotCommand("help", "Menu Utama"),
        BotCommand("status", "Status Bot"),
        BotCommand("news", "Jadwal Berita USD"),
        BotCommand("orderflow", "Order Flow Dashboard"),
        BotCommand("position", "Posisi Terbuka"),
        BotCommand("pnl", "Laporan Profit"),
        BotCommand("winrate", "Statistik Winrate"),
        BotCommand("price", "Harga XAU/USD"),
        BotCommand("backtest", "Jalankan Backtest"),
        BotCommand("memory", "Memori Trade"),
        BotCommand("lessons", "Analisis AI"),
        BotCommand("evolve", "Status AI"),
    ]
    await app.bot.set_my_commands(commands)
    logger.info("Telegram bot commands registered")


def create_bot_application() -> Application:
    """Create and configure the Telegram bot application."""
    if not TELEGRAM_BOT_TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN is required")

    app = Application.builder().token(TELEGRAM_BOT_TOKEN).post_init(post_init).build()

    # Register command handlers
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("news", cmd_news))
    app.add_handler(CommandHandler("orderflow", cmd_orderflow))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("position", cmd_position))
    app.add_handler(CommandHandler("pnl", cmd_pnl))
    app.add_handler(CommandHandler("winrate", cmd_winrate))
    app.add_handler(CommandHandler("price", cmd_price))
    app.add_handler(CommandHandler("backtest", cmd_backtest))
    app.add_handler(CommandHandler("memory", cmd_memory))
    app.add_handler(CommandHandler("lessons", cmd_lessons))
    app.add_handler(CommandHandler("evolve", cmd_evolve))

    # Register callback handler
    app.add_handler(CallbackQueryHandler(handle_callback))

    # Free-form chat handler (must be last)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Telegram bot application created")
    return app
