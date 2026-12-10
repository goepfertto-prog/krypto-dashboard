"""
Super Trader Engine - Service Wrapper
Haelt die Engine am Laufen: Neustart mit Backoff, Alarm bei jedem Absturz,
Erkennung von Crash-Schleifen. Exit-Code 3 der Engine = "laeuft schon" -> Service beendet sich.
"""

import os
import sys
import time
import subprocess
import logging
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

# Projekt-Root und core-Verzeichnis auf den Pfad legen, damit die Engine als Modul startet.
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from . import health
except ImportError:
    import health

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('engine_service.log', encoding='utf-8')
    ],
    force=True
)
logger = logging.getLogger(__name__)

EXIT_ALREADY_RUNNING = 3
BACKOFF_MIN = 10
BACKOFF_MAX = 300
HEALTHY_UPTIME = 600      # ab dieser Laufzeit gilt ein Lauf als "gesund" -> Backoff zuruecksetzen
CRASHLOOP_AFTER = 5       # so viele schnelle Abstuerze in Folge -> Sonderalarm


def _now():
    return datetime.now(timezone.utc)


class EngineService:
    def __init__(self):
        self.process = None
        self.restart_count = 0

    def _run_engine_once(self):
        """Startet die Engine, wartet bis sie endet. Gibt (returncode, uptime_s, letzte_zeilen) zurueck."""
        env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
        core_engine_dir = Path(__file__).resolve().parent.parent
        self.process = subprocess.Popen(
            [sys.executable, 'core/cli.py', 'start'],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8',
            errors='replace',
            bufsize=65536,
            env=env,
            cwd=str(core_engine_dir),
        )
        logger.info(f"Engine started (PID: {self.process.pid})")
        started = _now()
        tail = deque(maxlen=15)
        for line in self.process.stdout:   # Pipe leerlesen, sonst blockiert die Engine
            tail.append(line.rstrip())
        rc = self.process.wait()
        uptime = (_now() - started).total_seconds()
        return rc, uptime, list(tail)

    def run_with_restart(self, max_restarts=None):
        """Endlosschleife mit Backoff. max_restarts wird nur noch als Obergrenze respektiert, wenn > 0 und klein."""
        logger.info("=" * 80)
        logger.info("SUPER TRADER ENGINE SERVICE - AUTO-RESTART MODE")
        logger.info("=" * 80)

        backoff = BACKOFF_MIN
        quick_crashes = 0
        crashloop_alerted = False

        while True:
            self.restart_count += 1
            logger.info(f"--- Starting engine (start #{self.restart_count}) ---")

            try:
                rc, uptime, tail = self._run_engine_once()
            except KeyboardInterrupt:
                logger.info("Service stopped by user")
                if self.process and self.process.poll() is None:
                    self.process.terminate()
                return 0
            except Exception as e:
                rc, uptime, tail = -1, 0.0, [f"Service konnte Engine nicht starten: {e}"]

            if rc == EXIT_ALREADY_RUNNING:
                logger.warning("Engine laeuft bereits (andere Instanz) - Service beendet sich")
                return EXIT_ALREADY_RUNNING

            logger.warning(f"Engine process ended with code {rc} (uptime: {uptime:.0f}s)")

            if uptime >= HEALTHY_UPTIME:
                backoff = BACKOFF_MIN
                quick_crashes = 0
                crashloop_alerted = False
            else:
                quick_crashes += 1

            last = "\n".join(tail[-8:]) if tail else "(keine Ausgabe)"
            if quick_crashes >= CRASHLOOP_AFTER:
                if not crashloop_alerted:
                    crashloop_alerted = True
                    health.send_alert("Engine: Crash-Schleife",
                                      f"{quick_crashes} Abstuerze in Folge (Code {rc}, Laufzeit {uptime:.0f}s).\n"
                                      f"Neustart nur noch alle {BACKOFF_MAX // 60} Min. Bitte pruefen.\n\n{last}")
            else:
                health.send_alert("Engine abgestuerzt",
                                  f"Exit-Code {rc} nach {uptime:.0f}s. Neustart in {backoff}s.\n\n{last}")

            logger.info(f"Restarting in {backoff}s...")
            try:
                time.sleep(backoff)
            except KeyboardInterrupt:
                return 0
            backoff = min(BACKOFF_MAX, backoff * 2)

    def start(self):
        """Einmaliger Lauf ohne Neustart."""
        rc, uptime, tail = self._run_engine_once()
        logger.warning(f"Engine process ended with code {rc} (uptime: {uptime:.0f}s)")
        return rc == 0


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='Super Trader Engine Service')
    parser.add_argument('--mode', choices=['continuous', 'restart'], default='restart',
                        help='continuous=einmal laufen, restart=mit Auto-Neustart (Standard)')
    parser.add_argument('--max-restarts', type=int, default=0,
                        help='(veraltet, wird ignoriert - der Service startet unbegrenzt neu)')
    args = parser.parse_args()

    service = EngineService()
    if args.mode == 'continuous':
        sys.exit(0 if service.start() else 1)
    sys.exit(service.run_with_restart())
