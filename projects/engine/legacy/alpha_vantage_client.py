import requests
import pandas as pd
import logging
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple
import time
from collections import deque

logger = logging.getLogger(__name__)

class AlphaVantageClient:
    """Alpha Vantage API Client with Rate Limiting (5 calls/min)"""

    BASE_URL = "https://www.alphavantage.co/query"

    def __init__(self, api_key: str, calls_per_minute: int = 5):
        """
        Initialize Alpha Vantage client

        Args:
            api_key: Your Alpha Vantage API key
            calls_per_minute: Rate limit (free tier = 5 calls/min)
        """
        self.api_key = api_key
        self.calls_per_minute = calls_per_minute
        self.min_interval = 60.0 / calls_per_minute  # 12 seconds between calls
        self.call_times = deque(maxlen=calls_per_minute)
        self.session = requests.Session()

    def _wait_for_rate_limit(self):
        """Enforce rate limiting"""
        if len(self.call_times) == self.calls_per_minute:
            oldest_call = self.call_times[0]
            elapsed = time.time() - oldest_call
            wait_time = 60.0 - elapsed

            if wait_time > 0:
                logger.debug(f"⏳ Rate limit: waiting {wait_time:.1f}s...")
                time.sleep(wait_time)

    def _make_request(self, params: Dict) -> Dict:
        """Make API request with error handling"""
        try:
            self._wait_for_rate_limit()
            self.call_times.append(time.time())

            response = self.session.get(self.BASE_URL, params=params, timeout=10)
            response.raise_for_status()

            data = response.json()

            # Check for API errors
            if "Error Message" in data:
                logger.error(f"API Error: {data['Error Message']}")
                return {}
            if "Note" in data:
                logger.warning(f"API Note: {data['Note']} (rate limit reached)")
                return {}

            return data

        except requests.exceptions.RequestException as e:
            logger.error(f"Request error: {e}")
            return {}

    def get_stock_data(self, symbol: str, outputsize: str = "compact") -> pd.DataFrame:
        """
        Fetch daily stock data (more reliable than intraday for free tier)

        Args:
            symbol: Stock ticker (e.g., AAPL, MSFT)
            outputsize: compact (100 latest) or full (up to 20 years)

        Returns:
            DataFrame with OHLCV data
        """
        params = {
            "function": "TIME_SERIES_DAILY",
            "symbol": symbol,
            "outputsize": outputsize,
            "apikey": self.api_key
        }

        logger.info(f"📊 Fetching stock data: {symbol} (daily)")
        data = self._make_request(params)

        return self._parse_time_series(data, symbol, "1d")

    def get_forex_data(self, from_currency: str, to_currency: str, outputsize: str = "compact") -> pd.DataFrame:
        """
        Fetch daily forex data (more reliable than intraday for free tier)

        Args:
            from_currency: e.g., EUR
            to_currency: e.g., USD
            outputsize: compact or full

        Returns:
            DataFrame with OHLCV data
        """
        params = {
            "function": "FX_DAILY",
            "from_symbol": from_currency,
            "to_symbol": to_currency,
            "outputsize": outputsize,
            "apikey": self.api_key
        }

        pair = f"{from_currency}/{to_currency}"
        logger.info(f"💱 Fetching forex data: {pair} (daily)")
        data = self._make_request(params)

        return self._parse_time_series(data, pair, "1d")

    def get_commodity_data(self, symbol: str) -> pd.DataFrame:
        """
        Fetch daily commodity data (Gold, Silver)

        Args:
            symbol: XAUUSD (Gold) or XAGUSD (Silver)

        Returns:
            DataFrame with OHLCV data
        """
        # For commodities, use FX_DAILY (Gold/Silver vs USD)
        params = {
            "function": "FX_DAILY",
            "from_symbol": symbol[:3],  # XAU or XAG
            "to_symbol": symbol[3:],    # USD
            "outputsize": "compact",
            "apikey": self.api_key
        }

        logger.info(f"💎 Fetching commodity data: {symbol} (daily)")
        data = self._make_request(params)

        return self._parse_time_series(data, symbol, "1d")

    def _parse_time_series(self, data: Dict, symbol: str, timeframe: str) -> pd.DataFrame:
        """Parse time series data into DataFrame"""

        # Find the correct key in response
        time_series_key = None
        for key in data.keys():
            if "Time Series" in key:
                time_series_key = key
                break

        if not time_series_key or not data.get(time_series_key):
            logger.warning(f"⚠️  No data for {symbol}")
            return pd.DataFrame()

        try:
            ts_data = data[time_series_key]

            records = []
            for timestamp, ohlc in ts_data.items():
                records.append({
                    'timestamp': pd.to_datetime(timestamp),
                    'open': float(ohlc.get('1. open', 0)),
                    'high': float(ohlc.get('2. high', 0)),
                    'low': float(ohlc.get('3. low', 0)),
                    'close': float(ohlc.get('4. close', 0)),
                    'volume': float(ohlc.get('5. volume', 0)) if '5. volume' in ohlc else 0,
                })

            if not records:
                logger.warning(f"⚠️  Empty data for {symbol}")
                return pd.DataFrame()

            df = pd.DataFrame(records)
            df = df.sort_values('timestamp').reset_index(drop=True)
            df['symbol'] = symbol
            df['timeframe'] = timeframe

            logger.info(f"✓ {symbol}: {len(df)} candles")
            return df

        except Exception as e:
            logger.error(f"Parse error for {symbol}: {e}")
            return pd.DataFrame()

    def test_connection(self) -> bool:
        """Test API connection"""
        try:
            logger.info("🔗 Testing Alpha Vantage connection...")
            # Simple test with quote endpoint
            params = {
                "function": "GLOBAL_QUOTE",
                "symbol": "AAPL",
                "apikey": self.api_key
            }
            response = self._make_request(params)

            if "Global Quote" in response and response["Global Quote"]:
                logger.info("✓ Alpha Vantage connection OK")
                return True
            else:
                logger.error("✗ Alpha Vantage connection failed")
                return False

        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False
