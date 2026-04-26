"""
XAU MANIA - Database Operations
SQLite database for signals, memory, lessons, and adaptive thresholds.
"""

import sqlite3
import json
from datetime import datetime
from typing import Dict, List, Any, Optional
from config import DB_PATH
from utils.logger import setup_logger

logger = setup_logger("database")

# ═══════════════════════════════════════════════════════════
# Schema Initialization
# ═══════════════════════════════════════════════════════════


def init_db():
    """Initialize all database tables."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Signals / trades history
    c.execute("""
        CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            signal_type TEXT NOT NULL,
            strategy TEXT DEFAULT 'INTRADAY',
            entry_price REAL NOT NULL,
            stop_loss REAL NOT NULL,
            take_profit REAL NOT NULL,
            reason TEXT,
            indicator_snapshot TEXT,
            status TEXT DEFAULT 'OPEN',
            exit_price REAL,
            pnl REAL,
            order_id TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)

    # Migrate: add strategy and order_id columns if not exists
    try:
        c.execute("ALTER TABLE signals ADD COLUMN strategy TEXT DEFAULT 'INTRADAY'")
    except Exception:
        pass
    try:
        c.execute("ALTER TABLE signals ADD COLUMN order_id TEXT")
    except Exception:
        pass

    # Memory — stores market patterns before each signal
    c.execute("""
        CREATE TABLE IF NOT EXISTS memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            signal_id INTEGER,
            pattern_data TEXT,
            market_context TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (signal_id) REFERENCES signals(id)
        )
    """)

    # Lessons — AI analysis of past trades
    c.execute("""
        CREATE TABLE IF NOT EXISTS lessons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            analysis TEXT,
            win_patterns TEXT,
            loss_patterns TEXT,
            recommendations TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)

    # Adaptive thresholds — evolve RSI parameters
    c.execute("""
        CREATE TABLE IF NOT EXISTS thresholds (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rsi_buy REAL NOT NULL DEFAULT 35.0,
            rsi_sell REAL NOT NULL DEFAULT 65.0,
            reason TEXT,
            performance_before TEXT,
            performance_after TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)

    conn.commit()
    conn.close()
    logger.info("Database initialized successfully")


# ═══════════════════════════════════════════════════════════
# Signal Operations
# ═══════════════════════════════════════════════════════════


def log_signal(signal: Dict[str, Any]) -> int:
    """Insert a new trading signal and return its ID."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    strategy = signal.get("strategy", "INTRADAY")
    c.execute(
        """INSERT INTO signals 
           (timestamp, signal_type, strategy, entry_price, stop_loss, take_profit, reason, indicator_snapshot, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'OPEN')""",
        (
            signal["timestamp"],
            signal["type"],
            strategy,
            signal["entry_price"],
            signal["stop_loss"],
            signal["take_profit"],
            signal.get("reason", ""),
            json.dumps(signal.get("indicators", {})),
        ),
    )
    signal_id = c.lastrowid
    conn.commit()
    conn.close()
    logger.info(f"Signal #{signal_id} logged: [{strategy}] {signal['type']} @ {signal['entry_price']}")
    return signal_id


def update_signal_order_id(signal_id: int, order_id: str):
    """Update a signal with its MT5 order ID."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE signals SET order_id = ? WHERE id = ?", (order_id, signal_id))
    conn.commit()
    conn.close()


def update_signal_sl(signal_id: int, new_sl: float):
    """Update the Stop Loss of an open signal (for Breakeven)."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE signals SET stop_loss = ? WHERE id = ?", (new_sl, signal_id))
    conn.commit()
    conn.close()


def update_signal_result(signal_id: int, exit_price: float, status: str, pnl: float):
    """Update a signal with its result (WIN/LOSS)."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "UPDATE signals SET exit_price = ?, status = ?, pnl = ? WHERE id = ?",
        (exit_price, status, pnl, signal_id),
    )
    conn.commit()
    conn.close()
    logger.info(f"Signal #{signal_id} updated: {status} PnL={pnl}")


def get_open_signals() -> List[Dict]:
    """Retrieve all currently open signals."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM signals WHERE status = 'OPEN' ORDER BY timestamp DESC")
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


def get_recent_signals(limit: int = 20) -> List[Dict]:
    """Get the most recent signals."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM signals ORDER BY timestamp DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


