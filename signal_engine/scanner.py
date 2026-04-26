"""
XAU MANIA - Signal Scanner
Runs TWO strategies in parallel:
  1. Intraday (H1): EMA21 Pullback + RSI + EMA200
  2. Scalping (M5): Momentum + EMA Ribbon

Features:
  - Logs every signal to DB (position tracking)
  - Monitors open positions for TP/SL hits in real-time
  - Updates WIN/LOSS automatically
"""

import asyncio
from datetime import datetime
from config import SCAN_INTERVAL_SECONDS
from data.fetcher import fetch_strategy_data, fetch_scalp_data, fetch_current_price
from strategy.engine import evaluate_market, evaluate_scalp
from notification.telegram_notif import send_signal, send_telegram_message
from utils.database import (
    log_signal,
    get_open_signals,
    update_signal_result,
    update_signal_order_id,
)
from utils.logger import setup_logger
from execution.binance_engine import binance_engine
from strategy.risk_manager import evaluate_open_positions
from ai_learning.evolution import run_weekly_tuning

logger = setup_logger("signal_engine.scanner")


class SignalScanner:
    """Background scanner that checks for trading signals every N seconds."""

    def __init__(self):
        self.scan_count = 0
        self.signals_sent = 0
        self.last_intraday_signal = None  # Duplicate guard for H1
        self.last_scalp_signal = None     # Duplicate guard for M5
        self.last_tuning_time = datetime.now()

    async def start(self):
        """Start the scanner loop."""
        logger.info("═" * 50)
        logger.info("   XAU MANIA — Signal Scanner STARTED")
        logger.info("   Strategy 1: EMA21 Pullback (H1 Intraday)")
        logger.info("   Strategy 2: Momentum + EMA Ribbon (M5 Scalp)")
        logger.info(f"   Scan interval: {SCAN_INTERVAL_SECONDS}s")
        logger.info("═" * 50)

        while True:
            try:
                await self._scan_once()
            except Exception as e:
                logger.error(f"Scanner error: {e}")

            await asyncio.sleep(SCAN_INTERVAL_SECONDS)

    async def _scan_once(self):
        """Execute one scan cycle — both strategies + TP/SL monitor."""
        self.scan_count += 1
        logger.debug(f"── Scan #{self.scan_count} ──")
        
        # ═══ AUTO-TUNING (Once per day) ═══
        now = datetime.now()
        if (now - self.last_tuning_time).total_seconds() >= 86400:
            try:
                run_weekly_tuning()
            except Exception as e:
                logger.error(f"Auto-Tuning error: {e}")
            self.last_tuning_time = now

        # ═══ GET ORDER FLOW STATE ═══
        from data.orderflow import orderflow_ws
        from config import ORDERFLOW_ENABLED
        flow_state = None
        if ORDERFLOW_ENABLED:
            flow_state = orderflow_ws.get_flow_state()
            if flow_state.get("connected"):
                logger.debug(
                    f"Flow: {flow_state['flow_bias']} "
                    f"(conf={flow_state['confidence']:.0%}) "
                    f"δ5m={flow_state['delta_5m']:+.4f} "
                    f"book={flow_state['book_imbalance']:.2f}"
                )

        # ═══ MONITOR OPEN POSITIONS FIRST ═══
        await self._monitor_open_positions()
        
        # ═══ DYNAMIC RISK & SMART EXIT ═══
        try:
            current_price = fetch_current_price()
            if current_price:
                await evaluate_open_positions(current_price, flow_state)
        except Exception as e:
            logger.error(f"Risk Manager Error: {e}")

        # ═══ STRATEGY 1: Intraday H1 ═══
        try:
            df_h1 = fetch_strategy_data()
            if df_h1 is not None and len(df_h1) >= 210:
                signal = evaluate_market(df_h1, flow_state)
                if signal is not None:
                    signal["strategy"] = "INTRADAY"
                    if signal["type"] != self.last_intraday_signal:
                        success = await send_signal(signal, df_h1)
                        if success:
                            # 1. Log to DB
                            sig_id = log_signal(signal)
                            
                            # 2. Execute on Binance
                            order_id = await binance_engine.execute_signal(signal)
                            if order_id:
                                update_signal_order_id(sig_id, order_id)
                                
                            self.signals_sent += 1
                            self.last_intraday_signal = signal["type"]
                            logger.info(
                                f"[INTRADAY] Signal #{self.signals_sent}: "
                                f"{signal['type']} @ {signal['entry_price']}"
                            )
                    else:
                        logger.debug(f"[INTRADAY] Duplicate {signal['type']}, skip")
        except Exception as e:
            logger.error(f"[INTRADAY] Error: {e}")

        # ═══ STRATEGY 2: Scalping M5 ═══
        try:
            df_m5 = fetch_scalp_data()
            if df_m5 is not None and len(df_m5) >= 30:
                signal = evaluate_scalp(df_m5, flow_state)
                if signal is not None:
                    if signal["type"] != self.last_scalp_signal:
                        success = await send_signal(signal, df_m5)
                        if success:
                            # 1. Log to DB
                            sig_id = log_signal(signal)
                            
                            # 2. Execute on Binance
                            order_id = await binance_engine.execute_signal(signal)
                            if order_id:
                                update_signal_order_id(sig_id, order_id)
                                
                            self.signals_sent += 1
                            self.last_scalp_signal = signal["type"]
                            logger.info(
                                f"[SCALP] Signal #{self.signals_sent}: "
                                f"{signal['type']} @ {signal['entry_price']}"
                            )
                    else:
                        logger.debug(f"[SCALP] Duplicate {signal['type']}, skip")
        except Exception as e:
            logger.error(f"[SCALP] Error: {e}")

    async def _monitor_open_positions(self):
        """
        Check all open positions against current price.
        Auto-closes with WIN if price hits TP, LOSS if price hits SL.
        """
        try:
            open_sigs = get_open_signals()
            if not open_sigs:
                return

            price = fetch_current_price()
            if price is None:
                return

            for pos in open_sigs:
                sig_id = pos["id"]
                sig_type = pos["signal_type"]
                tp = float(pos["take_profit"])
                sl = float(pos["stop_loss"])
                entry = float(pos["entry_price"])

                hit_tp = False
                hit_sl = False

                if sig_type == "BUY":
                    if price >= tp:
                        hit_tp = True
                    elif price <= sl:
                        hit_sl = True
                else:  # SELL
                    if price <= tp:
                        hit_tp = True
                    elif price >= sl:
                        hit_sl = True

                if hit_tp:
                    pnl = abs(tp - entry)
                    update_signal_result(sig_id, price, "WIN", pnl)
                    logger.info(f"Position #{sig_id} HIT TP — WIN +{pnl:.2f}")
                    await send_telegram_message(
                        f"✅ <b>TAKE PROFIT HIT!</b>\n"
                        f"━━━━━━━━━━━━━━━━━━━━━━\n"
                        f"📊 {sig_type} #{sig_id}\n"
                        f"💰 Entry: <code>{entry}</code>\n"
                        f"🎯 TP Hit: <code>{price:.2f}</code>\n"
                        f"💵 PnL: <b>+{pnl:.2f}</b>\n"
                        f"🏆 Result: <b>WIN</b>\n"
                        f"🤖 <i>XAU MANIA Agent v3.0</i>"
                    )
                elif hit_sl:
                    pnl = -abs(entry - sl)
                    update_signal_result(sig_id, price, "LOSS", pnl)
                    logger.info(f"Position #{sig_id} HIT SL — LOSS {pnl:.2f}")
                    await send_telegram_message(
                        f"❌ <b>STOP LOSS HIT</b>\n"
                        f"━━━━━━━━━━━━━━━━━━━━━━\n"
                        f"📊 {sig_type} #{sig_id}\n"
                        f"💰 Entry: <code>{entry}</code>\n"
                        f"🛡️ SL Hit: <code>{price:.2f}</code>\n"
                        f"💵 PnL: <b>{pnl:.2f}</b>\n"
                        f"📉 Result: <b>LOSS</b>\n"
                        f"🤖 <i>XAU MANIA Agent v3.0</i>"
                    )

        except Exception as e:
            logger.error(f"[MONITOR] Error monitoring positions: {e}")
