"""
Signal Tracker & Backtesting Log

Logs every sent signal and tracks performance over time.
Writes to signal_log.jsonl in the project root.

Usage:
    from signal_tracker import SignalTracker
    tracker = SignalTracker()
    tracker.log_signal(signal_dict)
    tracker.get_stats()  # Summary of performance
"""

import json
import os
import logging
from datetime import datetime, timedelta
from typing import Dict, List
from pathlib import Path

logger = logging.getLogger(__name__)

# Signal log should be in project root, not in tracking subdirectory
SIGNAL_LOG = Path(__file__).parent.parent / 'signal_log.jsonl'

# Deduplication: seconds to wait before allowing same symbol+direction again
DEDUP_WINDOW_SECONDS = 3600  # 1 hour


class SignalTracker:
    """Tracks sent signals and calculates win/loss stats"""

    def __init__(self, log_file: Path = SIGNAL_LOG):
        self.log_file = log_file
        self.ensure_log_exists()
        # In-memory cache for current session stats
        self.session_stats = {
            'total_signals': 0,
            'by_direction': {'LONG': 0, 'SHORT': 0},
            'wins': 0,
            'losses': 0,
            'unknown': 0,
            'by_symbol': {},
        }
        # In-memory dedup cache: {(symbol, direction): last_logged_timestamp}
        self._dedup_cache = {}

    def ensure_log_exists(self):
        """Create log file with header if it doesn't exist"""
        if not self.log_file.exists():
            try:
                self.log_file.write_text('')
                logger.info(f"Signal log initialized: {self.log_file}")
            except Exception as e:
                logger.warning(f"Could not create signal log: {e}")

    def _is_duplicate(self, symbol: str, direction: str) -> bool:
        """Check if this symbol+direction was logged recently"""
        key = (symbol, direction)
        now = datetime.utcnow()
        if key in self._dedup_cache:
            last_logged = self._dedup_cache[key]
            if (now - last_logged).total_seconds() < DEDUP_WINDOW_SECONDS:
                return True
        self._dedup_cache[key] = now
        return False

    def log_signal(self, signal: Dict, outcome: str = None, notes: str = None) -> bool:
        """
        Log a sent signal with optional outcome.
        Returns True if logged, False if deduplicated (suppressed).

        Args:
            signal: The signal dict as sent
            outcome: 'win', 'loss', 'unknown' - set later when trade closes
            notes: Free text notes
        """
        symbol = str(signal.get('symbol', 'UNKNOWN')).split('\n')[0]
        direction = signal.get('direction', 'UNKNOWN')

        # Deduplication check
        if self._is_duplicate(symbol, direction):
            logger.info(f"Deduplicated signal: {symbol} {direction} (within {DEDUP_WINDOW_SECONDS//60} min window)")
            return False

        entry = {
            'timestamp': datetime.utcnow().isoformat(),
            'symbol': symbol,
            'direction': direction,
            'timeframe': signal.get('timeframe', ''),
            'planned_hold': signal.get('planned_hold', ''),
            'entry': signal.get('entry', 0),
            'stop_loss': signal.get('stop_loss', 0),
            'target_1': signal.get('target_1', 0),
            'target_2': signal.get('target_2', 0),
            'target_3': signal.get('target_3', 0),
            'confidence': signal.get('confidence', 0),
            'num_votes': signal.get('num_votes', 0),
            'risk_reward_ratio': signal.get('risk_reward_ratio', 0),
            'patterns_voted': [p.get('type', '') for p in signal.get('patterns_voted', [])],
            'outcome': outcome,  # None = pending, 'win'/'loss'/'unknown' = resolved
            'notes': notes or '',
        }

        try:
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(entry, ensure_ascii=False) + '\n')
            logger.debug(f"Signal logged: {entry['symbol']} {entry['direction']}")
        except Exception as e:
            logger.error(f"Failed to log signal: {e}")
        return True

    def mark_outcome(self, symbol: str, direction: str, outcome: str, notes: str = None):
        """
        Mark the outcome of a signal after trade closure.

        Updates the most recent pending entry for this symbol+direction combo.
        """
        if not self.log_file.exists():
            logger.warning("Signal log does not exist")
            return

        # Read all entries
        entries = []
        try:
            with open(self.log_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            entries.append(json.loads(line))
                        except json.JSONDecodeError:
                            pass
        except Exception as e:
            logger.error(f"Failed to read signal log: {e}")
            return

        # Find and update the most recent pending entry for this symbol+direction
        updated = False
        for i in range(len(entries) - 1, -1, -1):
            entry = entries[i]
            if (entry['symbol'] == symbol and
                    entry['direction'] == direction and
                    entry['outcome'] is None):
                entry['outcome'] = outcome
                entry['outcome_timestamp'] = datetime.utcnow().isoformat()
                if notes:
                    entry['notes'] = notes
                updated = True
                logger.info(f"Outcome marked for {symbol} {direction}: {outcome}")
                break

        if not updated:
            logger.debug(f"No pending signal found for {symbol} {direction}")

        # Rewrite file
        try:
            with open(self.log_file, 'w', encoding='utf-8') as f:
                for entry in entries:
                    f.write(json.dumps(entry, ensure_ascii=False) + '\n')
        except Exception as e:
            logger.error(f"Failed to write signal log: {e}")

    def get_stats(self) -> Dict:
        """Calculate statistics from the signal log"""
        if not self.log_file.exists():
            return {'total': 0, 'message': 'No log file found'}

        entries = []
        try:
            with open(self.log_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            entries.append(json.loads(line))
                        except json.JSONDecodeError:
                            pass
        except Exception as e:
            return {'total': 0, 'message': f'Error reading log: {e}'}

        if not entries:
            return {'total': 0, 'message': 'Log file empty'}

        total = len(entries)
        by_direction = {'LONG': 0, 'SHORT': 0}
        wins = 0
        losses = 0
        unknown = 0
        by_symbol = {}

        for entry in entries:
            direction = entry.get('direction', 'UNKNOWN')
            symbol = entry.get('symbol', 'UNKNOWN')
            outcome = entry.get('outcome')

            by_direction[direction] = by_direction.get(direction, 0) + 1

            if outcome == 'win':
                wins += 1
            elif outcome == 'loss':
                losses += 1
            else:
                unknown += 1

            by_symbol[symbol] = by_symbol.get(symbol, {'LONG': {'total': 0, 'wins': 0, 'losses': 0, 'unknown': 0},
                                                           'SHORT': {'total': 0, 'wins': 0, 'losses': 0, 'unknown': 0}})
            if direction in by_symbol[symbol]:
                by_symbol[symbol][direction]['total'] += 1
                if outcome == 'win':
                    by_symbol[symbol][direction]['wins'] += 1
                elif outcome == 'loss':
                    by_symbol[symbol][direction]['losses'] += 1
                else:
                    by_symbol[symbol][direction]['unknown'] += 1

        win_rate = (wins / total * 100) if total > 0 else 0

        return {
            'total': total,
            'wins': wins,
            'losses': losses,
            'unknown': unknown,
            'win_rate_percent': round(win_rate, 2),
            'by_direction': {
                'LONG': {'total': by_direction.get('LONG', 0), 'wins': sum(1 for e in entries if e.get('outcome') == 'win' and e.get('direction') == 'LONG'),
                         'losses': sum(1 for e in entries if e.get('outcome') == 'loss' and e.get('direction') == 'LONG')},
                'SHORT': {'total': by_direction.get('SHORT', 0), 'wins': sum(1 for e in entries if e.get('outcome') == 'win' and e.get('direction') == 'SHORT'),
                          'losses': sum(1 for e in entries if e.get('outcome') == 'loss' and e.get('direction') == 'SHORT')}},
            'by_symbol': by_symbol,
        }

    def get_pending(self) -> List[Dict]:
        """Get all pending (unresolved) signals"""
        if not self.log_file.exists():
            return []

        entries = []
        try:
            with open(self.log_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            entry = json.loads(line)
                            if entry.get('outcome') is None:
                                entries.append(entry)
                        except json.JSONDecodeError:
                            pass
        except Exception as e:
            logger.error(f"Failed to read pending signals: {e}")

        return entries