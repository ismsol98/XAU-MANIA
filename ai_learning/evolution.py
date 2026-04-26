"""
XAU MANIA - Auto-Tuning & Evolution
Evaluates recent trades and dynamically adjusts configuration multipliers.
"""

import os
import json
from config import BASE_DIR, ENABLE_AUTO_TUNING
from utils.database import get_recent_signals, get_signal_stats
from utils.logger import setup_logger
from notification.telegram_notif import send_telegram_message

logger = setup_logger("ai_learning.evolution")

CONFIG_FILE = BASE_DIR / "dynamic_config.json"

# Default dynamic params
default_params = {
    "sl_atr_multiplier": 3.0,
    "tp_rr_ratio": 1.5,
    "scalp_sl_atr_multiplier": 2.0,
    "scalp_tp_rr_ratio": 2.0
}


def load_dynamic_params() -> dict:
    """Load dynamic params or create default if not exists."""
    if not ENABLE_AUTO_TUNING:
        return default_params
        
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
            
    # Save default
    with open(CONFIG_FILE, "w") as f:
        json.dump(default_params, f, indent=4)
    return default_params


def save_dynamic_params(params: dict):
    with open(CONFIG_FILE, "w") as f:
        json.dump(params, f, indent=4)


def run_weekly_tuning():
    """
    Evaluates the last 50 closed trades.
    If winrate is very poor, it increases the SL multiplier slightly to avoid noise.
    If winrate is extremely high, it increases the TP ratio slightly to maximize profit.
    """
    if not ENABLE_AUTO_TUNING:
        return

    logger.info("Starting Auto-Tuning cycle...")
    
    # Get last 50 closed trades
    recent_closed = [s for s in get_recent_signals(100) if s["status"] != "OPEN"][:50]
    
    if len(recent_closed) < 20:
        logger.info("Not enough trades for tuning (< 20). Skipping.")
        return

    wins = sum(1 for s in recent_closed if s["status"] == "WIN")
    losses = len(recent_closed) - wins
    winrate = wins / len(recent_closed)
    
    params = load_dynamic_params()
    updated = False
    reasons = []

    # Simple Reinforcement Rule
    if winrate < 0.40:
        # Too many losses. Widen the stop loss to avoid noise.
        params["sl_atr_multiplier"] = min(5.0, params["sl_atr_multiplier"] + 0.5)
        params["scalp_sl_atr_multiplier"] = min(4.0, params["scalp_sl_atr_multiplier"] + 0.3)
        updated = True
        reasons.append("Winrate rendah (<40%). Memperlebar SL untuk menghindari Market Noise.")
    elif winrate > 0.65:
        # High winrate. Increase TP to squeeze more profit.
        params["tp_rr_ratio"] = min(3.0, params["tp_rr_ratio"] + 0.2)
        params["scalp_tp_rr_ratio"] = min(3.5, params["scalp_tp_rr_ratio"] + 0.5)
        updated = True
        reasons.append("Winrate sangat tinggi (>65%). Memperlebar TP untuk memaksimalkan Risk/Reward.")

    if updated:
        save_dynamic_params(params)
        
        msg = (
            f"🧬 <b>AI SELF-HEALING TRIGGERED</b>\n\n"
            f"Berdasarkan {len(recent_closed)} trade terakhir (Winrate: {winrate:.0%}), "
            f"XAU MANIA telah mengubah parameternya secara mandiri:\n\n"
        )
        for r in reasons:
            msg += f"👉 <i>{r}</i>\n"
            
        msg += (
            f"\n<b>New Params:</b>\n"
            f"H1 SL ATR: {params['sl_atr_multiplier']}\n"
            f"H1 TP RR: {params['tp_rr_ratio']}\n"
            f"M5 SL ATR: {params['scalp_sl_atr_multiplier']}\n"
            f"M5 TP RR: {params['scalp_tp_rr_ratio']}"
        )
        send_telegram_message(msg)
        logger.info("Auto-Tuning complete. Parameters updated.")
    else:
        logger.info("Auto-Tuning complete. No changes needed.")
