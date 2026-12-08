import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
from pattern_recognition import PatternRecognizer
from signal_generator import SignalGenerator
import logging

logger = logging.getLogger(__name__)

class BacktestEngine:
    """Backtest patterns to calculate confidence levels"""

    def __init__(self, risk_percent: float = 2.0, reward_ratio: float = 2.5):
        self.recognizer = PatternRecognizer()
        self.generator = SignalGenerator(risk_percent, reward_ratio)
        self.pattern_stats = {}

    def backtest_signal(self, df: pd.DataFrame, signal: Dict, lookback: int = 50) -> Dict:
        """Test if signal was profitable (lookback from signal point)"""
        if 'index' not in signal:
            return None

        idx = signal['index']
        if idx + lookback >= len(df):
            return None

        entry = signal.get('price', df['close'].iloc[idx])
        future_prices = df['close'].iloc[idx:idx + lookback].values

        direction = signal.get('type', '')
        buy_patterns = ['DOUBLE_BOTTOM', 'BULLISH_DIVERGENCE', 'MACD_BULLISH',
                       'RESISTANCE_BREAK', 'UPTREND_CONTINUATION']

        # Determine if signal was profitable
        if direction in buy_patterns or 'BOTTOM' in direction:
            # Long signal - check if price went up
            max_price = future_prices.max()
            min_price = future_prices.min()
            profit_pct = (max_price - entry) / entry if entry > 0 else 0
            loss_pct = (entry - min_price) / entry if entry > 0 else 0
            was_profitable = profit_pct > loss_pct
        else:
            # Short signal - check if price went down
            min_price = future_prices.min()
            max_price = future_prices.max()
            profit_pct = (entry - min_price) / entry if entry > 0 else 0
            loss_pct = (max_price - entry) / entry if entry > 0 else 0
            was_profitable = profit_pct > loss_pct

        return {
            'pattern': direction,
            'profitable': was_profitable,
            'profit_pct': profit_pct if direction in buy_patterns else -profit_pct,
            'max_favorable': max(profit_pct, 0) if direction in buy_patterns else -min(loss_pct, 0),
        }

    def backtest_pattern_type(self, df: pd.DataFrame, pattern_type: str, lookback: int = 50) -> Dict:
        """Calculate winrate and stats for a pattern type"""
        patterns = []

        # Detect patterns
        if pattern_type == 'DOUBLE_TOP':
            patterns = self.recognizer.detect_double_top_bottom(df)
        elif pattern_type == 'HEAD_SHOULDERS':
            patterns = self.recognizer.detect_head_shoulders(df)
        elif pattern_type == 'SUPPORT_RESISTANCE':
            patterns = self.recognizer.detect_support_resistance_break(df)
        elif pattern_type == 'TRIANGLE':
            patterns = self.recognizer.detect_triangle(df)
        elif pattern_type == 'TREND_CONTINUATION':
            patterns = self.recognizer.detect_trend_continuation(df)
        elif pattern_type == 'RSI_DIVERGENCE':
            patterns = self.recognizer.detect_rsi_divergence(df)
        elif pattern_type == 'MACD':
            patterns = self.recognizer.detect_macd_crossover(df)

        if not patterns:
            return None

        # Backtest each pattern
        results = []
        for pattern in patterns:
            result = self.backtest_signal(df, pattern, lookback)
            if result:
                results.append(result)

        if not results:
            return None

        # Calculate statistics
        profits = [r for r in results if r['profitable']]
        win_rate = len(profits) / len(results) if results else 0
        avg_profit = np.mean([r.get('profit_pct', 0) for r in profits]) if profits else 0
        avg_loss = np.mean([r.get('profit_pct', 0) for r in results if not r['profitable']]) if len(results) - len(profits) > 0 else 0

        return {
            'pattern_type': pattern_type,
            'total_signals': len(results),
            'win_count': len(profits),
            'win_rate': win_rate,
            'avg_profit': avg_profit,
            'avg_loss': avg_loss,
            'profit_factor': abs(avg_profit / avg_loss) if avg_loss != 0 else 0,
            'confidence': min(0.95, 0.65 + (win_rate * 0.3))  # Adjust confidence based on winrate
        }

    def backtest_all_patterns(self, df: pd.DataFrame) -> Dict[str, Dict]:
        """Backtest all pattern types"""
        pattern_types = [
            'DOUBLE_TOP',
            'HEAD_SHOULDERS',
            'SUPPORT_RESISTANCE',
            'TRIANGLE',
            'TREND_CONTINUATION',
            'RSI_DIVERGENCE',
            'MACD'
        ]

        stats = {}
        for pattern_type in pattern_types:
            result = self.backtest_pattern_type(df, pattern_type)
            if result:
                stats[pattern_type] = result
                logger.info(f"{pattern_type}: WinRate={result['win_rate']:.1%}, "
                           f"Confidence={result['confidence']:.2f}")

        return stats

    def calculate_pattern_confidence(self, pattern: Dict, pattern_stats: Dict) -> float:
        """Calculate adjusted confidence based on backtesting"""
        pattern_type = pattern.get('type', '')
        base_confidence = pattern.get('confidence', 0.65)

        if pattern_type in pattern_stats:
            stats = pattern_stats[pattern_type]
            # Adjust confidence based on historical win rate
            adjusted = 0.65 + (stats['win_rate'] * 0.25)
            return min(0.95, adjusted)

        return base_confidence
