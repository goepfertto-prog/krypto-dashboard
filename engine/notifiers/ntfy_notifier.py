import requests
import logging
from typing import Dict, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class NtfyNotifier:
    """
    Sends trading signals to ntfy.sh (simple push notifications)
    """

    def __init__(self, channel: str, enabled: bool = True):
        """
        Initialize NTFY notifier

        Args:
            channel: Channel name (e.g., 'trader-signals-abc123')
            enabled: Enable/disable notifications
        """
        self.channel = channel
        self.enabled = enabled
        self.base_url = "https://ntfy.sh"
        self.sent_count = 0

        if enabled:
            logger.info(f"✓ NTFY Notifier initialized")
            logger.info(f"  Channel: {channel}")
            logger.info(f"  Subscribe at: https://ntfy.sh/{channel}")
        else:
            logger.info("⊗ NTFY Notifier DISABLED (console output only)")

    def send_signal(self, signal: Dict) -> bool:
        """Send trading signal via NTFY"""
        if not self.enabled:
            return False

        try:
            message = self._format_signal(signal)
            title = self._get_title(signal)

            # NTFY supports custom headers (no emojis in headers due to encoding)
            headers = {
                'Title': title,
                'Priority': 'high',
                'Tags': 'chart,money'
            }

            # Encode message as UTF-8
            response = requests.post(
                f"{self.base_url}/{self.channel}",
                data=message.encode('utf-8'),
                headers=headers,
                timeout=10
            )

            if response.status_code == 200:
                self.sent_count += 1
                logger.info("Signal sent to NTFY")
                return True
            else:
                logger.error(f"NTFY error: {response.status_code}")
                return False

        except Exception as e:
            logger.error(f"Failed to send NTFY message: {e}")
            return False

    def _get_title(self, signal: Dict) -> str:
        """Get short title for notification (ASCII only for NTFY header compatibility)"""
        direction = signal['direction']
        sym = str(signal['symbol']).split('\n')[0][:10]
        conf = signal['confidence'] * 100

        prefix = "LONG" if direction == 'LONG' else "SHORT"
        return f"{prefix} {sym} @ {conf:.0f}%"

    def _format_signal(self, signal: Dict) -> str:
        """Format signal for NTFY (plain text, mobile-friendly)"""
        direction = signal['direction']
        sym = str(signal['symbol']).split('\n')[0]
        timeframe = str(signal['timeframe']).split('\n')[0]

        patterns = ", ".join([p['type'][:15] for p in signal['patterns_voted'][:2]])

        message = f"""
{direction} Signal | {sym} | {timeframe}

Entry: {signal['entry']:.8f}
Stop:  {signal['stop_loss']:.8f}
Target: {signal['target_3']:.8f}

Confidence: {signal['confidence']*100:.1f}%
Votes: {signal['num_votes']}
R:R Ratio: 1:{signal['risk_reward_ratio']:.2f}

Patterns: {patterns}
""".strip()

        return message

    def send_status(self, message: str, priority: str = 'default') -> bool:
        """Send status message"""
        if not self.enabled:
            return False

        try:
            headers = {
                'Title': 'Trader Engine Status',
                'Priority': priority,
                'Tags': 'robot'
            }

            response = requests.post(
                f"{self.base_url}/{self.channel}",
                data=message,
                headers=headers,
                timeout=10
            )

            return response.status_code == 200
        except Exception as e:
            logger.error(f"Failed to send status: {e}")
            return False

    def test_connection(self) -> bool:
        """Test NTFY connection"""
        try:
            response = requests.post(
                f"{self.base_url}/{self.channel}",
                data="Trader Engine test message",
                headers={'Title': 'Test Connection', 'Priority': 'low'},
                timeout=5
            )

            if response.status_code == 200:
                logger.info(f"✓ NTFY connection OK")
                logger.info(f"  Open https://ntfy.sh/{self.channel} on your phone to receive notifications")
                return True
            else:
                logger.error(f"✗ NTFY connection failed: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"✗ NTFY test failed: {e}")
            return False

    def get_subscribe_url(self) -> str:
        """Get the URL to subscribe to notifications"""
        return f"https://ntfy.sh/{self.channel}"
