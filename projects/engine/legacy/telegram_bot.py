import logging
from telegram import Bot, Update
from telegram.ext import Application, CommandHandler, ContextTypes
from telegram.error import TelegramError
import asyncio
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)

class TelegramAlertBot:
    """Telegram Bot für Trading Alerts"""

    def __init__(self, bot_token: str, chat_id: str):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.bot = Bot(token=bot_token)
        self.sent_signals = set()  # Track sent signals to avoid duplicates

    async def send_signal_alert(self, signal: dict) -> bool:
        """Send trading signal to Telegram with voting details"""
        try:
            if not signal:
                return False

            # Create unique signal ID to avoid duplicates
            signal_id = f"{signal['symbol']}_{signal['direction']}_{signal['entry']}"
            if signal_id in self.sent_signals:
                logger.info(f"Signal already sent: {signal_id}")
                return False

            emoji_direction = "📈" if signal['direction'] == 'LONG' else "📉"
            emoji_confidence = "🟢" if signal['confidence'] > 0.80 else "🟡"

            # Format patterns that voted
            patterns_text = "\n".join([f"  • {p['type']}: {p['confidence']*100:.0f}%"
                                     for p in signal.get('patterns_voted', [])[:3]])

            # Simple message without problematic markdown
            message = f"""{emoji_direction} {signal['direction']} {emoji_confidence}

{signal['symbol']} | {signal['timeframe']}
Voting: {signal.get('votes_summary', 'N/A')} | {signal.get('num_votes', 0)} patterns agreed

Patterns Voted:
{patterns_text}

━━━━━━━━━━━━━━━━━━━━━
📊 Entry: {signal['entry']}
🛑 Stop Loss: {signal['stop_loss']}
🎯 Target 1: {signal['target_1']}
🎯 Target 2: {signal['target_2']}
🎯 Target 3: {signal['target_3']}

Risk: {signal['risk']}
Reward: {signal['reward']}
R:R Ratio: {signal['risk_reward_ratio']}
Confidence: {signal['confidence'] * 100:.1f}%
━━━━━━━━━━━━━━━━━━━━━

⏰ {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}
"""

            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode='HTML'  # Changed to HTML to avoid markdown issues
            )

            self.sent_signals.add(signal_id)
            logger.info(f"✓ Signal sent: {signal_id}")
            return True

        except TelegramError as e:
            logger.error(f"Telegram error: {e}")
            return False
        except Exception as e:
            logger.error(f"Error sending signal: {e}")
            return False

    async def send_status_update(self, status: str) -> bool:
        """Send status update"""
        try:
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=f"🤖 {status}",
                parse_mode='Markdown'
            )
            return True
        except Exception as e:
            logger.error(f"Error sending status: {e}")
            return False

    async def send_error_notification(self, error: str) -> bool:
        """Send error notification"""
        try:
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=f"❌ **Error**: {error}",
                parse_mode='Markdown'
            )
            return True
        except Exception as e:
            logger.error(f"Error sending notification: {e}")
            return False

    async def test_connection(self) -> bool:
        """Test Telegram connection"""
        try:
            me = await self.bot.get_me()
            logger.info(f"✓ Telegram Bot connected: @{me.username}")
            return True
        except Exception as e:
            logger.error(f"✗ Telegram connection failed: {e}")
            return False