def get_signal_stats() -> Dict[str, Any]:
    """Calculate overall trading statistics."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("SELECT COUNT(*) FROM signals WHERE status != 'OPEN'")
    total = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM signals WHERE status = 'WIN'")
    wins = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM signals WHERE status = 'LOSS'")
    losses = c.fetchone()[0]

    c.execute("SELECT COALESCE(SUM(pnl), 0) FROM signals WHERE status != 'OPEN'")
    total_pnl = c.fetchone()[0]

    c.execute("SELECT COALESCE(MIN(pnl), 0) FROM signals WHERE status != 'OPEN'")
    max_loss = c.fetchone()[0]

    # Gross profit / gross loss for profit factor
    c.execute("SELECT COALESCE(SUM(pnl), 0) FROM signals WHERE pnl > 0")
    gross_profit = c.fetchone()[0]

    c.execute("SELECT COALESCE(SUM(ABS(pnl)), 1) FROM signals WHERE pnl < 0")
    gross_loss = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM signals WHERE status = 'OPEN'")
    open_count = c.fetchone()[0]

    conn.close()

    winrate = (wins / total * 100) if total > 0 else 0
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0

    return {
        "total_trades": total,
        "wins": wins,
        "losses": losses,
        "winrate": round(winrate, 2),
        "total_pnl": round(total_pnl, 2),
        "max_drawdown": round(max_loss, 2),
        "profit_factor": round(profit_factor, 2),
        "open_positions": open_count,
    }


# ═══════════════════════════════════════════════════════════
# Memory Operations
# ═══════════════════════════════════════════════════════════


def save_memory(signal_id: int, pattern_data: Dict, market_context: str):
    """Save market pattern before a signal."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "INSERT INTO memory (signal_id, pattern_data, market_context) VALUES (?, ?, ?)",
        (signal_id, json.dumps(pattern_data), market_context),
    )
    conn.commit()
    conn.close()


def get_memories(limit: int = 20) -> List[Dict]:
    """Get recent memory entries."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("""
        SELECT m.*, s.signal_type, s.status, s.pnl 
        FROM memory m 
        LEFT JOIN signals s ON m.signal_id = s.id 
        ORDER BY m.created_at DESC 
        LIMIT ?
    """, (limit,))
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


# ═══════════════════════════════════════════════════════════
# Lessons Operations
# ═══════════════════════════════════════════════════════════


def save_lesson(analysis: str, win_patterns: str, loss_patterns: str, recommendations: str):
    """Save an AI-generated lesson."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "INSERT INTO lessons (analysis, win_patterns, loss_patterns, recommendations) VALUES (?, ?, ?, ?)",
        (analysis, win_patterns, loss_patterns, recommendations),
    )
    conn.commit()
    conn.close()
    logger.info("New lesson saved")


def get_lessons(limit: int = 5) -> List[Dict]:
    """Get recent lessons."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM lessons ORDER BY created_at DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


# ═══════════════════════════════════════════════════════════
# Threshold / Evolve Operations
# ═══════════════════════════════════════════════════════════


def get_current_thresholds() -> Dict[str, float]:
    """Get the latest adaptive RSI thresholds."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT rsi_buy, rsi_sell, reason FROM thresholds ORDER BY created_at DESC LIMIT 1")
    row = c.fetchone()
    conn.close()

    if row:
        return {"rsi_buy": row[0], "rsi_sell": row[1], "reason": row[2]}
    # Return defaults from config (EMA21 Pullback strategy thresholds)
    from config import RSI_BUY_MAX, RSI_SELL_MIN
    return {"rsi_buy": RSI_BUY_MAX, "rsi_sell": RSI_SELL_MIN, "reason": "Default"}


def save_threshold(rsi_buy: float, rsi_sell: float, reason: str, perf_before: str = ""):
    """Save a new threshold adaptation. Enforces overfitting guard."""
    # Overfitting guard: RSI buy must stay in [28, 40], RSI sell in [60, 72]
    rsi_buy = max(28.0, min(40.0, rsi_buy))
    rsi_sell = max(60.0, min(72.0, rsi_sell))

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "INSERT INTO thresholds (rsi_buy, rsi_sell, reason, performance_before) VALUES (?, ?, ?, ?)",
        (rsi_buy, rsi_sell, reason, perf_before),
    )
    conn.commit()
    conn.close()
    logger.info(f"Thresholds updated: BUY<{rsi_buy}, SELL>{rsi_sell} | Reason: {reason}")


def get_threshold_history(limit: int = 10) -> List[Dict]:
    """Get threshold evolution history."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM thresholds ORDER BY created_at DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows
