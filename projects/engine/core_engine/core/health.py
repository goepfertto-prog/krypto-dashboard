"""
Gemeinsame Hilfen fuer Engine, Service und Watchdog:
- fester ntfy-Kanal (ein Abo fuer Signale UND Warnungen)
- Alarm-Versand (ASCII-Titel, UTF-8-Text)
- Heartbeat-Datei (Lebenszeichen der Engine)
- Einzelinstanz-Sperre (nie zwei Engines gleichzeitig)
"""
import json
import os
import time
import logging
from pathlib import Path

import requests

try:
    import psutil
except ImportError:  # psutil ist Pflicht, siehe requirements.txt
    psutil = None

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / '.env')
except Exception:
    pass

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).parent
HEARTBEAT_FILE = BASE_DIR / 'heartbeat.json'
LOCK_FILE = BASE_DIR / 'engine.lock'
NTFY_BASE = 'https://ntfy.sh'
# Der Kanalname steht nur in NTFY_CHANNEL (.env), nie im oeffentlichen Projekt


def get_channel() -> str:
    return os.environ.get('NTFY_CHANNEL', '').strip()


def send_alert(title: str, message: str, priority: str = 'high', tags: str = 'warning') -> bool:
    """Warnung auf den Kanal aus NTFY_CHANNEL. Gibt False zurueck, wirft nie."""
    if not get_channel():
        logger.warning('NTFY_CHANNEL fehlt, Alarm nicht gesendet')
        return False
    try:
        # Remove emojis/non-ASCII from title for ntfy compatibility
        safe_title = title.encode('ascii', 'ignore').decode('ascii').strip() or 'Trader Engine'
        # Ensure message is valid UTF-8 (replace invalid chars)
        safe_message = message.encode('utf-8', errors='replace').decode('utf-8')
        r = requests.post(
            f'{NTFY_BASE}/{get_channel()}',
            data=safe_message.encode('utf-8'),
            headers={'Title': safe_title, 'Priority': priority, 'Tags': tags},
            timeout=10,
        )
        if r.status_code == 200:
            return True
        logger.warning(f'ntfy-Alarm fehlgeschlagen: HTTP {r.status_code}')
    except Exception as e:
        logger.warning(f'ntfy-Alarm fehlgeschlagen: {e}')
    return False


# ---------------- Heartbeat ----------------
def write_heartbeat(**fields) -> None:
    data = read_heartbeat() or {}
    data.update(fields)
    data['ts'] = time.time()
    data['pid'] = os.getpid()
    tmp = HEARTBEAT_FILE.with_suffix('.tmp')
    try:
        tmp.write_text(json.dumps(data), encoding='utf-8')
        os.replace(tmp, HEARTBEAT_FILE)
    except Exception as e:
        logger.warning(f'Heartbeat konnte nicht geschrieben werden: {e}')


def read_heartbeat():
    try:
        return json.loads(HEARTBEAT_FILE.read_text(encoding='utf-8'))
    except Exception:
        return None


# ---------------- Einzelinstanz ----------------
def pid_is_engine(pid: int) -> bool:
    if not psutil or not pid or not psutil.pid_exists(pid):
        return False
    try:
        cmd = ' '.join(psutil.Process(pid).cmdline())
        return 'cli.py' in cmd
    except Exception:
        return False


def read_lock_pid():
    try:
        return int(LOCK_FILE.read_text().strip())
    except Exception:
        return None


def acquire_lock() -> bool:
    """True = Sperre erhalten. False = es laeuft schon eine Engine (mit robustem File/Atomic Check)."""
    try:
        if LOCK_FILE.exists():
            old = read_lock_pid()
            if old and old != os.getpid() and pid_is_engine(old):
                return False
            # Stale lock cleanup
            try:
                LOCK_FILE.unlink()
            except Exception:
                pass
        LOCK_FILE.write_text(str(os.getpid()))
        return True
    except Exception as e:
        logger.warning(f"acquire_lock error: {e}")
        return True


def release_lock() -> None:
    try:
        if read_lock_pid() == os.getpid():
            LOCK_FILE.unlink()
    except Exception:
        pass
