import requests
import logging
from typing import Dict, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class TelegramNotifier:
    """
    Sends trading signals to Telegram
    """

    def __init__(self, bot_token: str, chat_id: str, enabled: bool = True):
        """
        Initialize Telegram notifier

        Args:
            bot_token: Telegram bot token from @BotFather
            chat_id: Chat/Channel ID where to send messages
            enabled: Enable/disable notifications
        """
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.enabled = enabled
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
        self.sent_count = 0

        if enabled:
            logger.info(f"✓ Telegram Notifier initialized (Chat: {chat_id})")
        else:
            logger.info("⊗ Telegram Notifier DISABLED (console output only)")

    def send_signal(self, signal: Dict) -> bool:
        """Send trading signal to Telegram"""
        if not self.enabled:
            return False

        try:
            message = self._format_signal(signal)

            payload = {
                'chat_id': self.chat_id,
                'text': message,
                'parse_mode': 'HTML'
            }

            response = requests.post(
                f"{self.base_url}/sendMessage",
                json=payload,
                timeout=10
            )

            if response.status_code == 200:
                self.sent_count += 1
                logger.info(f"✓ Signal sent to Telegram #{self.sent_count}")
                return True
            else:
                logger.error(f"✗ Telegram error: {response.status_code}")
                return False

        except Exception as e:
            logger.error(f"✗ Failed to send Telegram message: {e}")
            return False

    def _format_signal(self, signal: Dict) -> str:
        """Format signal for Telegram"""
        direction_emoji = "📈" if signal['direction'] == 'LONG' else "📉"
        confidence_emoji = "🟢" if signal['confidence'] > 0.80 else "🟡"

        sym = str(signal['symbol']).split('\n')[0]
        timeframe = str(signal['timeframe']).split('\n')[0]

        patterns_text = "\n".join([
            f"  • {p['type']}: {p['confidence']*100:.0f}%"
            for p in signal['patterns_voted'][:3]
        ])

        message = f"""
{direction_emoji} <b>{signal['direction']}</b> {confidence_emoji}

<b>{sym}</b> | {timeframe}
{signal['votes_summary']} | {signal['num_votes']} patterns agreed

<b>Patterns Voted:</b>
{patterns_text}

━━━━━━━━━━━━━━━━━━━━━
📊 Entry: <code>{signal['entry']}</code>
🛑 Stop Loss: <code>{signal['stop_loss']}</code>
🎯 Target 1: <code>{signal['target_1']}</code>
🎯 Target 2: <code>{signal['target_2']}</code>
🎯 Target 3: <code>{signal['target_3']}</code>

Risk: <code>{signal['risk']}</code> | Reward: <code>{signal['reward']}</code>
R:R Ratio: <code>{signal['risk_reward_ratio']}</code>
Confidence: <code>{signal['confidence']*100:.1f}%</code>
━━━━━━━━━━━━━━━━━━━━━

Time: {signal['timestamp']}
""".strip()

        return message

    def send_status(self, message: str) -> bool:
        """Send status message"""
        if not self.enabled:
            return False

        try:
            payload = {
                'chat_id': self.chat_id,
                'text': f"🤖 {message}",
                'parse_mode': 'HTML'
            }

            response = requests.post(
                f"{self.base_url}/sendMessage",
                json=payload,
                timeout=10
            )

            return response.status_code == 200
        except Exception as e:
            logger.error(f"✗ Failed to send status: {e}")
            return False

    def test_connection(self) -> bool:
        """Test Telegram connection"""
        try:
            response = requests.get(
                f"{self.base_url}/getMe",
                timeout=5
            )

            if response.status_code == 200:
                bot_name = response.json()['result']['first_name']
                logger.info(f"✓ Telegram connection OK (Bot: {bot_name})")
                return True
            else:
                logger.error(f"✗ Telegram connection failed: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"✗ Telegram test failed: {e}")
            return False
