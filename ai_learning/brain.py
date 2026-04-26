"""
XAU MANIA - AI Learning Brain
Uses OpenRouter LLM to analyze trade history, extract lessons, and evolve thresholds.
"""

import json
import requests
from typing import Optional, Dict, List
from config import (
    OPENROUTER_API_KEY,
    OPENROUTER_PRIMARY_MODEL,
    OPENROUTER_FALLBACK_MODEL,
    GROQ_API_KEY,
    GROQ_MODEL,
    GROQ_URL,
)
from utils.database import (
    get_recent_signals,
    get_memories,
    get_signal_stats,
    get_lessons,
    save_lesson,
    get_current_thresholds,
    save_threshold,
    get_threshold_history,
)
from utils.logger import setup_logger

logger = setup_logger("ai_learning.brain")

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def _call_llm(prompt: str, system_prompt: str = "", model: str = None) -> Optional[str]:
    """Call OpenRouter LLM with Groq fallback."""
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    # 1. Try OpenRouter
    if OPENROUTER_API_KEY:
        models = [model or OPENROUTER_PRIMARY_MODEL, OPENROUTER_FALLBACK_MODEL]
        for m in models:
            try:
                resp = requests.post(
                    OPENROUTER_URL,
                    headers={
                        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": m,
                        "messages": messages,
                        "max_tokens": 1500,
                        "temperature": 0.3,
                    },
                    timeout=30,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    content = data["choices"][0]["message"]["content"]
                    logger.info(f"LLM response received from OpenRouter ({m})")
                    return content
                logger.warning(f"OpenRouter error ({m}): {resp.status_code}")
            except Exception as e:
                logger.error(f"OpenRouter call failed ({m}): {e}")
    else:
        logger.warning("OpenRouter API key not configured")

    # 2. Try Groq Fallback
    if GROQ_API_KEY:
        try:
            logger.info(f"Falling back to Groq ({GROQ_MODEL})")
            resp = requests.post(
                GROQ_URL,
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": GROQ_MODEL,
                    "messages": messages,
                    "max_tokens": 1500,
                    "temperature": 0.3,
                },
                timeout=30,
            )
            if resp.status_code == 200:
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                logger.info(f"LLM response received from Groq ({GROQ_MODEL})")
                return content
            logger.warning(f"Groq error ({GROQ_MODEL}): {resp.status_code} - {resp.text}")
        except Exception as e:
            logger.error(f"Groq call failed ({GROQ_MODEL}): {e}")
    else:
        logger.warning("Groq API key not configured, no fallback available")

    return None


# ═══════════════════════════════════════════════════════════
# /memory — Trade History & Patterns
# ═══════════════════════════════════════════════════════════


def get_memory_report() -> str:
    """Generate a memory report of recent trades and patterns."""
    memories = get_memories(20)
    stats = get_signal_stats()
    recent = get_recent_signals(10)

    if not recent:
        return "📭 No trading history yet. Memory is empty."

    report = "🧠 <b>MEMORY — Trade History</b>\n"
    report += "━━━━━━━━━━━━━━━━━━━━━━\n\n"

    report += f"📊 Total Trades: {stats['total_trades']}\n"
    report += f"✅ Wins: {stats['wins']} | ❌ Losses: {stats['losses']}\n"
    report += f"📈 Winrate: {stats['winrate']}%\n"
    report += f"💰 Total PnL: ${stats['total_pnl']}\n\n"

    report += "<b>Recent Signals:</b>\n"
    for s in recent[:5]:
        emoji = "🟢" if s["signal_type"] == "BUY" else "🔴"
        status_emoji = "✅" if s["status"] == "WIN" else ("❌" if s["status"] == "LOSS" else "⏳")
        report += f"{emoji} {s['signal_type']} @ {s['entry_price']} → {status_emoji} {s['status']}"
        if s.get("pnl") is not None:
            report += f" (${s['pnl']})"
        report += f"\n  📅 {s['timestamp']}\n"

    return report


# ═══════════════════════════════════════════════════════════
# /lessons — AI Analysis of Past Trades
# ═══════════════════════════════════════════════════════════


