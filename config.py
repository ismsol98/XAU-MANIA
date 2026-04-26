"""
XAU MANIA - Central Configuration
Strategy 1 (Intraday): EMA21 Pullback + RSI + EMA200 Trend (H1)
Strategy 2 (Scalping): Momentum + EMA Ribbon (M5)
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# ── Telegram ──────────────────────────────────────────────
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# ── WhatsApp (CallMeBot) ─────────────────────────────────
WHATSAPP_PHONE = os.getenv("WHATSAPP_PHONE", "")
WHATSAPP_API_KEY = os.getenv("WHATSAPP_API_KEY", "")

# ── OpenRouter LLM ────────────────────────────────────────
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_PRIMARY_MODEL = os.getenv(
    "OPENROUTER_PRIMARY_MODEL", "nvidia/nemotron-3-nano-30b-a3b:free"
)
OPENROUTER_FALLBACK_MODEL = os.getenv(
    "OPENROUTER_FALLBACK_MODEL", "inclusionai/ling-2.6-flash:free"
)

# ── Groq LLM (Fallback) ───────────────────────────────────
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
GROQ_URL = os.getenv("GROQ_URL", "https://api.groq.com/openai/v1/chat/completions")

# ── Signal Engine ─────────────────────────────────────────
SCAN_INTERVAL_SECONDS = int(os.getenv("SCAN_INTERVAL_SECONDS", "180"))  # 3 minutes

# ══════════════════════════════════════════════════════════
# STRATEGY 1: EMA21 Pullback + RSI + EMA200 Trend (H1)
# ══════════════════════════════════════════════════════════
EMA_FAST_PERIOD = 21    # Pullback support/resistance
EMA_SLOW_PERIOD = 200   # Major trend filter
RSI_PERIOD = 14
ATR_PERIOD = 14

RSI_BUY_MAX = 55.0     # Only BUY if RSI < 55
RSI_SELL_MIN = 45.0     # Only SELL if RSI > 45

SL_ATR_MULTIPLIER = 3.0     # SL = 3.0 x ATR
TP_RR_RATIO = 1.5           # TP = SL x 1.5 (RR 1:1.5)

STRATEGY_TIMEFRAME = "1h"   # H1 for intraday

# ══════════════════════════════════════════════════════════
# STRATEGY 2: Momentum + EMA Ribbon Scalp (M5)
# ══════════════════════════════════════════════════════════
SCALP_EMA5_PERIOD = 5
SCALP_EMA9_PERIOD = 9
SCALP_EMA21_PERIOD = 21
SCALP_ATR_PERIOD = 14
SCALP_BODY_LOOKBACK = 10    # Rolling window for avg body size
SCALP_BODY_MULTIPLIER = 2.0  # Candle body must be 2x avg = momentum

SCALP_SL_ATR_MULTIPLIER = 2.0   # SL = 2.0 x ATR (wider = noise-resistant)
SCALP_TP_RR_RATIO = 2.0         # TP = SL x 2.0 (RR 1:2)

SCALP_TIMEFRAME = "5min"        # M5 for scalping

# ── TradingView Symbols ──────────────────────────────────
XAU_SYMBOL = "XAUUSD"
XAU_EXCHANGE = "OANDA"

# ── Backtest ──────────────────────────────────────────────
BACKTEST_DAYS = int(os.getenv("BACKTEST_DAYS", "500"))

# ── Database ──────────────────────────────────────────────
DB_PATH = BASE_DIR / "xau_trading.db"

# ── Logging ───────────────────────────────────────────────
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

# ══════════════════════════════════════════════════════════
# ORDER FLOW (Binance XAUUSDT Perpetual WebSocket)
# ══════════════════════════════════════════════════════════
ORDERFLOW_ENABLED = os.getenv("ORDERFLOW_ENABLED", "true").lower() == "true"

# Flow must CONFIRM signal direction to pass filter
# If flow contradicts, signal is SKIPPED (fakeout protection)
# If flow is NEUTRAL (or WS disconnected), signal passes through (fallback)
FLOW_REQUIRE_CONFIRM = True    # Skip signal if flow contradicts
FLOW_MIN_CONFIDENCE = 0.3      # Minimum flow confidence to act on bias

# ══════════════════════════════════════════════════════════
# V5.0 ADVANCED FEATURES
# ══════════════════════════════════════════════════════════

# ── Binance Futures Execution ─────────────────────────────
BINANCE_API_KEY = os.getenv("BINANCE_API_KEY", "")
BINANCE_SECRET_KEY = os.getenv("BINANCE_SECRET_KEY", "")
BINANCE_TESTNET = os.getenv("BINANCE_TESTNET", "true").lower() == "true"
CRYPTO_SYMBOL = os.getenv("CRYPTO_SYMBOL", "XAUUSDT")
CRYPTO_LOT_SIZE = float(os.getenv("CRYPTO_LOT_SIZE", "0.01"))

# ── Dynamic Risk (Smart Exit & Breakeven) ─────────────────
ENABLE_DYNAMIC_RISK = True
BREAKEVEN_TRIGGER_RATIO = 0.5   # Move SL to Entry if price reaches 50% of TP distance
SMART_EXIT_CONFIDENCE = 0.7     # Close trade early if Order Flow reverses with 70% confidence

# ── Visual Chart Snapshot ─────────────────────────────────
ENABLE_CHART_SNAPSHOT = True

# ── Auto-Tuning (Self-Healing) ────────────────────────────
ENABLE_AUTO_TUNING = True
DYNAMIC_CONFIG_PATH = BASE_DIR / "dynamic_config.json"

