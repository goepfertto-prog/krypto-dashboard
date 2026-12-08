#!/usr/bin/env python
"""
Engine Healthcheck - Monitor if the engine is running and healthy
"""

import os
import sys
import json
import psutil
import logging
from datetime import datetime
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(message)s'
)
logger = logging.getLogger(__name__)

class EngineHealthcheck:
    """Check if Super Trader Engine is running and healthy"""

    def __init__(self):
        self.project_dir = Path(__file__).parent
        self.engine_log = self.project_dir / 'trader_engine.log'
        self.service_log = self.project_dir / 'engine_service.log'

    def check_process(self):
        """Check if any Python process is running cli.py or engine_service.py"""
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                cmdline = ' '.join(proc.info['cmdline'] or [])
                if 'cli.py' in cmdline or 'engine_service.py' in cmdline:
                    return {
                        'running': True,
                        'pid': proc.info['pid'],
                        'name': proc.info['name'],
                        'memory_mb': proc.memory_info().rss / 1024 / 1024
                    }
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        return {'running': False}

    def check_logs(self):
        """Check if engine is producing new logs"""
        if not self.engine_log.exists():
            return {'log_exists': False, 'last_signal': None, 'uptime_minutes': 0}

        stat = self.engine_log.stat()
        mod_time = datetime.fromtimestamp(stat.st_mtime)
        now = datetime.now()
        uptime_minutes = (now - mod_time).total_seconds() / 60

        # Read last 20 lines to find latest signal
        try:
            with open(self.engine_log, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()
                last_signal = None
                for line in reversed(lines[-50:]):
                    if 'SIGNAL' in line.upper() or 'BUY' in line or 'SELL' in line:
                        last_signal = line.strip()
                        break
        except Exception as e:
            last_signal = f"Error reading log: {e}"

        return {
            'log_exists': True,
            'log_size_mb': stat.st_size / 1024 / 1024,
            'last_modified_minutes': uptime_minutes,
            'last_signal': last_signal
        }

    def run(self):
        """Run full healthcheck"""
        print("\n" + "="*80)
        print("SUPER TRADER ENGINE - HEALTHCHECK")
        print("="*80)
        print(f"Time: {datetime.now().isoformat()}\n")

        # Check process
        proc_info = self.check_process()
        if proc_info['running']:
            print("[OK] PROCESS: Running")
            print(f"  PID: {proc_info['pid']}")
            print(f"  Memory: {proc_info['memory_mb']:.1f} MB")
        else:
            print("[!] PROCESS: Not running")

        print()

        # Check logs
        log_info = self.check_logs()
        if log_info['log_exists']:
            print("[OK] LOG: Exists")
            print(f"  Size: {log_info['log_size_mb']:.2f} MB")
            print(f"  Last modified: {log_info['last_modified_minutes']:.1f} minutes ago")
            if log_info['last_signal']:
                print(f"  Last signal: {log_info['last_signal'][:100]}")
        else:
            print("[!] LOG: Not found")

        print()
        print("="*80)

        # Overall status
        if proc_info['running']:
            if log_info['last_modified_minutes'] < 15:
                print("STATUS: [OK] HEALTHY - Engine running and producing signals")
                return 0
            else:
                print("STATUS: [WARNING] Engine running but no recent signals")
                return 1
        else:
            print("STATUS: [ERROR] DOWN - Engine not running")
            return 1

if __name__ == '__main__':
    checker = EngineHealthcheck()
    exit_code = checker.run()
    sys.exit(exit_code)