def generate_lessons() -> str:
    """Use LLM to analyze trade history and generate lessons."""
    recent = get_recent_signals(30)
    stats = get_signal_stats()

    if stats["total_trades"] < 3:
        return "📚 Need at least 3 completed trades to generate lessons."

    # Build context for LLM
    trades_summary = []
    for s in recent:
        trades_summary.append({
            "type": s["signal_type"],
            "entry": s["entry_price"],
            "sl": s["stop_loss"],
            "tp": s["take_profit"],
            "status": s["status"],
            "pnl": s.get("pnl", 0),
            "time": s["timestamp"],
        })

    prompt = f"""Analyze these XAU/USD trading signals and provide lessons:

Stats: {json.dumps(stats)}
Recent Trades: {json.dumps(trades_summary[:15])}

Provide:
1. WHY did winning trades succeed? (patterns)
2. WHY did losing trades fail? (patterns)
3. What patterns consistently fail?
4. Specific actionable recommendations

Be concise, data-driven, and specific to gold (XAU/USD) trading."""

    system = "You are an expert gold trading analyst. Analyze objectively."

    analysis = _call_llm(prompt, system)

    if analysis:
        # Parse into categories (best effort)
        save_lesson(
            analysis=analysis,
            win_patterns="See analysis above",
            loss_patterns="See analysis above",
            recommendations="See analysis above",
        )

        report = "📚 <b>LESSONS — AI Analysis</b>\n"
        report += "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        report += analysis
        return report

    return "⚠️ Could not generate lessons. LLM unavailable."


def get_lessons_report() -> str:
    """Get the most recent lesson."""
    lessons = get_lessons(1)
    if not lessons:
        return "📚 No lessons generated yet. Use /lessons after at least 3 trades."

    lesson = lessons[0]
    report = "📚 <b>LATEST LESSON</b>\n"
    report += f"📅 {lesson['created_at']}\n"
    report += "━━━━━━━━━━━━━━━━━━━━━━\n\n"
    report += lesson["analysis"]
    return report


# ═══════════════════════════════════════════════════════════
# /evolve — Adaptive Threshold Adjustment
# ═══════════════════════════════════════════════════════════


def run_evolution() -> str:
    """
    Analyze performance and suggest threshold adjustments.
    Guarded against overfitting: RSI buy [28-40], RSI sell [60-72].
    """
    stats = get_signal_stats()
    current = get_current_thresholds()
    history = get_threshold_history(5)

    if stats["total_trades"] < 5:
        return "🧬 Need at least 5 completed trades to evolve."

    # Check if too many adaptations already (max 1 per 50 trades)
    if len(history) > 0:
        total_evolutions = len(history)
        if stats["total_trades"] / max(total_evolutions, 1) < 50:
            return (
                f"🧬 Evolution paused — waiting for more data.\n"
                f"Current: BUY&lt;{current['rsi_buy']} SELL&gt;{current['rsi_sell']}\n"
                f"Evolutions: {total_evolutions} | Trades: {stats['total_trades']}\n"
                f"Next evolution after {total_evolutions * 50} trades."
            )

    prompt = f"""As a quant analyst, analyze this trading system's performance and suggest RSI threshold adjustments:

Current Thresholds: RSI_BUY < {current['rsi_buy']}, RSI_SELL > {current['rsi_sell']}
Performance: {json.dumps(stats)}

Rules:
- RSI_BUY must stay between 28-40
- RSI_SELL must stay between 60-72
- Only suggest change if winrate < 50% or profit_factor < 1.0
- Suggest specific numbers with reasoning

Respond in JSON: {{"rsi_buy": number, "rsi_sell": number, "reason": "explanation"}}"""

    system = "You are a quantitative trading analyst. Respond only with valid JSON."

    response = _call_llm(prompt, system)

    if response:
        try:
            # Try to parse JSON from response
            import re
            json_match = re.search(r'\{[^}]+\}', response)
            if json_match:
                suggestion = json.loads(json_match.group())
                new_buy = float(suggestion.get("rsi_buy", current["rsi_buy"]))
                new_sell = float(suggestion.get("rsi_sell", current["rsi_sell"]))
                reason = suggestion.get("reason", "AI suggested adjustment")

                # Only apply if actually different
                if new_buy != current["rsi_buy"] or new_sell != current["rsi_sell"]:
                    save_threshold(
                        new_buy, new_sell, reason,
                        perf_before=json.dumps(stats),
                    )

                    report = "🧬 <b>EVOLUTION — Threshold Updated</b>\n"
                    report += "━━━━━━━━━━━━━━━━━━━━━━\n\n"
                    report += f"📊 Before: BUY&lt;{current['rsi_buy']} SELL&gt;{current['rsi_sell']}\n"
                    report += f"📊 After:  BUY&lt;{new_buy} SELL&gt;{new_sell}\n\n"
                    report += f"📝 Reason: {reason}\n"
                    report += f"📈 Winrate: {stats['winrate']}%\n"
                    report += f"💰 Profit Factor: {stats['profit_factor']}"
                    return report

                return (
                    f"🧬 No changes needed.\n"
                    f"Current: BUY&lt;{current['rsi_buy']} SELL&gt;{current['rsi_sell']}\n"
                    f"Winrate: {stats['winrate']}% | PF: {stats['profit_factor']}"
                )

        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Failed to parse evolution response: {e}")

    return "⚠️ Evolution analysis unavailable. LLM error."


