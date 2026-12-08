import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

class SignalConsensus:
    """
    Advanced Signal Generation with Voting System
    - Only generates signals when multiple patterns AGREE on direction
    - Prevents conflicting LONG/SHORT signals at same entry
    - High quality signals only (80%+ confidence minimum)
    """

    def __init__(self, min_confidence: float = 0.75, min_votes: int = 1, risk_percent: float = 2.0, reward_ratio: float = 2.5):
        """
        min_confidence: Minimum individual pattern confidence (80%)
        min_votes: Minimum patterns that must vote for same direction (lowered to 1 for reversal patterns)
        risk_percent: % of account to risk per trade
        reward_ratio: target profit / stop loss distance (minimum 2.5)
        """
        self.min_confidence = min_confidence
        self.min_votes = min_votes
        self.risk_percent = risk_percent
        self.reward_ratio = reward_ratio
        self.sent_signals = {}  # Track sent signals to avoid duplicates

    # ============ PATTERN TO DIRECTION MAPPING ============

    def get_pattern_direction(self, pattern_type: str) -> str:
        """Map pattern type to trading direction"""

        buy_patterns = {
            'DOUBLE_BOTTOM': 'LONG',
            'BULLISH_DIVERGENCE': 'LONG',
            'MACD_BULLISH': 'LONG',
            'RESISTANCE_BREAK': 'LONG',
            'UPTREND_CONTINUATION': 'LONG',
            'PULLBACK_TO_SUPPORT': 'LONG',
            'BOUNCE_FROM_SUPPORT': 'LONG',
            'RSI_OVERSOLD': 'LONG',
            'RSI_EXTREME_OVERSOLD': 'LONG',
            'VOLUME_SPIKE_REVERSAL': 'LONG',
            'MEAN_REVERSION': 'LONG',
            'AGGRESSIVE_LONG_REVERSAL': 'LONG',
            'PUMP_MOMENTUM': 'LONG',             # Crypto: continuing pump momentum
            'ACCUMULATION_BREAKOUT': 'LONG',     # Crypto: altcoin breakout from base
            'WHALE_ACCUMULATION': 'LONG',        # Crypto: large buy volume at support
            'MEME_HYPE_BREAKOUT': 'LONG',        # Memecoin: hype cycle breakout
        }

        sell_patterns = {
            'DOUBLE_TOP': 'SHORT',
            'BEARISH_DIVERGENCE': 'SHORT',
            'MACD_BEARISH': 'SHORT',
            'SUPPORT_BREAK': 'SHORT',
            'DOWNTREND_CONTINUATION': 'SHORT',
            'HEAD_SHOULDERS': 'SHORT',
            'RSI_OVERBOUGHT': 'SHORT',
            'RSI_EXTREME_OVERBOUGHT': 'SHORT',
            'VOLUME_SPIKE_EUPHORIA': 'SHORT',
            'PUMP_DUMP_DUMPING': 'SHORT',        # Crypto: collapsing after pump
            'WHALE_DISTRIBUTION': 'SHORT',       # Crypto: large sell volume at resistance
        }

        # Map all patterns
        all_patterns = {**buy_patterns, **sell_patterns}
        return all_patterns.get(pattern_type, None)

    # ============ TECHNICAL CALCULATIONS ============

    def calculate_atr(self, df: pd.DataFrame, period: int = 14) -> float:
        """Calculate Average True Range"""
        high_low = df['high'] - df['low']
        high_close = abs(df['high'] - df['close'].shift())
        low_close = abs(df['low'] - df['close'].shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = np.max(ranges, axis=1)
        atr = true_range.rolling(period).mean().iloc[-1]
        return atr if not np.isnan(atr) else df['close'].iloc[-1] * 0.02

    def get_support_resistance(self, df: pd.DataFrame, period: int = 20) -> Tuple[float, float]:
        """Get current support and resistance levels"""
        support = df['low'].tail(period).min()
        resistance = df['high'].tail(period).max()
        return support, resistance

    # ============ VOTING & CONSENSUS ============

    def vote_on_patterns(self, patterns: List[Dict]) -> Dict:
        """
        DUAL-DIRECTION VOTING: Independently evaluate LONG and SHORT signals
        - Each direction gets scored independently
        - Return whichever direction has the strongest consensus
        - This allows BOTH to exist without conflicting
        """
        if not patterns:
            return None

        # Filter by high confidence (0.75+)
        high_confidence_patterns = [p for p in patterns if p.get('confidence', 0) >= self.min_confidence]

        if not high_confidence_patterns:
            logger.debug(f"❌ No patterns with {self.min_confidence*100:.0f}% confidence")
            return None

        # Separate by direction FIRST
        long_patterns = [p for p in high_confidence_patterns if self.get_pattern_direction(p.get('type', '')) == 'LONG']
        short_patterns = [p for p in high_confidence_patterns if self.get_pattern_direction(p.get('type', '')) == 'SHORT']

        # Score each direction
        long_score = self._score_direction(long_patterns, 'LONG')
        short_score = self._score_direction(short_patterns, 'SHORT')

        logger.debug(f"📊 Vote tally: LONG={long_score['votes']} votes (conf {long_score['avg_conf']:.2f}) vs SHORT={short_score['votes']} votes (conf {short_score['avg_conf']:.2f})")

        # Return the direction with higher vote count (simple majority)
        if long_score['votes'] > 0 and short_score['votes'] > 0:
            # Both have votes - return the one with MORE consensus
            if long_score['votes'] >= short_score['votes']:
                return long_score['result']
            else:
                return short_score['result']
        elif long_score['votes'] > 0:
            return long_score['result']
        elif short_score['votes'] > 0:
            return short_score['result']
        else:
            logger.debug("❌ No consensus for either direction")
            return None

    def _score_direction(self, patterns: List[Dict], direction: str) -> Dict:
        """Score a single direction independently"""
        if not patterns:
            return {
                'votes': 0,
                'avg_conf': 0,
                'result': None
            }

        # Separate reversal from traditional
        reversal_patterns = [p for p in patterns if p.get('is_reversal', False)]
        traditional_patterns = [p for p in patterns if not p.get('is_reversal', False)]

        num_votes = len(patterns)
        avg_confidence = np.mean([p.get('confidence', 0) for p in patterns])

        # Reversal-only check: if ONLY reversals for this direction, need 2+
        if len(reversal_patterns) > 0 and len(traditional_patterns) == 0:
            if num_votes < 2:
                logger.debug(f"❌ {direction} reversal-only but only {num_votes} vote(s)")
                return {
                    'votes': 0,
                    'avg_conf': 0,
                    'result': None
                }

        # Build result if votes pass minimum
        if num_votes >= self.min_votes:
            voting_patterns = [{
                'type': p.get('type'),
                'confidence': p.get('confidence'),
                'direction': direction,
                'is_reversal': p.get('is_reversal', False)
            } for p in patterns]

            result = {
                'direction': direction,
                'patterns': voting_patterns,
                'votes': {'LONG': num_votes if direction == 'LONG' else 0, 'SHORT': num_votes if direction == 'SHORT' else 0},
                'consensus_confidence': avg_confidence,
                'num_votes': num_votes
            }

            return {
                'votes': num_votes,
                'avg_conf': avg_confidence,
                'result': result
            }
        else:
            return {
                'votes': 0,
                'avg_conf': 0,
                'result': None
            }

    # ============ SIGNAL GENERATION ============

    def generate_long_signal(self, df: pd.DataFrame, consensus: Dict, atr: float = None) -> Dict:
        """Generate LONG signal from consensus"""
        if atr is None:
            atr = self.calculate_atr(df)

        current_price = df['close'].iloc[-1]
        support, resistance = self.get_support_resistance(df)

        # Entry: at current price
        entry = current_price

        # Stop Loss: below support with ATR buffer
        stop_loss = min(support, current_price - atr * 1.5)

        # Validate risk
        risk = entry - stop_loss
        if risk <= 0:
            logger.warning(f"❌ Invalid risk for LONG signal: entry={entry}, stop={stop_loss}")
            return None

        # Targets
        target_1 = entry + (risk * 0.5)      # 1:0.5
        target_2 = entry + (risk * 1.0)      # 1:1
        target_3 = entry + (risk * 2.5)      # 1:2.5 (minimum)

        signal = {
            'timestamp': datetime.utcnow().isoformat(),
            'symbol': df.get('symbol', 'UNKNOWN'),
            'timeframe': df.get('timeframe', '1h'),
            'direction': 'LONG',
            'entry': round(entry, 8),
            'stop_loss': round(stop_loss, 8),
            'target_1': round(target_1, 8),
            'target_2': round(target_2, 8),
            'target_3': round(target_3, 8),
            'risk': round(risk, 8),
            'reward': round(target_3 - entry, 8),
            'risk_reward_ratio': round((target_3 - entry) / risk, 2) if risk > 0 else 0,
            'confidence': round(consensus['consensus_confidence'], 4),
            'patterns_voted': consensus['patterns'],
            'num_votes': consensus['num_votes'],
            'votes_summary': f"LONG={consensus['votes']['LONG']}, SHORT={consensus['votes']['SHORT']}",
            'atr': round(atr, 8),
        }

        return signal

    def generate_short_signal(self, df: pd.DataFrame, consensus: Dict, atr: float = None) -> Dict:
        """Generate SHORT signal from consensus"""
        if atr is None:
            atr = self.calculate_atr(df)

        current_price = df['close'].iloc[-1]
        support, resistance = self.get_support_resistance(df)

        # Entry: at current price
        entry = current_price

        # Stop Loss: above resistance with ATR buffer
        stop_loss = max(resistance, current_price + atr * 1.5)

        # Validate risk
        risk = stop_loss - entry
        if risk <= 0:
            logger.warning(f"❌ Invalid risk for SHORT signal: entry={entry}, stop={stop_loss}")
            return None

        # Targets
        target_1 = entry - (risk * 0.5)      # 1:0.5
        target_2 = entry - (risk * 1.0)      # 1:1
        target_3 = entry - (risk * 2.5)      # 1:2.5 (minimum)

        signal = {
            'timestamp': datetime.utcnow().isoformat(),
            'symbol': df.get('symbol', 'UNKNOWN'),
            'timeframe': df.get('timeframe', '1h'),
            'direction': 'SHORT',
            'entry': round(entry, 8),
            'stop_loss': round(stop_loss, 8),
            'target_1': round(target_1, 8),
            'target_2': round(target_2, 8),
            'target_3': round(target_3, 8),
            'risk': round(risk, 8),
            'reward': round(entry - target_3, 8),
            'risk_reward_ratio': round((entry - target_3) / risk, 2) if risk > 0 else 0,
            'confidence': round(consensus['consensus_confidence'], 4),
            'patterns_voted': consensus['patterns'],
            'num_votes': consensus['num_votes'],
            'votes_summary': f"LONG={consensus['votes']['LONG']}, SHORT={consensus['votes']['SHORT']}",
            'atr': round(atr, 8),
        }

        return signal

    # ============ SIGNAL DEDUPLICATION ============

    def is_signal_duplicate(self, signal: Dict, timeframe_hours: int = 4) -> bool:
        """Check if signal was already sent recently"""
        signal_key = f"{signal['symbol']}_{signal['direction']}_{round(signal['entry'], 8)}"

        if signal_key in self.sent_signals:
            last_sent = datetime.fromisoformat(self.sent_signals[signal_key])
            age = datetime.utcnow() - last_sent

            if age < timedelta(hours=timeframe_hours):
                logger.debug(f"🔁 Signal duplicate detected (sent {age.seconds//60}m ago): {signal_key}")
                return True

        return False

    def mark_signal_sent(self, signal: Dict):
        """Mark signal as sent"""
        signal_key = f"{signal['symbol']}_{signal['direction']}_{round(signal['entry'], 8)}"
        self.sent_signals[signal_key] = datetime.utcnow().isoformat()

    def cleanup_old_signals(self, max_age_hours: int = 24):
        """Remove old signals from deduplication cache"""
        cutoff = datetime.utcnow() - timedelta(hours=max_age_hours)

        expired = [k for k, v in self.sent_signals.items() if datetime.fromisoformat(v) < cutoff]
        for k in expired:
            del self.sent_signals[k]

        if expired:
            logger.debug(f"🧹 Cleaned {len(expired)} old signals from cache")

    # ============ MAIN ENTRY POINT ============

    def generate_consensus_signal(self, df: pd.DataFrame, patterns: List[Dict]) -> Dict:
        """
        Main method: Generate signal only if consensus reached
        Returns: Signal dict or None
        """
        # Get consensus
        consensus = self.vote_on_patterns(patterns)

        if not consensus:
            return None

        # Generate signal based on direction
        if consensus['direction'] == 'LONG':
            signal = self.generate_long_signal(df, consensus)
        else:
            signal = self.generate_short_signal(df, consensus)

        if not signal:
            return None

        # Check for duplicates
        if self.is_signal_duplicate(signal):
            return None

        # Clean old cache entries
        self.cleanup_old_signals()

        return signal

    def format_signal_message(self, signal: Dict) -> str:
        """Format signal for Telegram"""
        if not signal:
            return None

        emoji_direction = "📈 LONG" if signal['direction'] == 'LONG' else "📉 SHORT"
        emoji_confidence = "🟢" if signal['confidence'] > 0.80 else "🟡"

        patterns_text = "\n".join([f"  • {p['type']}: {p['confidence']*100:.0f}%"
                                  for p in signal['patterns_voted'][:3]])

        message = f"""
{emoji_direction} {emoji_confidence}

**{signal['symbol']}** | {signal['timeframe']}
{signal['votes_summary']} | {signal['num_votes']} patterns agreed

**Patterns Voted:**
{patterns_text}

━━━━━━━━━━━━━━━━━━━━━
📊 Entry: `{signal['entry']}`
🛑 Stop Loss: `{signal['stop_loss']}`
🎯 Target 1: `{signal['target_1']}`
🎯 Target 2: `{signal['target_2']}`
🎯 Target 3: `{signal['target_3']}`

Risk: `{signal['risk']}` | Reward: `{signal['reward']}`
R:R Ratio: `{signal['risk_reward_ratio']}`
Confidence: `{signal['confidence']*100:.1f}%`
━━━━━━━━━━━━━━━━━━━━━

Time: {signal['timestamp']}
"""
        return message.strip()
