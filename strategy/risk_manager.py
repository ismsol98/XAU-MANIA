"""
XAU MANIA - Risk Manager
Handles Dynamic Risk (Auto-Breakeven) and Smart Exits (Order Flow Reversals).
"""

import asyncio
from config import ENABLE_DYNAMIC_RISK, BREAKEVEN_TRIGGER_RATIO, SMART_EXIT_CONFIDENCE
from utils.database import get_open_signals, update_signal_sl, update_signal_result
from utils.logger import setup_logger
from execution.binance_engine import binance_engine
from notification.telegram_notif import send_telegram_message

logger = setup_logger("strategy.risk_manager")


async def evaluate_open_positions(current_price: float, flow_state: dict):
    """
    Evaluates all open positions for Breakeven or Smart Exit.
    Should be called periodically by the main scanner.
    """
    if not ENABLE_DYNAMIC_RISK:
        return

    open_pos = get_open_signals()
    if not open_pos:
        return

    for pos in open_pos:
        pos_id = pos["id"]
        sig_type = pos["signal_type"]
        entry = float(pos["entry_price"])
        sl = float(pos["stop_loss"])
        tp = float(pos["take_profit"])
        order_id = pos.get("order_id", "")
        
        # 1. AUTO-BREAKEVEN CHECK
        # Calculate distance to TP
        total_dist = abs(tp - entry)
        current_dist = abs(current_price - entry)
        
        # Check if price moved in our favor
        is_in_profit = (sig_type == "BUY" and current_price > entry) or (sig_type == "SELL" and current_price < entry)
        
        if is_in_profit and total_dist > 0:
            progress = current_dist / total_dist
            
            # If we reached X% of TP and SL is not already at entry
            if progress >= BREAKEVEN_TRIGGER_RATIO:
                # Check if SL is already at or better than entry
                sl_updated = False
                if sig_type == "BUY" and sl < entry:
                    sl_updated = True
                elif sig_type == "SELL" and sl > entry:
                    sl_updated = True
                    
                if sl_updated:
                    logger.info(f"Position #{pos_id} hit {progress:.0%} to TP. Moving SL to Breakeven ({entry}).")
                    
                    # Update Binance
                    if order_id:
                        await binance_engine.update_sl(order_id, entry)
                        
                    # Update DB
                    update_signal_sl(pos_id, entry)
                    
                    # Notify
                    send_telegram_message(
                        f"🛡️ <b>AUTO-BREAKEVEN</b>\n"
                        f"Posisi #{pos_id} {sig_type} sudah profit {progress:.0%} menuju TP.\n"
                        f"Stop Loss dinaikkan ke titik Entry (<b>{entry}</b>).\n"
                        f"<i>Risk: $0 (Free Ride)</i>"
                    )

        # 2. SMART EXIT (ORDER FLOW REVERSAL)
        if flow_state and flow_state.get("connected"):
            flow_bias = flow_state.get("flow_bias", "NEUTRAL")
            flow_conf = flow_state.get("confidence", 0)
            
            if flow_conf >= SMART_EXIT_CONFIDENCE:
                should_close = False
                
                # If BUY and flow strongly BEARISH
                if sig_type == "BUY" and flow_bias == "BEARISH":
                    should_close = True
                # If SELL and flow strongly BULLISH
                elif sig_type == "SELL" and flow_bias == "BULLISH":
                    should_close = True
                    
                if should_close:
                    logger.warning(f"SMART EXIT triggered for #{pos_id}. Flow reversed against us.")
                    
                    # Close Binance
                    if order_id:
                        await binance_engine.close_position(order_id)
                        
                    # Calculate PnL
                    pnl = 0
                    if sig_type == "BUY":
                        pnl = current_price - entry
                    else:
                        pnl = entry - current_price
                        
                    status = "WIN" if pnl > 0 else "LOSS"
                    update_signal_result(pos_id, current_price, status, pnl)
                    
                    pnl_str = f"+${pnl:.2f}" if pnl > 0 else f"-${abs(pnl):.2f}"
                    emoji = "✅" if pnl > 0 else "❌"
                    
                    send_telegram_message(
                        f"🚨 <b>SMART EXIT (Flow Reversal)</b>\n"
                        f"Posisi #{pos_id} {sig_type} ditutup otomatis!\n"
                        f"Alasan: <i>Smart Money berbalik arah secara masif! ({flow_bias} {flow_conf:.0%})</i>\n"
                        f"Entry: {entry}\n"
                        f"Exit: {current_price}\n"
                        f"PnL: <b>{emoji} {pnl_str}</b>"
                    )
