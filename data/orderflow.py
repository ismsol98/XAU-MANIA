"""
XAU MANIA - Order Flow Engine (Binance XAUUSDT Perpetual)
Connects to Binance WebSocket streams for real-time order flow data:
  1. aggTrade   → Volume Delta (buy vs sell pressure)
  2. depth20    → Order Book Imbalance (bid walls vs ask walls)
  3. forceOrder → Liquidation events

Exposes get_flow_state() for strategy confirmation.
"""

import asyncio
import json
import time
from collections import deque
from typing import Dict, Any, Optional
from utils.logger import setup_logger

logger = setup_logger("data.orderflow")

# ── Binance WebSocket URLs (Public, No API Key) ─────────────
BASE_WS = "wss://fstream.binance.com/ws"
SYMBOL = "xauusdt"

STREAM_AGG_TRADE = f"{SYMBOL}@aggTrade"
STREAM_DEPTH = f"{SYMBOL}@depth20@100ms"
STREAM_LIQUIDATION = f"!forceOrder@arr"

COMBINED_URL = f"{BASE_WS}/{STREAM_AGG_TRADE}/{STREAM_DEPTH}/{STREAM_LIQUIDATION}"


class OrderFlowEngine:
    """
    Maintains a real-time view of Binance XAUUSDT order flow.
    Designed to be run as an asyncio background task.
    """

    def __init__(self):
        self.connected = False
        self._running = False

        # ── Volume Delta (aggTrade) ──────────────────────
        # Store (timestamp_ms, qty, is_buyer_maker) tuples
        self._trades: deque = deque(maxlen=50000)

        # ── Order Book (depth20) ─────────────────────────
        self._bids: list = []  # [[price, qty], ...]
        self._asks: list = []

        # ── Liquidations (forceOrder) ────────────────────
        self._liquidations: deque = deque(maxlen=200)

        # ── Stats cache ─────────────────────────────────
        self._last_state: Dict[str, Any] = {}
        self._state_age = 0.0

    async def start(self):
        """Start WebSocket connection with auto-reconnect."""
        self._running = True
        logger.info("Order Flow Engine STARTING — Binance XAUUSDT Perpetual")

        while self._running:
            try:
                await self._connect()
            except Exception as e:
                logger.warning(f"OrderFlow WS disconnected: {e}")
                self.connected = False

            if self._running:
                logger.info("OrderFlow reconnecting in 5s...")
                await asyncio.sleep(5)

    async def stop(self):
        """Stop the engine."""
        self._running = False
        self.connected = False
        logger.info("Order Flow Engine STOPPED")

    async def _connect(self):
        """Connect to Binance combined stream."""
        try:
            import websockets
        except ImportError:
            logger.error("websockets package not installed. Run: pip install websockets")
            self._running = False
            return

        logger.info(f"Connecting to Binance WS: {SYMBOL}")

        async with websockets.connect(
            COMBINED_URL,
            ping_interval=20,
            ping_timeout=10,
            close_timeout=5,
        ) as ws:
            self.connected = True
            logger.info("✅ Order Flow WebSocket CONNECTED")

            async for raw_msg in ws:
                if not self._running:
                    break
                try:
                    data = json.loads(raw_msg)
                    self._process_message(data)
                except json.JSONDecodeError:
                    pass

    def _process_message(self, data: dict):
        """Route incoming WS message to the correct handler."""
        event_type = data.get("e")

        if event_type == "aggTrade":
            self._handle_agg_trade(data)
        elif event_type == "depthUpdate" or "bids" in data:
            self._handle_depth(data)
        elif event_type == "forceOrder":
            self._handle_liquidation(data)

    def _handle_agg_trade(self, data: dict):
        """Process aggregate trade — compute volume delta."""
        ts = data.get("T", int(time.time() * 1000))
        qty = float(data.get("q", 0))
        is_sell = data.get("m", False)  # m=True means buyer is maker → seller is aggressor

        self._trades.append((ts, qty, is_sell))

    def _handle_depth(self, data: dict):
        """Process order book depth snapshot."""
        if "b" in data:
            self._bids = data["b"]  # [[price_str, qty_str], ...]
        elif "bids" in data:
            self._bids = data["bids"]

        if "a" in data:
            self._asks = data["a"]
        elif "asks" in data:
            self._asks = data["asks"]

    def _handle_liquidation(self, data: dict):
        """Process forced liquidation order."""
        order = data.get("o", {})
        if order.get("s", "").upper() == "XAUUSDT":
            liq = {
                "time": order.get("T", int(time.time() * 1000)),
                "side": order.get("S", ""),         # BUY or SELL
                "price": float(order.get("p", 0)),
                "qty": float(order.get("q", 0)),
                "value": float(order.get("p", 0)) * float(order.get("q", 0)),
            }
            self._liquidations.append(liq)
            logger.debug(
                f"LIQUIDATION: {liq['side']} {liq['qty']:.4f} @ {liq['price']:.2f} "
                f"(${liq['value']:.0f})"
            )

    # ════════════════════════════════════════════════════════
    # PUBLIC API — Called by strategy engine
    # ════════════════════════════════════════════════════════

    def get_flow_state(self) -> Dict[str, Any]:
        """
        Returns the current order flow state for strategy confirmation.
        Cached for 2 seconds to avoid excessive computation.
        """
        now = time.time()
        if now - self._state_age < 2.0 and self._last_state:
            return self._last_state

        state = {
            "connected": self.connected,
            "delta_1m": self._calc_delta(60),
            "delta_5m": self._calc_delta(300),
            "delta_15m": self._calc_delta(900),
            "book_imbalance": self._calc_book_imbalance(),
            "bid_wall_total": self._calc_book_side_total("bid"),
            "ask_wall_total": self._calc_book_side_total("ask"),
            "recent_liquidations": self._get_recent_liquidations(300),
            "liq_buy_volume": 0.0,
            "liq_sell_volume": 0.0,
            "flow_bias": "NEUTRAL",
            "confidence": 0.0,
        }

        # Calculate liquidation volumes
        for liq in state["recent_liquidations"]:
            if liq["side"] == "BUY":
                state["liq_buy_volume"] += liq["value"]
            else:
                state["liq_sell_volume"] += liq["value"]

        # Compute overall flow bias
        state["flow_bias"], state["confidence"] = self._compute_bias(state)

        self._last_state = state
        self._state_age = now
        return state

    def _calc_delta(self, seconds: int) -> float:
        """Calculate net volume delta over the last N seconds."""
        if not self._trades:
            return 0.0

        cutoff = (time.time() - seconds) * 1000
        buy_vol = 0.0
        sell_vol = 0.0

        for ts, qty, is_sell in self._trades:
            if ts >= cutoff:
                if is_sell:
                    sell_vol += qty
                else:
                    buy_vol += qty

        return round(buy_vol - sell_vol, 4)

    def _calc_book_imbalance(self) -> float:
        """Ratio of bid volume to ask volume. >1 = buy walls dominant."""
        if not self._bids or not self._asks:
            return 1.0

        bid_vol = sum(float(b[1]) for b in self._bids[:10])
        ask_vol = sum(float(a[1]) for a in self._asks[:10])

        if ask_vol == 0:
            return 10.0
        return round(bid_vol / ask_vol, 2)

    def _calc_book_side_total(self, side: str) -> float:
        """Total volume on one side of the order book (top 10 levels)."""
        book = self._bids if side == "bid" else self._asks
        if not book:
            return 0.0
        return round(sum(float(b[1]) for b in book[:10]), 4)

    def _get_recent_liquidations(self, seconds: int) -> list:
        """Get liquidation events from the last N seconds."""
        cutoff = (time.time() - seconds) * 1000
        return [l for l in self._liquidations if l["time"] >= cutoff]

    def _compute_bias(self, state: dict) -> tuple:
        """
        Compute the overall order flow bias and confidence.
        Returns (bias_str, confidence_float).

        Scoring system:
          - Volume Delta 5m direction     → +/- 1 point
          - Book Imbalance direction      → +/- 1 point
          - Liquidation pressure          → +/- 1 point
        """
        if not self.connected:
            return "NEUTRAL", 0.0

        score = 0.0

        # 1. Volume Delta 5m
        d5 = state["delta_5m"]
        if d5 > 0:
            score += 1.0
        elif d5 < 0:
            score -= 1.0

        # 2. Book Imbalance
        bi = state["book_imbalance"]
        if bi > 1.3:
            score += 1.0
        elif bi < 0.7:
            score -= 1.0

        # 3. Liquidation pressure (shorts getting liquidated = bullish)
        liq_buy = state["liq_buy_volume"]   # Shorts liquidated → forced buy
        liq_sell = state["liq_sell_volume"]  # Longs liquidated → forced sell
        if liq_buy > liq_sell * 1.5 and liq_buy > 0:
            score += 1.0
        elif liq_sell > liq_buy * 1.5 and liq_sell > 0:
            score -= 1.0

        # Convert score to bias
        confidence = min(abs(score) / 3.0, 1.0)

        if score >= 1.5:
            return "BULLISH", round(confidence, 2)
        elif score <= -1.5:
            return "BEARISH", round(confidence, 2)
        else:
            return "NEUTRAL", round(confidence, 2)

    def get_context_for_ai(self) -> str:
        """Returns order flow summary for AI chat context."""
        state = self.get_flow_state()

        if not state["connected"]:
            return "Order Flow: WebSocket disconnected."

        lines = [
            f"Order Flow (Binance XAUUSDT Perpetual):",
            f"  Volume Delta 1m: {state['delta_1m']:+.4f}",
            f"  Volume Delta 5m: {state['delta_5m']:+.4f}",
            f"  Volume Delta 15m: {state['delta_15m']:+.4f}",
            f"  Book Imbalance: {state['book_imbalance']:.2f} "
            f"({'Buy walls dominant' if state['book_imbalance'] > 1.2 else 'Sell walls dominant' if state['book_imbalance'] < 0.8 else 'Balanced'})",
            f"  Bid Wall Total: {state['bid_wall_total']:.4f}",
            f"  Ask Wall Total: {state['ask_wall_total']:.4f}",
            f"  Recent Liquidations: {len(state['recent_liquidations'])} events",
            f"  Liq Buy Vol (Short Squeeze): ${state['liq_buy_volume']:.0f}",
            f"  Liq Sell Vol (Long Flush): ${state['liq_sell_volume']:.0f}",
            f"  Flow Bias: {state['flow_bias']} (confidence: {state['confidence']:.0%})",
        ]
        return "\n".join(lines)


# Global instance
orderflow_ws = OrderFlowEngine()
