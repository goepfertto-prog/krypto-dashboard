"""
Backtest & Performance Evaluator

Prüft offene Signale im Signal-Log (signal_log.jsonl) gegen die aktuellen Marktdaten (oder historische Kursdaten),
ob Target 3 (Take Profit) oder Stop Loss zuerst erreicht wurde.
Aktualisiert den Status im Log auf 'win', 'loss' oder belässt sie als 'unknown' / 'pending'.

Ausführen:
    python backtest_evaluator.py
"""

import sys
import logging
from pathlib import Path

from ..core.health import get_channel, send_alert  # might not be needed but keeping for reference
# sys.path insertion no longer needed with proper package structure
from .signal_tracker import SignalTracker
from ..analysis.asset_scanner import MultiAssetScanner

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(message)s'
)
logger = logging.getLogger(__name__)


def evaluate_pending_signals(market_data=None):
    tracker = SignalTracker()
    pending = tracker.get_pending()

    if not pending:
        logger.info("Keine offenen Signale zum Backtesten vorhanden.")
        return

    logger.info(f"Gefunden: {len(pending)} offene Signale. Starte Überprüfung...")
    if market_data is None:
        scanner = MultiAssetScanner()
        market_data = scanner.scan_all_assets()

    evaluated_count = 0

    for signal in pending:
        symbol = signal['symbol']
        direction = signal['direction']
        entry = signal['entry']
        stop_loss = signal['stop_loss']
        target_3 = signal['target_3']
        timestamp_str = signal['timestamp']

        # Finde Asset-Daten
        df = None
        for sym, timeframes in market_data.items():
            if symbol in sym or sym in symbol:
                # Nimm z.B. 1h oder 4h
                for tf, data in timeframes.items():
                    if data is not None and not data.empty:
                        df = data
                        break
            if df is not None:
                break

        if df is None or df.empty:
            logger.debug(f"Keine aktuellen Kursdaten für {symbol} gefunden.")
            continue

        # Prüfe Kerzen nach dem Signal-Zeitpunkt (oder einfach die letzten Kerzen im DF)
        # Da wir den genauen Zeitpunkt im DataFrame matchen können oder die High/Low-Werte der jüngsten Kerzen prüfen:
        # Ein Trade gilt als Gewinner, wenn high >= target_3 (bei LONG) bzw. low <= target_3 (bei SHORT)
        # BEVOR der Stop-Loss berührt wurde (low <= stop_loss bei LONG, high >= stop_loss bei SHORT).

        recent_highs = df['high'].tail(15).values
        recent_lows = df['low'].tail(15).values
        recent_closes = df['close'].tail(15).values

        hit_win = False
        hit_loss = False
        outcome_notes = ""

        if direction == 'LONG':
            for h, l, c in zip(recent_highs, recent_lows, recent_closes):
                if l <= stop_loss:
                    hit_loss = True
                    break
                if h >= target_3:
                    hit_win = True
                    break
        else:  # SHORT
            for h, l, c in zip(recent_highs, recent_lows, recent_closes):
                if h >= stop_loss:
                    hit_loss = True
                    break
                if l <= target_3:
                    hit_win = True
                    break

        if hit_win:
            tracker.mark_outcome(symbol, direction, 'win', notes=f"TP (Target 3) erreicht bei Kursprüfung")
            evaluated_count += 1
            logger.info(f"✅ WIN: {symbol} {direction} (Entry: {entry}, TP: {target_3})")
        elif hit_loss:
            tracker.mark_outcome(symbol, direction, 'loss', notes=f"SL (Stop Loss) ausgelöst bei Kursprüfung")
            evaluated_count += 1
            logger.info(f"❌ LOSS: {symbol} {direction} (Entry: {entry}, SL: {stop_loss})")
        else:
            logger.debug(f"⏳ PENDING: {symbol} {direction} - weder TP noch SL erreicht in den letzten Kerzen.")

    logger.info(f"Backtest beendet. {evaluated_count} von {len(pending)} Signalen aufgelöst.")

    # Zeige aktuelle Gesamtstatistik
    stats = tracker.get_stats()
    logger.info("=" * 60)
    logger.info(f"📊 GESAMTSTATISTIK:")
    logger.info(f"  Total Signale: {stats['total']}")
    logger.info(f"  Wins: {stats['wins']} | Losses: {stats['losses']} | Pending/Unknown: {stats['unknown']}")
    logger.info(f"  Win-Rate: {stats['win_rate_percent']}%")
    logger.info("=" * 60)


if __name__ == '__main__':
    evaluate_pending_signals()
