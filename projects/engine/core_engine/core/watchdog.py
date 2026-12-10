#!/usr/bin/env python
"""
Super Trader Engine - Watchdog
Prueft das Lebenszeichen (heartbeat.json) der Engine, nicht mehr nur Logdateien.
- Engine tot       -> Neustart (wenn kein Service sie neu startet) + Alarm
- Engine haengt    -> Prozess beenden, Service startet neu + Alarm
- Wieder gesund    -> Entwarnung
Alarme gehen auf den festen ntfy-Kanal (derselbe wie die Signale).
"""

import os
import sys
import time
import logging
import subprocess
from datetime import datetime
from pathlib import Path

import psutil

# Add engine/core to path
ENGINE_CORE = Path(__file__).parent
sys.path.insert(0, str(ENGINE_CORE))

import health

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('watchdog.log', encoding='utf-8')
    ],
    force=True
)
logger = logging.getLogger(__name__)

STALE_AFTER = 180        # s ohne Heartbeat = haengt (Engine schreibt alle 30 s)
DEAD_GRACE_CHECKS = 2    # so viele Checks "tot" abwarten, bevor gehandelt wird
ALERT_COOLDOWN = 1800    # s zwischen gleichen Alarmen
WATCHDOG_LOCK = ENGINE_CORE.parent / 'watchdog.lock'


def _service_running():
    for proc in psutil.process_iter(['pid', 'cmdline']):
        try:
            cmd = ' '.join(proc.info['cmdline'] or [])
            if 'engine_service.py' in cmd:
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return False


