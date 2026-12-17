#!/usr/bin/env python
"""
Continuous Trading Signal Scanner
Läuft dauerhaft und scannt alle X Minuten alle Asset-Klassen nach Signalen.
Sendet alle gefundenen Signale über den NTFY-Kanal.
"""

import sys
import os
import time
import logging
import signal as signal_module
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
ENGINE_ROOT = PROJECT_ROOT / "projects" / "engine"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(ENGINE_ROOT))

from core_engine.core import health
from core_engine.core.health import release_lock, write_heartbeat

# Logging
log_setup = logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(name)s | %(message)s',
    handlers=[logging.StreamHandler()],
    force=True
)
try:
    from logging import FileHandler
    log_setup.handlers.append(FileHandler('continuous_scanner.log', encoding='utf-8'))
except Exception:
    pass
logger = logging.getLogger("continuous_scanner")

# --- Konfiguration ---
SCAN_INTERVAL_MINUTES = 30  # Alle 30 Minuten einen Scan
SCAN_INTERVAL_SECONDS = SCAN_INTERVAL_MINUTES * 60

running = True


def handle_shutdown(signum, frame):
    global running
    logger.info("🛑 Shutdown-Signal empfangen - Scanner wird gestoppt...")
    running = False


signal_module.signal(signal_module.SIGINT, handle_shutdown)
signal_module.signal(signal_module.SIGTERM, handle_shutdown)


def run_scan():
    """Führt einen einzelnen Scan durch und gibt die Signale zurück."""
    try:
        from signal_generator import scan_asset_class, STRATEGY_CONFIG
        from core_engine.analysis.asset_scanner import MultiAssetScanner

        scanner = MultiAssetScanner(alpha_vantage_key=None)
        health.acquire_lock()

        all_signals = []
        all_assets = scanner.get_all_assets()

        for asset_class in ['CRYPTO', 'STOCK', 'COMMODITY']:  # FOREX aus: kein Test bestanden
            symbols = all_assets.get(asset_class, [])
            if not symbols:
                continue
            signals = scan_asset_class(asset_class, symbols, scanner)
            all_signals.extend(signals)

        # Signale senden
        from signal_generator import send_signal
        if all_signals:
            all_signals.sort(key=lambda s: s.get('confidence', 0), reverse=True)
            for signal in all_signals[:10]:
                send_signal(signal)

        return all_signals

    except Exception as e:
        logger.error(f"Scan-Fehler: {e}", exc_info=True)
        return []
    finally:
        try:
            release_lock()
        except Exception:
            pass


def main():
    global running

    logger.info("=" * 70)
    logger.info("🔄 CONTINUOUS TRADING SIGNAL SCANNER")
    logger.info("=" * 70)
    logger.info(f"Scan-Intervall: {SCAN_INTERVAL_MINUTES} Minuten")
    logger.info(f"NTFY-Kanal: omniroute-signals-7bbb5583")
    logger.info(f"Startzeit: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("Drücken Sie Strg+C zum Stoppen")
    logger.info("=" * 70)

    while running:
        try:
            logger.info(f"\n📡 Starte Scan um {datetime.now().strftime('%H:%M:%S')}")
            signals = run_scan()

            if signals:
                logger.info(f"✅ {len(signals)} Signal(e) gefunden und gesendet")
            else:
                logger.info("⚠️ Keine Signale in diesem Scan")

        except Exception as e:
            logger.error(f"Fehler im Hauptloop: {e}")

        # Heartbeat schreiben
        try:
            write_heartbeat(state='scanning', last_scan=datetime.now().isoformat())
        except Exception:
            pass

        # Warten bis zum nächsten Scan
        if running:
            logger.info(f"⏳ Nächster Scan in {SCAN_INTERVAL_MINUTES} Minuten...")
            # In kleinen Schritten warten, damit Strg+C schnell reagiert
            for _ in range(SCAN_INTERVAL_SECONDS):
                if not running:
                    break
                time.sleep(1)

    logger.info("✅ Scanner gestoppt")
    try:
        write_heartbeat(state='stopped', last_scan=datetime.now().isoformat())
    except Exception:
        pass


if __name__ == "__main__":
    main()
