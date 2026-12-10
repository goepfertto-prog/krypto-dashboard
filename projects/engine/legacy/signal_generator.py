import pandas as pd
import numpy as np
from typing import Dict, List
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class SignalGenerator:
    """Generate Trading Signals with Entry/Stop/Target"""

    def __init__(self, risk_percent: float = 2.0, reward_ratio: float = 2.5):
        """
        risk_percent: % of account to risk per trade
        reward_ratio: target profit / stop loss distance
        """
        self.risk_percent = risk_percent
        self.reward_ratio = reward_ratio
        self.min_confidence = 0.65

    def calculate_atr(self, df: pd.DataFrame, period: int = 14) -> float:
        """Calculate current ATR"""
        high_low = df['high'] - df['low']
        high_close = abs(df['high'] - df['close'].shift())
        low_close = abs(df['low'] - df['close'].shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = np.max(ranges, axis=1)
        atr = true_range.rolling(period).mean().iloc[-1]
        return atr if not np.isnan(atr) else df['close'].iloc[-1] * 0.02

    def generate_long_signal(self, df: pd.DataFrame, pattern: Dict, atr: float = None) -> Dict:
        """Generate LONG (Buy) Signal"""
        if atr is None:
            atr = self.calculate_atr(df)

        current_price = df['close'].iloc[-1]

        # Entry: at current price (or slightly above)
        entry = current_price

        # Stop Loss: below support or ATR-based
        support = df['low'].tail(20).min()
        stop_loss = min(support, current_price - atr * 1.5)

        # Target: Risk/Reward ratio
        risk = entry - stop_loss
        target = entry + (risk * self.reward_ratio)

        # Risk/Reward validation
        if risk <= 0:
            return None

        signal = {
            'timestamp': datetime.utcnow().isoformat(),
            'symbol': df.get('symbol', 'UNKNOWN'),
            'timeframe': df.get('timeframe', '1h'),
            'direction': 'LONG',
            'pattern_type': pattern.get('type', 'MULTI'),
            'entry': round(entry, 8),
            'stop_loss': round(stop_loss, 8),
            'target_1': round(entry + (risk * 0.5), 8),
            'target_2': round(entry + (risk * 1.0), 8),
            'target_3': round(target, 8),
            'risk': round(risk, 8),
            'reward': round(target - entry, 8),
            'risk_reward_ratio': round((target - entry) / risk, 2) if risk > 0 else 0,
            'confidence': pattern.get('confidence', 0.65),
            'atr': round(atr, 8),
        }

        return signal

    def generate_short_signal(self, df: pd.DataFrame, pattern: Dict, atr: float = None) -> Dict:
        """Generate SHORT (Sell) Signal"""
        if atr is None:
            atr = self.calculate_atr(df)

        current_price = df['close'].iloc[-1]

        # Entry: at current price (or slightly below)
        entry = current_price

        # Stop Loss: above resistance or ATR-based
        resistance = df['high'].tail(20).max()
        stop_loss = max(resistance, current_price + atr * 1.5)

        # Target: Risk/Reward ratio
        risk = stop_loss - entry
        target = entry - (risk * self.reward_ratio)

        # Risk/Reward validation
        if risk <= 0:
            return None

        signal = {
            'timestamp': datetime.utcnow().isoformat(),
            'symbol': df.get('symbol', 'UNKNOWN'),
            'timeframe': df.get('timeframe', '1h'),
            'direction': 'SHORT',
            'pattern_type': pattern.get('type', 'MULTI'),
            'entry': round(entry, 8),
            'stop_loss': round(stop_loss, 8),
            'target_1': round(entry - (risk * 0.5), 8),
            'target_2': round(entry - (risk * 1.0), 8),
            'target_3': round(target, 8),
            'risk': round(risk, 8),
            'reward': round(entry - target, 8),
            'risk_reward_ratio': round((entry - target) / risk, 2) if risk > 0 else 0,
            'confidence': pattern.get('confidence', 0.65),
            'atr': round(atr, 8),
        }

        return signal

    def generate_signal(self, df: pd.DataFrame, pattern: Dict) -> Dict:
        """Generate appropriate signal based on pattern"""

        if not pattern or pattern.get('confidence', 0) < self.min_confidence:
            return None

        atr = self.calculate_atr(df)
        pattern_type = pattern.get('type', '')

        # Determine direction based on pattern
        buy_patterns = ['DOUBLE_BOTTOM', 'BULLISH_DIVERGENCE', 'MACD_BULLISH',
                       'RESISTANCE_BREAK', 'UPTREND_CONTINUATION']
        sell_patterns = ['DOUBLE_TOP', 'BEARISH_DIVERGENCE', 'MACD_BEARISH',
                        'SUPPORT_BREAK', 'DOWNTREND_CONTINUATION']

        if pattern_type in buy_patterns or 'BOTTOM' in pattern_type:
            return self.generate_long_signal(df, pattern, atr)
        elif pattern_type in sell_patterns or 'TOP' in pattern_type:
            return self.generate_short_signal(df, pattern, atr)
        else:
            # Default: determine by price action
            recent_high = df['high'].tail(10).max()
            recent_low = df['low'].tail(10).min()
            current = df['close'].iloc[-1]

            if current > recent_high * 0.98:
                return self.generate_short_signal(df, pattern, atr)
            else:
                return self.generate_long_signal(df, pattern, atr)

    def format_signal_message(self, signal: Dict) -> str:
        """Format signal for Telegram"""
        if not signal:
            return None

        emoji_direction = "📈 LONG" if signal['direction'] == 'LONG' else "📉 SHORT"
        emoji_confidence = "🟢" if signal['confidence'] > 0.75 else "🟡" if signal['confidence'] > 0.70 else "🟠"

        message = f"""
{emoji_direction} {emoji_confidence}

**{signal['symbol']}** | {signal['timeframe']}
Pattern: `{signal['pattern_type']}`

━━━━━━━━━━━━━━━━━━━━━
📊 Entry: `{signal['entry']}`
🛑 Stop Loss: `{signal['stop_loss']}`
🎯 Target 1: `{signal['target_1']}`
🎯 Target 2: `{signal['target_2']}`
🎯 Target 3: `{signal['target_3']}`

Risk: `{signal['risk']}` | Reward: `{signal['reward']}`
R:R Ratio: `{signal['risk_reward_ratio']}`
Confidence: `{signal['confidence'] * 100:.1f}%`
━━━━━━━━━━━━━━━━━━━━━

Time: {signal['timestamp']}
"""
        return message.strip()
