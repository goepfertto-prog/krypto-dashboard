import ccxt
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
from typing import Dict, List, Tuple
import time
import asyncio
from concurrent.futures import ThreadPoolExecutor

from .universal_data_fetcher import UniversalDataFetcher

logger = logging.getLogger(__name__)


class MultiAssetScanner:
    """
    Unified Asset Scanner supporting:
    - Cryptocurrencies (Binance via CCXT) - FOCUS: Altcoins & Memecoins
    - Stocks (Alpha Vantage)
    - Forex Pairs (Alpha Vantage)
    - Commodities: Gold & Silver (Alpha Vantage)
    """

    def __init__(self, alpha_vantage_key: str = None):
        """Initialize scanners for all asset classes"""

        # Crypto scanner (Binance)
        self.binance = ccxt.binance({
            'enableRateLimit': True,
            'rateLimit': 1000
        })

        # Stocks/Forex/Commodities scanner (Universal Fetcher - yfinance)
        self.data_fetcher = UniversalDataFetcher()

        self.cache = {}
        self.last_stock_scan = None
        self.last_forex_scan = None

        # Extended Altcoin list (mid-cap + large-cap altcoins beyond top 30)
        self.altcoin_pairs = [
            # Extended Altcoin List
            'RENDER', 'FET', 'INJ', 'TIA', 'OP', 'ARB', 'DOT', 'AVAX', 'NEAR',
            'AAVE', 'UNI', 'LDO', 'LINK', 'LTC', 'BCH', 'XTZ', 'DOGE', 'SHIB',
            'BONK', 'WIF', 'PEPE', 'FLOKI', 'BOME', 'WEN', 'TURBO', 'MYRO',
            'SOL', 'MATIC', 'APT', 'ATOM', 'GMT', 'RNDR',
            'SEI', 'SUI', 'ARPA', 'OCEAN', 'NTN', 'RLC', 'STORJ', 'VET', 'QTUM',
            'XLM', 'XRP', 'HBAR', 'FLOW', 'ENJ', 'CHZ', 'RLY', 'PENDLE',
            'GALA', 'MASK', '1INCH', 'AEVO', 'GNO', 'SNX', 'COMP', 'MKR',
            'ETHFI', 'STRK', 'W', 'JUP', 'ONDO', 'PYTH', 'JTO', 'TNSR', 'SAGA',
            'ENA', 'WORMHOLE', 'IO', 'ZK', 'ZRO', 'LISTA', 'NOT', 'DOGS',
            'TON', 'KAS', 'TAO', 'TRX', 'ADA', 'XMR', 'DASH', 'ZEC', 'EOS',
            'FIL', 'ICP', 'THETA', 'AXS', 'SAND', 'MANA', 'EGLD', 'KLAY',
            'FTM', 'NEO', 'IOTA', 'WAVES', 'ZIL', 'ONE', 'VTHO', 'CELO', 'KAVA'
        ]

        # Memecoin list (Binance symbols where available, plus Solana/other chains)
        self.memecoin_pairs = [
            'PEPE', 'SHIB', 'FLOKI', 'BONK', 'WIF', 'BOME', 'MYRO', 'TURBO',
            'DOGE', 'POPCAT', 'SLERF', 'WEN', 'MEME', 'ORDI', 'SATS'
        ]

    # ============ CRYPTOCURRENCY (BINANCE) ============

    def get_crypto_pairs(self, limit: int = 30) -> List[str]:
        """Get top crypto pairs by volume - first 30 from standard list"""

        try:
            pairs = [
                'BTC/USDT', 'ETH/USDT', 'BNB/USDT', 'XRP/USDT', 'ADA/USDT',
                'SOL/USDT', 'DOGE/USDT', 'AVAX/USDT', 'LINK/USDT', 'MATIC/USDT',
                'ARB/USDT', 'OP/USDT', 'LTC/USDT', 'BCH/USDT', 'ETC/USDT',
                'NEAR/USDT', 'UNI/USDT', 'APE/USDT', 'PEPE/USDT', 'SHIB/USDT',
                'BLUR/USDT', 'SEI/USDT', 'SUI/USDT', 'APT/USDT', 'FTT/USDT',
                'RENDER/USDT', 'ICP/USDT', 'ATOM/USDT', 'THETA/USDT',
                'FIL/USDT', 'GRT/USDT', 'SNX/USDT', 'AAVE/USDT', 'CRV/USDT',
                'GMX/USDT', 'LIDO/USDT', 'MKR/USDT', 'ENJ/USDT', 'SAND/USDT',
                'MANA/USDT', 'GALA/USDT', 'CHZ/USDT', 'XTZ/USDT', 'FLOW/USDT'
            ]
            return pairs[:limit]
        except Exception as e:
            logger.error(f"Error fetching crypto pairs: {e}")
            return []

    def get_altcoin_pairs(self, limit: int = 50) -> List[str]:
        """
        Get extended altcoin pairs beyond top 30.
        Includes mid-cap and large-cap altcoins.
        """
        try:
            # Format as Binance trading pairs (add /USDT)
            formatted = [f"{pair}/USDT" for pair in self.altcoin_pairs[:limit]]
            return formatted
        except Exception as e:
            logger.error(f"Error fetching altcoin pairs: {e}")
            return []

    def get_memecoin_pairs(self, limit: int = 20) -> List[str]:
        """
        Get memecoin pairs from Binance and other chains.
        Focus on tokens with strong community/viral potential.
        """
        try:
            # Format as Binance trading pairs
            formatted = [f"{pair}/USDT" for pair in self.memecoin_pairs[:limit]]
            return formatted
        except Exception as e:
            logger.error(f"Error fetching memecoin pairs: {e}")
            return []

    def fetch_crypto_ohlcv(self, symbol: str, timeframe: str = '1h', limit: int = 500) -> pd.DataFrame:
        """Fetch OHLCV data for crypto from Binance"""
        try:
            ohlcv = self.binance.fetch_ohlcv(symbol, timeframe, limit=limit)
            df = pd.DataFrame(
                ohlcv,
                columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
            )
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df['symbol'] = symbol
            df['timeframe'] = timeframe
            df['asset_class'] = 'CRYPTO'
            return df.sort_values('timestamp').reset_index(drop=True)
        except Exception as e:
            # Binance sperrt US-Server (z. B. GitHub Actions) -> Tageskerzen von Yahoo
            logger.warning(f"Binance nicht erreichbar für {symbol} ({type(e).__name__}), nutze Yahoo")
            return self._fetch_crypto_yahoo(symbol, timeframe, limit)

    def _fetch_crypto_yahoo(self, symbol: str, timeframe: str, limit: int) -> pd.DataFrame:
        """Fallback: Yahoo Finance (BTC/USDT -> BTC-USD). Nur Tageskerzen sind verlässlich."""
        # Yahoo-Kürzel kollidieren teils mit anderen Coins; per Preisabgleich mit Binance geprüft (17.12.2026).
        # None = bei Yahoo kein passender Kurs -> lieber auslassen als falsches Signal.
        yahoo_ids = {'ARB': 'ARB11841-USD', 'UNI': 'UNI7083-USD', 'PEPE': 'PEPE24478-USD',
                     'SUI': 'SUI20947-USD', 'APT': 'APT21794-USD', 'GRT': 'GRT6719-USD',
                     'GMX': 'GMX11857-USD', 'MATIC': None, 'MKR': None, 'LIDO': None}
        base = symbol.split('/')[0]
        ticker = yahoo_ids.get(base, base + '-USD')
        if ticker is None:
            return pd.DataFrame()
        try:
            import yfinance as yf
            df = yf.download(ticker, period=f"{int(limit * 1.5)}d",
                             interval='1d' if timeframe == '1d' else timeframe,
                             progress=False, auto_adjust=False)
            if df is None or df.empty:
                return pd.DataFrame()
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = [c[0] for c in df.columns]
            df = df.rename(columns=str.lower).reset_index()
            df = df.rename(columns={df.columns[0]: 'timestamp'})[['timestamp', 'open', 'high', 'low', 'close', 'volume']]
            df['symbol'], df['timeframe'], df['asset_class'] = symbol, timeframe, 'CRYPTO'
            return df.tail(limit).reset_index(drop=True)
        except Exception as e:
            logger.error(f"Error fetching crypto OHLCV for {symbol} {timeframe}: {e}")
            return pd.DataFrame()

    # ============ STOCKS (ALPHA VANTAGE) ============

    def get_top_stocks(self, limit: int = 15) -> List[str]:
        """
        Get top US stocks (OPTIMIZED for speed + Alpha Vantage availability)
        Only stocks that consistently return data from Alpha Vantage
        """
        stocks = [
            # Tier 1: Guaranteed data from Alpha Vantage
            'AAPL',    # Apple
            'GOOGL',   # Alphabet
            'NVDA',    # NVIDIA
            'TSLA',    # Tesla
            'META',    # Meta
            'JNJ',     # Johnson & Johnson
            'WMT',     # Walmart
            'JPM',     # JPMorgan
            'MA',      # Mastercard
            'DIS',     # Disney
            'PYPL',    # PayPal
            'INTC',    # Intel
            'QCOM',    # Qualcomm
            'ADBE',    # Adobe
            'CRM',     # Salesforce
        ]
        return stocks[:limit]

    def fetch_stock_data(self, symbol: str) -> pd.DataFrame:
        """Fetch stock data from Yahoo Finance (1 year daily)"""
        try:
            df = self.data_fetcher.get_stock_data(symbol, period="1y", interval="1d")
            if not df.empty:
                df['asset_class'] = 'STOCK'
            return df
        except Exception as e:
            logger.error(f"Error fetching stock data for {symbol}: {e}")
            return pd.DataFrame()

    # ============ FOREX (YAHOO FINANCE) ============

    def get_major_forex_pairs(self) -> List[Tuple[str, str]]:
        """Get major forex pairs"""
        return [
            ('EUR', 'USD'),
            ('GBP', 'USD'),
            ('USD', 'JPY'),
            ('USD', 'CHF'),
            ('AUD', 'USD'),
        ]

    def fetch_forex_data(self, from_currency: str, to_currency: str) -> pd.DataFrame:
        """Fetch forex data from Yahoo Finance (1 year daily)"""
        try:
            df = self.data_fetcher.get_forex_data(from_currency, to_currency, period="1y", interval="1d")
            if not df.empty:
                df['asset_class'] = 'FOREX'
            return df
        except Exception as e:
            logger.error(f"Error fetching forex data for {from_currency}/{to_currency}: {e}")
            return pd.DataFrame()

    # ============ COMMODITIES (YAHOO FINANCE) ============

    def get_commodities(self) -> List[Tuple[str, str]]:
        """Get major commodities with Yahoo Finance symbols"""
        return [
            ('XAUUSD', 'GC=F'),  # Gold
            ('XAGUSD', 'SI=F'),  # Silver
            ('WTI', 'CL=F'),  # WTI Crude
            ('Brent', 'BZ=F'),  # Brent Crude
        ]

    def fetch_commodity_data(self, commodity_name: str, commodity_symbol: str) -> pd.DataFrame:
        """Fetch commodity data from Yahoo Finance"""
        try:
            df = self.data_fetcher.get_commodity_data(commodity_symbol, period="2y", interval="1d")  # Trend braucht >255 Tage
            if not df.empty:
                df['asset_class'] = 'COMMODITY'
            return df
        except Exception as e:
            logger.error(f"Error fetching commodity data for {commodity_name}: {e}")
            return pd.DataFrame()

    # ============ UNIFIED MULTI-ASSET SCANNING ============

    def get_all_assets(self) -> Dict[str, List[str]]:
        """Get all assets to scan"""
        commodities_list = [name for name, _ in self.get_commodities()]
        return {
            'CRYPTO': self.get_crypto_pairs(limit=50),
            'STOCK': self.get_top_stocks(limit=25),
            'FOREX': [f"{f[0]}/{f[1]}" for f in self.get_major_forex_pairs()],
            'COMMODITY': commodities_list
        }

    def _fetch_stock_wrapped(self, symbol: str) -> Tuple[str, pd.DataFrame]:
        """Wrapper for thread-safe stock fetching"""
        try:
            df = self.fetch_stock_data(symbol)
            return (symbol, df)
        except Exception as e:
            logger.warning(f"  ✗ {symbol}: {e}")
            return (symbol, pd.DataFrame())

    def _fetch_forex_wrapped(self, pair_tuple: Tuple[str, str]) -> Tuple[str, pd.DataFrame]:
        """Wrapper for thread-safe forex fetching"""
        from_curr, to_curr = pair_tuple
        try:
            df = self.fetch_forex_data(from_curr, to_curr)
            pair_name = f"{from_curr}/{to_curr}"
            return (pair_name, df)
        except Exception as e:
            pair_name = f"{from_curr}/{to_curr}"
            logger.warning(f"  ✗ {pair_name}: {e}")
            return (pair_name, pd.DataFrame())

    def _fetch_commodity_wrapped(self, commodity_tuple: Tuple[str, str]) -> Tuple[str, pd.DataFrame]:
        """Wrapper for thread-safe commodity fetching"""
        commodity_name, yf_symbol = commodity_tuple
        try:
            df = self.fetch_commodity_data(commodity_name, yf_symbol)
            return (commodity_name, df)
        except Exception as e:
            logger.warning(f"  ✗ {commodity_name}: {e}")
            return (commodity_name, pd.DataFrame())

    def scan_all_assets(self, timeframes: List[str] = None, asset_classes: List[str] = None) -> Dict[str, Dict[str, pd.DataFrame]]:
        """
        Scan all asset classes with parallel fetching for yfinance (stocks/forex/commodities)

        Args:
            timeframes: ['15m', '1h'] for crypto only - stocks/forex/commodities use '1d'
            asset_classes: ['CRYPTO', 'STOCK', 'FOREX', 'COMMODITY'] or None for all

        Returns:
            Dict: {symbol: {timeframe: DataFrame}}
        """
        if timeframes is None:
            timeframes = ['15m', '1h']
        if asset_classes is None:
            asset_classes = ['CRYPTO', 'STOCK', 'FOREX', 'COMMODITY']

        market_data = {}

        logger.info(f"\n{'='*60}")
        logger.info(f"📡 Multi-Asset Scan Starting")
        logger.info(f"⏰ {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}")
        logger.info(f"Asset Classes: {', '.join(asset_classes)}")
        logger.info(f"{'='*60}\n")

        # ===== CRYPTO (Binance) - 15m + 1h =====
        if 'CRYPTO' in asset_classes:
            logger.info("🪙 SCANNING CRYPTOCURRENCIES (15m + 1h)")
            crypto_pairs = self.get_all_assets()['CRYPTO']

            for symbol in crypto_pairs:
                try:
                    market_data[symbol] = {}
                    for tf in timeframes:
                        df = self.fetch_crypto_ohlcv(symbol, tf, limit=500)
                        if df.empty:
                            logger.warning(f"  ✗ {symbol} {tf}: Empty data - skipping symbol")
                            raise ValueError(f"No data for {symbol} {tf}")
                        market_data[symbol][tf] = df
                        time.sleep(0.05)  # Rate limit
                    logger.info(f"  ✓ {symbol}")
                except Exception as e:
                    logger.warning(f"  ✗ {symbol}: {e}")
                    # Do NOT add empty symbol to market_data - skip entirely
                    continue
                time.sleep(0.1)

            # ===== ALTCOIN EXTENDED SCAN =====
            if 'ALTCOINS' in asset_classes:
                logger.info("📈 SCANNING EXTENDED ALTCOINS")
                altcoin_pairs = self.get_altcoin_pairs(limit=50)

                for symbol in altcoin_pairs:
                    try:
                        market_data[symbol] = {}
                        for tf in timeframes:
                            df = self.fetch_crypto_ohlcv(symbol, tf, limit=500)
                            if df.empty:
                                logger.warning(f"  ✗ {symbol} {tf}: Empty data - skipping symbol")
                                raise ValueError(f"No data for {symbol} {tf}")
                            market_data[symbol][tf] = df
                            time.sleep(0.05)  # Rate limit
                        logger.info(f"  ✓ {symbol}")
                    except Exception as e:
                        logger.warning(f"  ✗ {symbol}: {e}")
                        continue
                    time.sleep(0.1)

            # ===== MEMECOIN SCAN =====
            if 'MEMECOINS' in asset_classes:
                logger.info("🐕 SCANNING MEMECOINS")
                memecoin_pairs = self.get_memecoin_pairs(limit=20)

                for symbol in memecoin_pairs:
                    try:
                        market_data[symbol] = {}
                        for tf in timeframes:
                            df = self.fetch_crypto_ohlcv(symbol, tf, limit=500)
                            if df.empty:
                                logger.warning(f"  ✗ {symbol} {tf}: Empty data - skipping symbol")
                                raise ValueError(f"No data for {symbol} {tf}")
                            market_data[symbol][tf] = df
                            time.sleep(0.05)  # Rate limit
                        logger.info(f"  ✓ {symbol}")
                    except Exception as e:
                        logger.warning(f"  ✗ {symbol}: {e}")
                        continue
                    time.sleep(0.1)

        # ===== STOCKS (Yahoo Finance) - Daily only =====
        if 'STOCK' in asset_classes:
            logger.info("\n📊 SCANNING STOCKS (Daily - Top 15)")
            stocks = self.get_top_stocks(limit=15)

            for symbol in stocks:
                try:
                    df = self.fetch_stock_data(symbol)
                    if not df.empty:
                        market_data[symbol] = {'1d': df}
                        logger.info(f"  ✓ {symbol}")
                    else:
                        logger.warning(f"  ✗ {symbol}: No data")
                except Exception as e:
                    logger.warning(f"  ✗ {symbol}: {e}")
                time.sleep(0.3)  # Reasonable delay for yfinance

        # ===== FOREX (Yahoo Finance) - Daily only =====
        if 'FOREX' in asset_classes:
            logger.info("\n💱 SCANNING FOREX PAIRS (Daily - 5 Major)")
            forex_pairs = self.get_major_forex_pairs()

            for from_curr, to_curr in forex_pairs:
                try:
                    pair = f"{from_curr}/{to_curr}"
                    df = self.fetch_forex_data(from_curr, to_curr)
                    if not df.empty:
                        market_data[pair] = {'1d': df}
                        logger.info(f"  ✓ {pair}")
                    else:
                        logger.warning(f"  ✗ {pair}: No data")
                except Exception as e:
                    logger.warning(f"  ✗ {from_curr}/{to_curr}: {e}")
                time.sleep(0.3)

        # ===== COMMODITIES (Yahoo Finance) - Daily only =====
        if 'COMMODITY' in asset_classes:
            logger.info("\n💎 SCANNING COMMODITIES (Daily - Gold, Silver)")
            commodities = self.get_commodities()

            for commodity_name, yf_symbol in commodities:
                try:
                    df = self.fetch_commodity_data(commodity_name, yf_symbol)
                    if not df.empty:
                        market_data[commodity_name] = {'1d': df}
                        logger.info(f"  ✓ {commodity_name}")
                    else:
                        logger.warning(f"  ✗ {commodity_name}: No data")
                except Exception as e:
                    logger.warning(f"  ✗ {commodity_name}: {e}")
                time.sleep(0.3)

        logger.info(f"\n{'='*60}")
        logger.info(f"✓ Scan complete: {len(market_data)} assets fetched")
        logger.info(f"{'='*60}\n")

        return market_data

    def test_all_connections(self) -> bool:
        """Test all data source connections"""
        logger.info("🔗 Testing all connections...")

        # Test Crypto (Binance)
        try:
            test_data = self.fetch_crypto_ohlcv('BTC/USDT', '1h', limit=1)
            if test_data.empty:
                logger.error("✗ Binance connection failed")
                return False
            logger.info("✓ Binance connection OK")
        except Exception as e:
            logger.error(f"✗ Binance error: {e}")
            return False

        # Test Yahoo Finance
        if self.data_fetcher:
            if not self.data_fetcher.test_connection():
                logger.error("✗ Yahoo Finance connection failed")
                return False
            logger.info("✓ Yahoo Finance connection OK")
        else:
            logger.warning("⚠️  Data fetcher not configured")
            return False

        logger.info("✅ All connections OK!")
        return True