def get_evolve_status() -> str:
    """Get current evolution/threshold status."""
    current = get_current_thresholds()
    history = get_threshold_history(5)
    stats = get_signal_stats()

    report = "🧬 <b>EVOLUTION STATUS</b>\n"
    report += "━━━━━━━━━━━━━━━━━━━━━━\n\n"
    report += f"📊 Current Thresholds:\n"
    report += f"  RSI BUY: &lt; {current['rsi_buy']}\n"
    report += f"  RSI SELL: &gt; {current['rsi_sell']}\n"
    report += f"  Reason: {current.get('reason', 'Default')}\n\n"

    report += f"📈 Performance:\n"
    report += f"  Winrate: {stats['winrate']}%\n"
    report += f"  Profit Factor: {stats['profit_factor']}\n"
    report += f"  Total Trades: {stats['total_trades']}\n\n"

    if history:
        report += "📜 Evolution History:\n"
        for h in history[:3]:
            report += f"  • BUY&lt;{h['rsi_buy']} SELL&gt;{h['rsi_sell']} — {h.get('reason', 'N/A')}\n"
            report += f"    📅 {h['created_at']}\n"

    return report


def chat_with_ai(user_message: str) -> str:
    """Handle free-form chat with full real-time market context."""
    from data.fetcher import fetch_current_price
    from utils.database import get_open_signals
    from data.news_monitor import news_monitor
    from data.orderflow import orderflow_ws

    stats = get_signal_stats()
    recent = get_recent_signals(5)
    open_pos = get_open_signals()
    news_context = news_monitor.get_context_for_ai()
    flow_context = orderflow_ws.get_context_for_ai()

    # Try to get live price
    try:
        live_price = fetch_current_price()
        price_str = f"${live_price:.2f}" if live_price else "unavailable"
    except Exception:
        price_str = "unavailable"

    open_pos_summary = []
    for p in open_pos:
        open_pos_summary.append({
            "type": p["signal_type"],
            "entry": p["entry_price"],
            "sl": p["stop_loss"],
            "tp": p["take_profit"],
            "opened": p["timestamp"],
        })

    context = f"""Kamu adalah XAU MANIA — AI trading assistant untuk XAU/USD (Gold).

=== DATA REALTIME ===
Harga XAU/USD sekarang: {price_str}
Posisi terbuka: {len(open_pos)} posisi
{f"Detail posisi: {json.dumps(open_pos_summary)}" if open_pos_summary else ""}

=== ORDER FLOW (Binance XAUUSDT Perpetual) ===
{flow_context}

=== BERITA EKONOMI (FOREX FACTORY) ===
{news_context}

=== PERFORMA TRADING ===
Total trades selesai: {stats['total_trades']}
Wins: {stats['wins']} | Losses: {stats['losses']}
Winrate: {stats['winrate']}%
Total PnL: ${stats['total_pnl']}
Profit Factor: {stats['profit_factor']}
Max Drawdown: ${stats['max_drawdown']}

=== STRATEGI AKTIF ===
1. INTRADAY (H1): EMA21 Pullback + RSI + EMA200
   - BUY: Price > EMA200, RSI < 55, candle hijau menyentuh & bounce EMA21
   - SELL: Price < EMA200, RSI > 45, candle merah reject dari EMA21
   - SL: 3x ATR | TP: RR 1:1.5
   - Order Flow: Jika flow BEARISH, BUY di-block (dan sebaliknya)

2. SCALPING (M5): Momentum + EMA Ribbon
   - BUY: EMA5 > EMA9 > EMA21 (ribbon bull), candle hijau besar (2x avg body)
   - SELL: EMA5 < EMA9 < EMA21 (ribbon bear), candle merah besar (2x avg body)
   - SL: 2x ATR | TP: RR 1:2
   - Order Flow: Sama, flow dipakai sebagai confirmation filter

=== SINYAL TERAKHIR ===
{json.dumps([{'type': s['signal_type'], 'entry': s['entry_price'], 'status': s['status'], 'pnl': s.get('pnl', 0)} for s in recent[:3]])}

Jawab pertanyaan user dengan ramah dan informatif. Boleh menjawab pertanyaan di luar trading juga, apalagi tentang berita forex terbaru dan order flow."""

    response = _call_llm(user_message, context)
    return response or "⚠️ AI sedang tidak tersedia. Coba lagi nanti."

