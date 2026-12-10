import asyncio
import logging
import os
from dotenv import load_dotenv
from datetime import datetime, timedelta
import json
import time
from typing import Dict, List

from asset_scanner import MultiAssetScanner
from pattern_recognition import PatternRecognizer
from signal_consensus import SignalConsensus
from backtest_engine import BacktestEngine
from telegram_bot import TelegramAlertBot

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('trader.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Load environment
load_dotenv()
BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
CHAT_ID = os.getenv('TELEGRAM_CHAT_ID')
SCAN_INTERVAL = int(os.getenv('SCAN_INTERVAL', 900))  # 15 minutes
MIN_CONFIDENCE = float(os.getenv('MIN_CONFIDENCE', 0.65))

class SuperTraderEngine:
    """Main Trading Engine - koordiniert alle Komponenten"""

    def __init__(self):
        self.scanner = MultiAssetScanner()
        self.recognizer = PatternRecognizer()
        self.consensus = SignalConsensus(min_confidence=0.80, min_votes=2)  # High quality signals only
        self.backtest_engine = BacktestEngine()
        self.telegram = TelegramAlertBot(BOT_TOKEN, CHAT_ID)
        self.pattern_stats = {}
        self.last_scan = None
        self.scan_count = 0
        self.asset_classes = ['CRYPTO', 'STOCK', 'FOREX', 'COMMODITY']

    async def initialize(self) -> bool:
        """Initialize and test all systems"""
        logger.info("🚀 Initializing Super Trader Engine (Multi-Asset)...")

        # Test all connections (Binance + Alpha Vantage)
        if not self.scanner.test_all_connections():
            logger.error("❌ Data source connections failed")
            return False

        # Test Telegram
        if not await self.telegram.test_connection():
            logger.error("❌ Telegram connection failed")
            return False

        await self.telegram.send_status_update("🚀 Super Trader Engine starting up (Multi-Asset Mode)...")

        # Initial backtesting on crypto sample
        logger.info("📊 Running initial backtesting...")
        try:
            sample_pair = 'BTC/USDT'
            data = self.scanner.fetch_crypto_ohlcv(sample_pair, '1h', limit=500)
            if not data.empty:
                self.pattern_stats = self.backtest_engine.backtest_all_patterns(data)
                logger.info(f"✓ Backtesting complete: {len(self.pattern_stats)} patterns analyzed")
            else:
                logger.warning("⚠ Could not fetch sample data for backtesting")
        except Exception as e:
            logger.error(f"Backtesting error: {e}")

        await self.telegram.send_status_update("✅ Ready! Scanning ALL MARKETS (Crypto fast + Stocks on demand)...")
        logger.info("✅ Super Trader Engine ready!")
        logger.info("📊 Scan Strategy: Crypto (every 15m) + Stocks (hourly via API)")
        return True

    async def scan_market(self) -> List[Dict]:
        """
        Scan ALL markets (Crypto, Stocks, Forex, Commodities) for trading signals
        - Only high-quality signals (80%+ confidence)
        - Multiple patterns must AGREE on direction (LONG or SHORT, never both)
        - Prevents conflicting signals at same entry price
        """
        logger.info(f"\n{'='*60}")
        logger.info(f"📡 Multi-Asset Scan #{self.scan_count + 1}")
        logger.info(f"⏰ {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}")
        logger.info(f"{'='*60}")

        signals_found = []
        patterns_analyzed = 0
        patterns_filtered = 0
        assets_scanned = 0

        try:
            # Fetch ALL market data (Crypto + Stocks + Forex + Commodities)
            logger.info("📥 Fetching all market data...")
            market_data = self.scanner.scan_all_assets(
                timeframes=['15m', '1h'],
                asset_classes=self.asset_classes
            )

            if not market_data:
                logger.warning("⚠ No market data fetched")
                return signals_found

            logger.info(f"✓ Fetched {len(market_data)} assets")

            # Analyze each asset/timeframe
            for symbol, timeframes_data in market_data.items():
                for timeframe, df in timeframes_data.items():
                    if df.empty or len(df) < 50:
                        continue

                    try:
                        assets_scanned += 1

                        # Find all patterns
                        patterns = self.recognizer.find_all_patterns(df)
                        patterns_analyzed += len(patterns)

                        if patterns:
                            logger.debug(f"  {symbol} ({timeframe}): {len(patterns)} pattern(s) detected")

                            # Adjust confidence based on backtest stats
                            for pattern in patterns:
                                if self.pattern_stats:
                                    pattern['confidence'] = self.backtest_engine.calculate_pattern_confidence(
                                        pattern, self.pattern_stats
                                    )

                            # === VOTING: Check if patterns agree on direction ===
                            signal = self.consensus.generate_consensus_signal(df, patterns)

                            if signal:
                                # Signal passed voting system!
                                signal['symbol'] = symbol
                                signal['timeframe'] = timeframe
                                signals_found.append(signal)

                                patterns_filtered += 1

                                logger.info(
                                    f"  ✅ {signal['direction']} Signal APPROVED | "
                                    f"{signal['num_votes']} patterns voted | "
                                    f"Patterns: {', '.join([p['type'] for p in signal['patterns_voted']])} | "
                                    f"Confidence: {signal['confidence']*100:.1f}%"
                                )
                            else:
                                # No consensus reached - patterns don't agree or below 80% confidence
                                logger.debug(f"  ❌ {symbol} ({timeframe}): No consensus reached")

                    except Exception as e:
                        logger.warning(f"  Error analyzing {symbol} {timeframe}: {e}")
                        continue

                    time.sleep(0.05)  # Rate limiting

        except Exception as e:
            logger.error(f"Market scan error: {e}")
            await self.telegram.send_error_notification(f"Scan error: {str(e)}")

        self.scan_count += 1
        self.last_scan = datetime.utcnow()

        # Log statistics
        logger.info(f"\n{'='*60}")
        logger.info(f"📊 Multi-Asset Scan complete:")
        logger.info(f"   • Assets scanned: {assets_scanned}")
        logger.info(f"   • Patterns detected: {patterns_analyzed}")
        logger.info(f"   • Patterns filtered (high quality): {patterns_filtered}")
        logger.info(f"   • Signals generated: {len(signals_found)}")
        logger.info(f"   • Filter ratio: {(patterns_filtered/patterns_analyzed*100 if patterns_analyzed > 0 else 0):.1f}%")
        logger.info(f"{'='*60}\n")

        return signals_found

    async def process_signals(self, signals: List[Dict]) -> None:
        """Send signals to Telegram"""
        if not signals:
            logger.info("💤 No signals generated")
            return

        logger.info(f"📨 Sending {len(signals)} signal(s) to Telegram...")

        for i, signal in enumerate(signals, 1):
            try:
                await self.telegram.send_signal_alert(signal)
                logger.info(f"  ✓ Signal {i}/{len(signals)} sent")
                await asyncio.sleep(1)  # Avoid rate limiting
            except Exception as e:
                logger.error(f"  ✗ Error sending signal {i}: {e}")

    async def run_continuous(self) -> None:
        """Run scanner continuously"""
        logger.info("🔄 Starting continuous scanning mode...")

        try:
            while True:
                try:
                    # Scan markets
                    signals = await self.scan_market()

                    # Process signals
                    if signals:
                        await self.process_signals(signals)

                    # Wait for next scan
                    logger.info(f"⏳ Waiting {SCAN_INTERVAL}s until next scan...")
                    await asyncio.sleep(SCAN_INTERVAL)

                except KeyboardInterrupt:
                    logger.info("⏹ Stopping scanner...")
                    await self.telegram.send_status_update("🛑 Scanner stopped")
                    break
                except Exception as e:
                    logger.error(f"Scan cycle error: {e}")
                    await self.telegram.send_error_notification(f"Cycle error: {str(e)}")
                    await asyncio.sleep(60)  # Wait before retry

        except Exception as e:
            logger.error(f"Fatal error: {e}")
            await self.telegram.send_error_notification(f"Fatal error: {str(e)}")

    async def run_single_scan(self) -> None:
        """Run single market scan"""
        logger.info("Running single market scan...")
        signals = await self.scan_market()

        if signals:
            await self.process_signals(signals)
        else:
            logger.info("No signals generated in this scan")


async def main():
    """Main entry point"""
    engine = SuperTraderEngine()

    # Initialize
    if not await engine.initialize():
        logger.error("Failed to initialize engine")
        return

    # Run scanner
    await engine.run_continuous()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
