"""
Super Trader Engine - Service Wrapper
Keeps the engine running continuously with auto-restart on crash
"""

import sys
import time
import subprocess
import logging
from datetime import datetime
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('engine_service.log')
    ]
)

logger = logging.getLogger(__name__)

class EngineService:
    """
    Wraps the trading engine and keeps it running
    """

    def __init__(self):
        self.process = None
        self.restart_count = 0
        self.start_time = None

    def start(self):
        """Start the engine process"""
        logger.info("="*80)
        logger.info("SUPER TRADER ENGINE SERVICE - STARTING")
        logger.info("="*80)
        logger.info(f"Start time: {datetime.utcnow().isoformat()}")
        logger.info("Engine will scan markets continuously")
        logger.info("Log file: trader_engine.log")
        logger.info("")

        self.start_time = datetime.utcnow()

        try:
            # Start the CLI in continuous mode
            self.process = subprocess.Popen(
                [sys.executable, 'cli.py', 'start'],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                universal_newlines=True,
                bufsize=1
            )

            logger.info(f"Engine started (PID: {self.process.pid})")

            # Stream output
            while True:
                line = self.process.stdout.readline()
                if not line:
                    break
                print(line.rstrip())
                logger.debug(line.rstrip())

            # If we get here, process ended
            returncode = self.process.wait()
            logger.warning(f"Engine process ended with code {returncode}")

        except Exception as e:
            logger.error(f"Error starting engine: {e}")
            return False

        return True

    def run_with_restart(self, max_restarts=10):
        """
        Run engine with automatic restart on crash
        """
        logger.info("="*80)
        logger.info("SUPER TRADER ENGINE SERVICE - AUTO-RESTART MODE")
        logger.info("="*80)
        logger.info(f"Max restarts: {max_restarts}")
        logger.info("")

        while self.restart_count < max_restarts:
            logger.info(f"\n--- Starting engine (attempt {self.restart_count + 1}/{max_restarts}) ---")

            try:
                self.process = subprocess.Popen(
                    [sys.executable, 'cli.py', 'start'],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    universal_newlines=True,
                    bufsize=1
                )

                logger.info(f"Engine started (PID: {self.process.pid})")
                uptime_start = datetime.utcnow()

                # Stream output
                while True:
                    line = self.process.stdout.readline()
                    if not line:
                        break
                    print(line.rstrip())

                # If we get here, process ended
                returncode = self.process.wait()
                uptime = (datetime.utcnow() - uptime_start).total_seconds()
                logger.warning(f"Engine process ended with code {returncode} (uptime: {uptime:.0f}s)")

                self.restart_count += 1

                if self.restart_count < max_restarts:
                    wait_time = min(30, 5 * self.restart_count)  # Exponential backoff
                    logger.info(f"Restarting in {wait_time}s...")
                    time.sleep(wait_time)

            except KeyboardInterrupt:
                logger.info("\nService stopped by user")
                break
            except Exception as e:
                logger.error(f"Error running engine: {e}")
                self.restart_count += 1
                if self.restart_count < max_restarts:
                    time.sleep(10)

        logger.info("="*80)
        logger.info("SERVICE STOPPED")
        logger.info(f"Total restarts: {self.restart_count}")
        logger.info("="*80)


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='Super Trader Engine Service')
    parser.add_argument(
        '--mode',
        choices=['continuous', 'restart'],
        default='continuous',
        help='continuous=run once, restart=auto-restart on crash'
    )
    parser.add_argument(
        '--max-restarts',
        type=int,
        default=10,
        help='Max restarts in restart mode'
    )

    args = parser.parse_args()

    service = EngineService()

    if args.mode == 'continuous':
        service.start()
    else:
        service.run_with_restart(max_restarts=args.max_restarts)
