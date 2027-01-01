#!/usr/bin/env python
"""
Super Trader Engine - Live CLI
Continuous market scanning with automated signal generation
"""

import sys
import time
import logging
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from analysis.asset_scanner import MultiAssetScanner
from analysis.pattern_recognition import PatternRecognizer
from analysis.signal_consensus import SignalConsensus
from notifiers.telegram_notifier import TelegramNotifier
from notifiers.ntfy_notifier import NtfyNotifier
import uuid
import atexit
import os
import threading
from core import health

from tracking.signal_tracker import SignalTracker
from tracking.backtest_evaluator import evaluate_pending_signals

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(name)s | %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('trader_engine.log', encoding='utf-8')
    ],
    force=True
)

logger = logging.getLogger(__name__)


class LiveTradingEngine:
    """
    Live trading engine with continuous scanning
    """

    def __init__(self, telegram_token: str = None, telegram_chat_id: str = None,
                 ntfy_channel: str = None, scan_interval: int = 900, min_confidence: float = 0.82):
        """
        Initialize live trading engine

        Args:
            telegram_token: Telegram bot token
            telegram_chat_id: Telegram chat/channel ID
            ntfy_channel: NTFY.sh channel name (auto-generated if not provided)
            scan_interval: Seconds between scans (default 15 min)
            min_confidence: Minimum pattern confidence threshold
        """
        self.scanner = MultiAssetScanner()
        self.recognizer = PatternRecognizer()
        self.consensus = SignalConsensus(min_confidence=min_confidence, min_votes=2)

        # Telegram setup
        telegram_enabled = telegram_token and telegram_chat_id
        self.telegram_notifier = TelegramNotifier(
            bot_token=telegram_token or "",
            chat_id=telegram_chat_id or "",
            enabled=telegram_enabled
        )

        # NTFY setup (default if no Telegram)
        if ntfy_channel is None and not telegram_enabled:
            # Fester Kanal (kein Zufall mehr, sonst hoert nie jemand zu)
            ntfy_channel = health.get_channel() or None

        ntfy_enabled = ntfy_channel is not None
        self.ntfy_notifier = NtfyNotifier(
            channel=ntfy_channel or "",
            enabled=ntfy_enabled
        )

        # Use primary notifier (prefer NTFY if available, else Telegram)
        self.notifier = self.ntfy_notifier if ntfy_enabled else self.telegram_notifier

        self.scan_interval = scan_interval
        self.scan_count = 0
        self.signal_count = 0
        self.last_scan = None
        self.scan_ok = False
        self.scan_error = ''
        self.last_market_data = None
        self.tracker = SignalTracker()

        logger.info("="*80)
        logger.info("SUPER TRADER ENGINE - LIVE MODE")
        logger.info("="*80)
        logger.info(f"Scan Interval: {scan_interval}s ({scan_interval//60}m)")
        logger.info(f"Min Confidence: {min_confidence*100:.0f}%")
        logger.info(f"Telegram: {'ENABLED' if telegram_enabled else 'DISABLED'}")
        if ntfy_enabled:
            logger.info(f"NTFY: ENABLED")
            logger.info(f"  Subscribe: {self.ntfy_notifier.get_subscribe_url()}")
        logger.info("="*80)

    def scan_markets(self) -> list:
        """
        Scan all markets and generate signals
        Returns: List of generated signals
        """
        logger.info("\n" + "-"*80)
        logger.info(f"SCAN #{self.scan_count + 1} - {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
        logger.info("-"*80)

        self.scan_ok = False
        try:
            # Fetch market data
            logger.info("Fetching market data...")
            market_data = self.scanner.scan_all_assets()
            self.last_market_data = market_data

            if not market_data:
                logger.warning("No market data fetched")
                self.scan_error = "Keine Marktdaten erhalten"
                return []

            # Process patterns and generate signals
            signals = []
            asset_count = 0

            for symbol, timeframes in market_data.items():
                for timeframe, df in timeframes.items():
                    if df is None or len(df) < 30:
                        continue

                    asset_count += 1
                    patterns = self.recognizer.find_all_patterns(df)
                    signal = self.consensus.generate_consensus_signal(df, patterns)

                    if signal:
                        # Set symbol and timeframe directly in signal dict
                        signal['symbol'] = symbol
                        signal['timeframe'] = timeframe

                        # Approximate planned hold duration based on timeframe
                        # Daytrading vs Swingtrading estimation
                        tf_lower = timeframe.lower()
                        if tf_lower in ['1m', '5m', '15m']:
                            signal['planned_hold'] = 'Daytrading (wenige Minuten bis Stunden)'
                        elif tf_lower in ['30m', '1h', '2h', '4h']:
                            signal['planned_hold'] = 'Daytrading / Swing (einige Stunden bis 1 Tag)'
                        elif tf_lower in ['1d', 'd', '1w', 'w']:
                            signal['planned_hold'] = 'Swingtrading (mehrere Tage bis Wochen)'
                        else:
                            signal['planned_hold'] = f'Basierend auf {timeframe}'

                        signals.append(signal)

            # Sort by confidence
            signals_sorted = sorted(signals, key=lambda s: (s['confidence'], s['num_votes']), reverse=True)

            # Statistics
            long_count = len([s for s in signals_sorted if s['direction'] == 'LONG'])
            short_count = len([s for s in signals_sorted if s['direction'] == 'SHORT'])
            total = long_count + short_count

            logger.info(f"\nAssets scanned: {asset_count}")
            logger.info(f"Signals generated: {total}")
            if total > 0:
                logger.info(f"  LONG:  {long_count} ({long_count*100.0/total:.1f}%)")
                logger.info(f"  SHORT: {short_count} ({short_count*100.0/total:.1f}%)")
                logger.info(f"  Avg Confidence: {sum([s['confidence'] for s in signals_sorted])/total*100:.1f}%")

            if asset_count == 0:
                self.scan_error = "Keine auswertbaren Assets (alle Datenabrufe fehlgeschlagen)"
                return []

            self.scan_count += 1
            self.last_scan = datetime.now(timezone.utc)
            self.scan_ok = True

            return signals_sorted

        except Exception as e:
            logger.error(f"Error during scan: {e}", exc_info=True)
            self.scan_error = f"{type(e).__name__}: {e}"
            return []

    def process_signals(self, signals: list) -> int:
        """
        Process signals and send notifications
        Returns: Number of signals processed
        """
        if not signals:
            logger.info("No new signals to process")
            return 0

        processed = 0

        # Send top signals
        for i, signal in enumerate(signals[:10], 1):  # Top 10 signals
            try:
                sym = str(signal['symbol']).split('\n')[0]
                timeframe = str(signal['timeframe']).split('\n')[0]

                logger.info(f"\n[Signal {i}] {signal['direction']:5} | {sym:15} | {timeframe:5} @ {signal['confidence']*100:.1f}%")

                # Send to Telegram if enabled
                if self.notifier.enabled:
                    success = self.notifier.send_signal(signal)
                    if success:
                        processed += 1
                        self.tracker.log_signal(signal)
                else:
                    # Console output only
                    logger.info(f"  Entry:  {signal['entry']}")
                    logger.info(f"  Stop:   {signal['stop_loss']}")
                    logger.info(f"  Target: {signal['target_3']}")
                    logger.info(f"  R:R:    1:{signal['risk_reward_ratio']:.2f}")
                    processed += 1
                    self.tracker.log_signal(signal)

            except Exception as e:
                logger.error(f"Error processing signal: {e}")

        self.signal_count += processed
        return processed

    SCAN_TIMEOUT = 600      # Sekunden, danach gilt der Scan als haengend
    HEARTBEAT_EVERY = 30    # Sekunden

    def _alert(self, title, msg, priority='high', tags='warning'):
        health.send_alert(title, msg, priority=priority, tags=tags)

    def _scan_guarded(self):
        """Scan in eigenem Thread; Heartbeat laeuft weiter. Haengt er, wird neu gestartet."""
        result = {}

        def worker():
            result['signals'] = self.scan_markets()

        t = threading.Thread(target=worker, daemon=True)
        t0 = time.time()
        t.start()
        while t.is_alive():
            t.join(self.HEARTBEAT_EVERY)
            health.write_heartbeat(state='scanning', scan_count=self.scan_count)
            if t.is_alive() and time.time() - t0 > self.SCAN_TIMEOUT:
                logger.error(f"Scan haengt seit {self.SCAN_TIMEOUT}s - Engine wird neu gestartet")
                self._alert("Engine: Scan haengt",
                            f"Ein Scan laeuft seit ueber {self.SCAN_TIMEOUT // 60} Min. "
                            "Engine wird automatisch neu gestartet.")
                os._exit(1)
        return result.get('signals', [])

    def _sleep_with_heartbeat(self, seconds):
        end = time.time() + seconds
        while True:
            left = end - time.time()
            if left <= 0:
                return
            health.write_heartbeat(state='sleeping', scan_count=self.scan_count,
                                   next_scan_ts=end)
            time.sleep(min(self.HEARTBEAT_EVERY, left))

    def run_continuous(self):
        """
        Run engine continuously
        """
        if not health.acquire_lock():
            logger.error(f"Engine laeuft bereits (PID {health.read_lock_pid()}) - zweiter Start abgebrochen")
            sys.exit(3)
        atexit.register(health.release_lock)

        logger.info("\n" + "=" * 80)
        logger.info("STARTING CONTINUOUS SCANNING")
        logger.info("=" * 80 + "\n")

        health.write_heartbeat(state='starting', scan_count=0, consecutive_failures=0,
                               started_ts=time.time())

        if self.notifier.enabled:
            if not self.notifier.test_connection():
                logger.warning(f"{self.notifier.__class__.__name__} connection test failed - continuing anyway")
        self._alert("Engine gestartet",
                    f"Trader Engine laeuft (PID {os.getpid()}), Intervall {self.scan_interval // 60} Min.",
                    priority='default', tags='white_check_mark')

        fails = 0
        alerted = False
        last_daily = time.time()

        try:
            while True:
                scan_start = time.time()

                signals = self._scan_guarded()

                if self.scan_ok:
                    if alerted:
                        self._alert("Engine: Scans laufen wieder",
                                    f"Nach {fails} fehlgeschlagenen Scans funktioniert alles wieder.",
                                    priority='default', tags='white_check_mark')
                    fails = 0
                    alerted = False
                    health.write_heartbeat(consecutive_failures=0, last_ok_ts=time.time())
                else:
                    fails += 1
                    health.write_heartbeat(consecutive_failures=fails)
                    if fails == 2 or (fails > 2 and fails % 6 == 0):
                        alerted = True
                        self._alert("Engine: Scans schlagen fehl",
                                    f"{fails} Scans in Folge ohne brauchbare Daten.\n"
                                    f"Letzter Fehler: {self.scan_error}")

                if signals:
                    processed = self.process_signals(signals)
                    logger.info(f"\nProcessed: {processed} signals sent")
                    try:
                        evaluate_pending_signals(market_data=self.last_market_data)  # Backtest & track trades
                    except Exception as e:
                        logger.error(f"Signal-Tracking fehlgeschlagen (Engine laeuft weiter): {e}", exc_info=True)

                # Taegliche Lebensmeldung
                if time.time() - last_daily >= 86400:
                    last_daily = time.time()
                    self._alert("Engine laeuft (Tagesmeldung)",
                                f"{self.scan_count} Scans, {self.signal_count} Signale seit Start.",
                                priority='low', tags='information_source')

                elapsed = time.time() - scan_start
                sleep_time = max(0, self.scan_interval - elapsed)
                logger.info(f"\nScan completed in {elapsed:.1f}s")
                logger.info(f"Next scan in {sleep_time:.0f}s")
                logger.info(f"Stats: {self.scan_count} scans, {self.signal_count} signals")

                self._sleep_with_heartbeat(sleep_time)

        except KeyboardInterrupt:
            logger.info("ENGINE STOPPED BY USER")
            logger.info(f"Total Scans: {self.scan_count}, Total Signals: {self.signal_count}")
            self._alert("Engine gestoppt", "Manuell beendet.", priority='default', tags='stop_sign')

        except Exception as e:
            logger.error(f"Fatal error: {e}", exc_info=True)
            self._alert("Engine: Absturz",
                        f"{type(e).__name__}: {str(e)[:300]}\nAutomatischer Neustart folgt.")
            sys.exit(1)

    def run_once(self):
        """
        Run single scan (testing mode)
        """
        logger.info("\n" + "="*80)
        logger.info("SINGLE SCAN MODE (testing)")
        logger.info("="*80 + "\n")

        signals = self.scan_markets()
        if signals:
            self.process_signals(signals)


def main():
    parser = argparse.ArgumentParser(
        description='Super Trader Engine - Live Trading Signal Generator'
    )

    parser.add_argument(
        'command',
        choices=['start', 'test', 'once'],
        help='start=continuous mode, test=check connections, once=single scan'
    )

    parser.add_argument(
        '--telegram-token',
        help='Telegram bot token',
        default=None
    )

    parser.add_argument(
        '--telegram-chat',
        help='Telegram chat/channel ID',
        default=None
    )

    parser.add_argument(
        '--ntfy-channel',
        help='NTFY.sh channel name (auto-generated if not provided)',
        default=None
    )

    parser.add_argument(
        '--interval',
        type=int,
        default=900,
        help='Scan interval in seconds (default 900 = 15 min)'
    )

    parser.add_argument(
        '--confidence',
        type=float,
        default=0.82,
        help='Minimum confidence threshold (default 0.82)'
    )

    args = parser.parse_args()

    # Create engine
    engine = LiveTradingEngine(
        telegram_token=args.telegram_token,
        telegram_chat_id=args.telegram_chat,
        ntfy_channel=args.ntfy_channel,
        scan_interval=args.interval,
        min_confidence=args.confidence
    )

    # Execute command
    if args.command == 'start':
        engine.run_continuous()
    elif args.command == 'test':
        logger.info("Testing notifier connection...")
        if engine.notifier.enabled:
            engine.notifier.test_connection()
        else:
            logger.info("Notifier not configured")
    elif args.command == 'once':
        engine.run_once()


if __name__ == '__main__':
    main()
