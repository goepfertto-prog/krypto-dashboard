import yfinance as yf
import pandas as pd
import numpy as np
from typing import Tuple, Optional
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class UniversalDataFetcher:
    """
    Unified data fetcher for ALL asset classes using FREE sources:
    - Stocks: Yahoo Finance (yfinance)
    - Forex: Yahoo Finance (yfinance)
    - Commodities: Yahoo Finance (yfinance)
    - Crypto: Binance (via CCXT - handled separately)
    """

    def __init__(self):
        """Initialize the universal fetcher"""
        self.cache = {}
        logger.info("✓ Universal Data Fetcher initialized (yfinance backend)")

    # ============ STOCKS ============
    def get_stock_data(self, symbol: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
        """
        Fetch stock data from Yahoo Finance

        Args:
            symbol: Stock symbol (e.g., 'AAPL')
            period: '1d', '5d', '1mo', '3mo', '6mo', '1y', '2y', '5y', '10y', 'ytd', 'max'
            interval: '1m', '5m', '15m', '30m', '60m', '1d', '1wk', '1mo'

        Returns:
            DataFrame with OHLCV data
        """
        try:
            logger.info(f"📊 Fetching stock data: {symbol} ({interval})")

            # Fetch data
            ticker = yf.Ticker(symbol)
            df = ticker.history(period=period, interval=interval)

            if df.empty:
                logger.warning(f"⚠️  No data for {symbol}")
                return pd.DataFrame()

            # Reset index to make timestamp a column
            df = df.reset_index()
            df = df.rename(columns={'Date': 'timestamp'})

            # Lowercase column names
            df.columns = [col.lower() for col in df.columns]

            # Ensure numeric types
            for col in ['open', 'high', 'low', 'close', 'volume']:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')

            df = df.dropna(subset=['close'])

            # Keep only relevant columns
            keep_cols = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
            df = df[[col for col in keep_cols if col in df.columns]]

            logger.info(f"✓ {symbol}: {len(df)} candles")
            return df.sort_values('timestamp').reset_index(drop=True)

        except Exception as e:
            logger.warning(f"⚠️  Error fetching {symbol}: {e}")
            return pd.DataFrame()

    # ============ FOREX ============
    def get_forex_data(self, from_currency: str, to_currency: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
        """
        Fetch forex data from Yahoo Finance

        Args:
            from_currency: Source currency (e.g., 'EUR')
            to_currency: Target currency (e.g., 'USD')
            period: Time period
            interval: Candle interval

        Returns:
            DataFrame with OHLCV data
        """
        try:
            # Yahoo Finance forex format: "EURUSD=X"
            symbol = f"{from_currency}{to_currency}=X"
            logger.info(f"💱 Fetching forex data: {from_currency}/{to_currency}")

            ticker = yf.Ticker(symbol)
            df = ticker.history(period=period, interval=interval)

            if df.empty:
                logger.warning(f"⚠️  No data for {from_currency}/{to_currency}")
                return pd.DataFrame()

            # Reset index
            df = df.reset_index()
            df = df.rename(columns={'Date': 'timestamp'})

            # Lowercase column names
            df.columns = [col.lower() for col in df.columns]

            # Ensure numeric types
            for col in ['open', 'high', 'low', 'close', 'volume']:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')

            df = df.dropna(subset=['close'])

            # Keep only relevant columns
            keep_cols = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
            df = df[[col for col in keep_cols if col in df.columns]]

            logger.info(f"✓ {from_currency}/{to_currency}: {len(df)} candles")
            return df.sort_values('timestamp').reset_index(drop=True)

        except Exception as e:
            logger.warning(f"⚠️  Error fetching {from_currency}/{to_currency}: {e}")
            return pd.DataFrame()

    # ============ COMMODITIES ============
    def get_commodity_data(self, commodity_symbol: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
        """
        Fetch commodity data from Yahoo Finance

        Args:
            commodity_symbol: Commodity symbol (e.g., 'GC=F' for Gold, 'SI=F' for Silver)
            period: Time period
            interval: Candle interval

        Returns:
            DataFrame with OHLCV data
        """
        try:
            logger.info(f"💎 Fetching commodity data: {commodity_symbol}")

            ticker = yf.Ticker(commodity_symbol)
            df = ticker.history(period=period, interval=interval)

            if df.empty:
                logger.warning(f"⚠️  No data for {commodity_symbol}")
                return pd.DataFrame()

            # Reset index
            df = df.reset_index()
            df = df.rename(columns={'Date': 'timestamp'})

            # Lowercase column names
            df.columns = [col.lower() for col in df.columns]

            # Ensure numeric types
            for col in ['open', 'high', 'low', 'close', 'volume']:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')

            df = df.dropna(subset=['close'])

            # Keep only relevant columns
            keep_cols = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
            df = df[[col for col in keep_cols if col in df.columns]]

            logger.info(f"✓ {commodity_symbol}: {len(df)} candles")
            return df.sort_values('timestamp').reset_index(drop=True)

        except Exception as e:
            logger.warning(f"⚠️  Error fetching {commodity_symbol}: {e}")
            return pd.DataFrame()

    # ============ CONNECTION TEST ============
    def test_connection(self) -> bool:
        """Test connection to data sources"""
        try:
            logger.info("🔗 Testing Yahoo Finance connection...")

            # Test with a simple stock fetch
            df = self.get_stock_data("AAPL", period="1d")

            if not df.empty:
                logger.info("✓ Yahoo Finance connection OK")
                return True
            else:
                logger.error("✗ Yahoo Finance returned empty data")
                return False

        except Exception as e:
            logger.error(f"✗ Yahoo Finance error: {e}")
            return False

    # ============ MAPPING HELPERS ============
    @staticmethod
    def get_commodity_symbols() -> dict:
        """Get Yahoo Finance symbols for commodities"""
        return {
            'XAUUSD': 'GC=F',  # Gold
            'XAGUSD': 'SI=F',  # Silver
        }

    @staticmethod
    def get_stock_symbols() -> list:
        """Get list of popular stocks to scan"""
        return [
            # Tech Giants
            'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'NVDA', 'META', 'TSLA',
            # Finance
            'JPM', 'V', 'MA', 'WMT', 'JNJ',
            # Additional
            'INTC', 'AMD', 'PYPL', 'ADBE', 'DIS'
        ]

    @staticmethod
    def get_forex_pairs() -> list:
        """Get list of major forex pairs"""
        return [
            ('EUR', 'USD'),
            ('GBP', 'USD'),
            ('USD', 'JPY'),
            ('USD', 'CHF'),
            ('AUD', 'USD'),
        ]
