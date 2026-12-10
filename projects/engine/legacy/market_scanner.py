import ccxt
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
from typing import Dict, List, Tuple
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MarketScanner:
    """Live Market Data Scanner via Binance"""

    def __init__(self):
        self.exchange = ccxt.binance({
            'enableRateLimit': True,
            'rateLimit': 1000
        })
        self.cache = {}

    def get_crypto_pairs(self, limit=50) -> List[str]:
        """Get top crypto pairs by volume"""
        try:
            # Top trading pairs on Binance
            pairs = [
                'BTC/USDT', 'ETH/USDT', 'BNB/USDT', 'XRP/USDT', 'ADA/USDT',
                'SOL/USDT', 'DOGE/USDT', 'AVAX/USDT', 'LINK/USDT', 'MATIC/USDT',
                'ARB/USDT', 'OP/USDT', 'LTC/USDT', 'BCH/USDT', 'ETC/USDT',
                'NEAR/USDT', 'UNI/USDT', 'APE/USDT', 'PEPE/USDT', 'SHIB/USDT',
                'BLUR/USDT', 'SEI/USDT', 'SUI/USDT', 'APT/USDT', 'FTT/USDT',
                'RENDER/USDT', 'ICP/USDT', 'ATOM/USDT', 'CRO/USDT', 'THETA/USDT',
                'FIL/USDT', 'GRT/USDT', 'SNX/USDT', 'AAVE/USDT', 'CRV/USDT',
                'GMX/USDT', 'LIDO/USDT', 'MKR/USDT', 'ENJ/USDT', 'SAND/USDT',
                'MANA/USDT', 'GALA/USDT', 'CHZ/USDT', 'XTZ/USDT', 'FLOW/USDT'
            ]
            return pairs[:limit]
        except Exception as e:
            logger.error(f"Error fetching pairs: {e}")
            return []

    def fetch_ohlcv(self, symbol: str, timeframe: str = '1h', limit: int = 500) -> pd.DataFrame:
        """Fetch OHLCV data from Binance"""
        try:
            ohlcv = self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            df = pd.DataFrame(
                ohlcv,
                columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
            )
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df['symbol'] = symbol
            df['timeframe'] = timeframe
            return df.sort_values('timestamp').reset_index(drop=True)
        except Exception as e:
            logger.error(f"Error fetching OHLCV for {symbol} {timeframe}: {e}")
            return pd.DataFrame()

    def fetch_multiple_timeframes(self, symbol: str, timeframes=['15m', '1h']) -> Dict[str, pd.DataFrame]:
        """Fetch data for multiple timeframes"""
        data = {}
        for tf in timeframes:
            data[tf] = self.fetch_ohlcv(symbol, tf, limit=500)
            time.sleep(0.1)  # Rate limit
        return data

    def get_all_market_data(self, timeframes=['15m', '1h']) -> Dict[str, Dict[str, pd.DataFrame]]:
        """Scan all markets"""
        pairs = self.get_crypto_pairs(limit=30)  # Start with 30 pairs
        market_data = {}

        logger.info(f"Scanning {len(pairs)} pairs...")
        for symbol in pairs:
            try:
                market_data[symbol] = self.fetch_multiple_timeframes(symbol, timeframes)
                logger.info(f"✓ {symbol}")
            except Exception as e:
                logger.warning(f"✗ {symbol}: {e}")
            time.sleep(0.2)

        return market_data