class EngineWatchdog:
    def __init__(self, check_interval=60):
        self.check_interval = check_interval
        self.project_dir = Path(__file__).parent
        self.dead_checks = 0
        self.problem = None          # None | 'dead' | 'hung'
        self.last_alert = 0.0
        self.restart_times = []
        logger.info("=" * 80)
        logger.info("SUPER TRADER ENGINE - WATCHDOG")
        logger.info(f"Check alle {check_interval}s | Kanal: {health.get_channel()}")
        logger.info("=" * 80)

    # ---- Zustand ----
    def engine_state(self):
        pid = health.read_lock_pid()
        alive = health.pid_is_engine(pid) if pid else False
        hb = health.read_heartbeat()
        age = time.time() - hb['ts'] if hb and 'ts' in hb else None
        return alive, pid, age, hb

    def _is_process_actually_running(self, pid: int) -> bool:
        """Verifiziert, ob der Prozess tatsächlich läuft und cli.py ausführt (nicht nur Lock-File)."""
        if not psutil or not pid:
            return False
        try:
            proc = psutil.Process(pid)
            if not proc.is_running() or proc.status() == psutil.STATUS_ZOMBIE:
                return False
            cmd = ' '.join(proc.cmdline())
            return 'cli.py' in cmd
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.Error):
            return False

    # ---- Aktionen ----
    def alert(self, title, msg, priority='high', tags='warning', force=False):
        now = time.time()
        if not force and now - self.last_alert < ALERT_COOLDOWN:
            return
        self.last_alert = now
        health.send_alert(title, msg, priority=priority, tags=tags)

    def kill_engine(self, pid):
        try:
            p = psutil.Process(pid)
            for c in p.children(recursive=True):
                c.kill()
            p.kill()
            logger.warning(f"Haengende Engine (PID {pid}) beendet")
        except Exception as e:
            logger.error(f"Konnte Engine nicht beenden: {e}")

    def start_engine(self):
        # Nie mehr als 3 Starts in 10 Minuten - sonst Crash-Schleife melden statt weiter zu starten
        now = time.time()
        self.restart_times = [t for t in self.restart_times if now - t < 600]
        if len(self.restart_times) >= 3:
            logger.error("Zu viele Neustarts in 10 Minuten - Watchdog startet nicht erneut")
            self.alert("Watchdog: Neustart-Schleife",
                       "Die Engine startet nicht dauerhaft (3 Versuche in 10 Min.). Bitte manuell pruefen.",
                       force=True)
            return False
        script = ENGINE_CORE.parent / 'scripts' / 'start_engine.bat'
        if not script.exists():
            logger.error(f"Startskript fehlt: {script}")
            return False
        self.restart_times.append(now)
        subprocess.Popen(['cmd', '/c', str(script)], cwd=str(ENGINE_CORE.parent.parent),
                         creationflags=getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0))
        logger.info("start_engine.bat gestartet")
        return True

    # ---- Pruefung ----
    def check_health(self):
        alive, pid, age, hb = self.engine_state()
        stamp = datetime.now().strftime('%H:%M:%S')

        # Haengt: Prozess da, aber Heartbeat alt
        if alive and age is not None and age > STALE_AFTER:
            logger.error(f"Check: Engine PID {pid} haengt (Heartbeat {age:.0f}s alt)")
            self.problem = 'hung'
            self.alert("Engine haengt",
                       f"Kein Lebenszeichen seit {age / 60:.0f} Min. ({stamp}). Prozess wird beendet und neu gestartet.")
            self.kill_engine(pid)
            time.sleep(5)
            if not _service_running():
                self.start_engine()
            return False

        # Falsch-positiver Lock-File Check: Prozess nicht mehr da, aber Lock besteht
        if alive and not self._is_process_actually_running(pid):
            logger.warning(f"Lock-File existiert (PID {pid}), aber Prozess läuft nicht mehr (cli.py nicht in cmdline). Bereinige Lock.")
            try:
                from health import LOCK_FILE
                if LOCK_FILE.exists():
                    LOCK_FILE.unlink()
                    logger.info("Stale lock file entfernt")
            except Exception as e:
                logger.error(f"Konnte stale lock nicht entfernen: {e}")
            alive = False

        # Gesund
        if alive:
            if self.problem:
                health.send_alert("Engine wieder gesund",
                                  f"Engine laeuft wieder (PID {pid}, {stamp}).",
                                  priority='default', tags='white_check_mark')
                self.problem = None
            self.dead_checks = 0
            info = f"state={hb.get('state')} scans={hb.get('scan_count')} fails={hb.get('consecutive_failures')}" if hb else ''
            logger.info(f"Check: OK (PID {pid}, Heartbeat {age:.0f}s alt) {info}")
            return True

        # Tot
        self.dead_checks += 1
        logger.warning(f"Check: Engine laeuft nicht ({self.dead_checks}/{DEAD_GRACE_CHECKS})")
        if self.dead_checks < DEAD_GRACE_CHECKS:
            return False

        self.problem = 'dead'
        if _service_running():
            # Service startet selbst neu (mit Backoff) - nur melden
            self.alert("Engine ausgefallen",
                       f"Engine laeuft nicht ({stamp}). Der Service versucht den Neustart.")
        else:
            self.alert("Engine ausgefallen",
                       f"Engine und Service sind beendet ({stamp}). Watchdog startet neu.")
            self.start_engine()
        return False

    def run(self):
        # Nur ein Watchdog
        try:
            old = int(WATCHDOG_LOCK.read_text().strip())
            if old != os.getpid() and psutil.pid_exists(old) and 'watchdog.py' in ' '.join(psutil.Process(old).cmdline()):
                logger.error(f"Watchdog laeuft bereits (PID {old}) - Abbruch")
                sys.exit(3)
        except (FileNotFoundError, ValueError, psutil.Error):
            pass
        WATCHDOG_LOCK.write_text(str(os.getpid()))

        logger.info("Watchdog gestartet")
        while True:
            try:
                self.check_health()
            except Exception as e:
                logger.error(f"Fehler im Health-Check: {e}", exc_info=True)
            time.sleep(self.check_interval)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Super Trader Engine Watchdog')
    parser.add_argument('--channel', default=None, help='(veraltet) Kanal kommt jetzt aus health.py / NTFY_CHANNEL')
    parser.add_argument('--interval', type=int, default=60, help='Sekunden zwischen Checks (Standard 60)')
    args = parser.parse_args()
    try:
        EngineWatchdog(check_interval=args.interval).run()
    except KeyboardInterrupt:
        logger.info("Watchdog stopped by user")
        sys.exit(0)
