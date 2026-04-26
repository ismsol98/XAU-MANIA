"""
XAU MANIA - Binance Futures Execution Engine
Uses CCXT to execute trades on Binance Futures (Testnet or Real).
"""

import ccxt.async_support as ccxt
import asyncio
from config import BINANCE_API_KEY, BINANCE_SECRET_KEY, BINANCE_TESTNET, CRYPTO_SYMBOL, CRYPTO_LOT_SIZE
from utils.logger import setup_logger

logger = setup_logger("execution.binance")

class BinanceEngine:
    def __init__(self):
        self.exchange = None
        self.is_connected = False

    async def connect(self) -> bool:
        """Connect to Binance Futures."""
        if not BINANCE_API_KEY or not BINANCE_SECRET_KEY:
            logger.warning("Binance credentials not found. Auto-execution disabled (Paper Trading only).")
            return False

        try:
            logger.info(f"Initializing Binance Futures connection (Testnet: {BINANCE_TESTNET})...")
            self.exchange = ccxt.binance({
                'apiKey': BINANCE_API_KEY,
                'secret': BINANCE_SECRET_KEY,
                'enableRateLimit': True,
                'options': {
                    'defaultType': 'future',
                    'disableFuturesSandboxWarning': True
                }
            })
            
            if BINANCE_TESTNET:
                # Use the classic reliable testnet.binancefuture.com
                self.exchange.set_sandbox_mode(True)
                
            # Test connection
            await self.exchange.fetch_balance()
            
            # Setup leverage to 100x for Gold (optional, binance might require manual setup)
            try:
                await self.exchange.set_leverage(50, CRYPTO_SYMBOL)
            except Exception as e:
                logger.debug(f"Could not set leverage (maybe already set): {e}")

            self.is_connected = True
            logger.info("✅ Binance Futures CONNECTED successfully!")
            return True
            
        except ImportError:
            logger.error("ccxt not installed. Auto-execution disabled.")
            return False
        except Exception as e:
            logger.error(f"Failed to connect to Binance: {e}")
            return False

    async def execute_signal(self, signal: dict) -> str:
        """
        Execute a market order on Binance with SL/TP.
        Returns the Order ID if successful, else an empty string.
        """
        if not self.is_connected or not self.exchange:
            logger.debug("Binance not connected, skipping execution (Paper Trading).")
            return ""

        sig_type = signal["type"].upper()
        sl = float(signal["stop_loss"])
        tp = float(signal["take_profit"])
        side = 'buy' if sig_type == "BUY" else 'sell'

        try:
            logger.info(f"Binance Executing {sig_type} {CRYPTO_LOT_SIZE} on {CRYPTO_SYMBOL}")
            
            # 1. Open Position
            order = await self.exchange.create_order(
                symbol=CRYPTO_SYMBOL,
                type='market',
                side=side,
                amount=CRYPTO_LOT_SIZE
            )
            order_id = str(order['id'])
            logger.info(f"✅ Binance Order Filled: {order_id}")
            
            # 2. Set Stop Loss & Take Profit (Binance uses separate orders for TP/SL on open positions)
            opposite_side = 'sell' if side == 'buy' else 'buy'
            
            try:
                # Stop Loss
                await self.exchange.create_order(
                    symbol=CRYPTO_SYMBOL,
                    type='stop_market',
                    side=opposite_side,
                    amount=CRYPTO_LOT_SIZE,
                    params={'stopPrice': sl, 'reduceOnly': True}
                )
                
                # Take Profit
                await self.exchange.create_order(
                    symbol=CRYPTO_SYMBOL,
                    type='take_profit_market',
                    side=opposite_side,
                    amount=CRYPTO_LOT_SIZE,
                    params={'stopPrice': tp, 'reduceOnly': True}
                )
                logger.info(f"✅ Binance SL/TP Set (SL: {sl}, TP: {tp})")
            except Exception as e:
                logger.error(f"Failed to set Binance SL/TP: {e}")

            return order_id
            
        except Exception as e:
            logger.error(f"Binance Execution Error: {e}")
            return ""

    async def close_position(self, order_id: str = None) -> bool:
        """Close an open position."""
        if not self.is_connected or not self.exchange:
            return False

        try:
            logger.info(f"Binance Closing position for {CRYPTO_SYMBOL}...")
            
            # Get current position
            positions = await self.exchange.fetch_positions([CRYPTO_SYMBOL])
            for pos in positions:
                if pos['symbol'] == CRYPTO_SYMBOL and float(pos['contracts']) > 0:
                    amount = float(pos['contracts'])
                    side = 'sell' if pos['side'] == 'long' else 'buy'
                    
                    # Close position
                    await self.exchange.create_order(
                        symbol=CRYPTO_SYMBOL,
                        type='market',
                        side=side,
                        amount=amount,
                        params={'reduceOnly': True}
                    )
                    
                    # Cancel existing SL/TP open orders
                    try:
                        await self.exchange.cancel_all_orders(CRYPTO_SYMBOL)
                    except Exception:
                        pass
                        
                    logger.info(f"✅ Binance Position Closed!")
                    return True
            return False
        except Exception as e:
            logger.error(f"Binance Close Position Error: {e}")
            return False

    async def update_sl(self, order_id: str, new_sl: float) -> bool:
        """Update the Stop Loss of an open position."""
        if not self.is_connected or not self.exchange:
            return False

        try:
            logger.info(f"Binance Modifying SL for {CRYPTO_SYMBOL} to {new_sl}...")
            
            # Cancel old orders first
            await self.exchange.cancel_all_orders(CRYPTO_SYMBOL)
            
            # Get current position to know side
            positions = await self.exchange.fetch_positions([CRYPTO_SYMBOL])
            for pos in positions:
                if pos['symbol'] == CRYPTO_SYMBOL and float(pos['contracts']) > 0:
                    amount = float(pos['contracts'])
                    opposite_side = 'sell' if pos['side'] == 'long' else 'buy'
                    
                    # Set new SL
                    await self.exchange.create_order(
                        symbol=CRYPTO_SYMBOL,
                        type='stop_market',
                        side=opposite_side,
                        amount=amount,
                        params={'stopPrice': new_sl, 'reduceOnly': True}
                    )
                    logger.info(f"✅ Binance SL Updated to {new_sl}")
                    return True
            return False
        except Exception as e:
            logger.error(f"Binance Modify SL Error: {e}")
            return False

    async def stop(self):
        if self.exchange:
            await self.exchange.close()


# Global singleton
binance_engine = BinanceEngine()
