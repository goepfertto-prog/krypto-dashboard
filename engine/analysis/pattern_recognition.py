import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
from scipy import signal
from scipy.stats import pearsonr
import logging

logger = logging.getLogger(__name__)

class PatternRecognizer:
    """Pattern Recognition + Backtesting Engine"""

    def __init__(self):
        self.patterns_found = []

    # ============ MARKET REGIME DETECTION ============
    @staticmethod
    def detect_market_regime(df: pd.DataFrame, period: int = 20) -> str:
        """
        Detect market regime: UPTREND, DOWNTREND, or RANGING
        Used to adjust pattern confidences dynamically
        """
        if len(df) < period:
            return "RANGING"

        close = df['close'].values
        sma_fast = pd.Series(close).ewm(span=5, adjust=False).mean().values
        sma_slow = pd.Series(close).ewm(span=20, adjust=False).mean().values

        # Count how many recent candles are above/below slow MA
        recent_closes = close[-period:]
        recent_fast = sma_fast[-period:]
        recent_slow = sma_slow[-period:]

        above_slow = np.sum(recent_closes > recent_slow)
        below_slow = np.sum(recent_closes < recent_slow)

        if above_slow > period * 0.65:
            return "UPTREND"
        elif below_slow > period * 0.65:
            return "DOWNTREND"
        else:
            return "RANGING"

    # ============ TECHNICAL INDICATORS ============
    @staticmethod
    def calculate_sma(df: pd.DataFrame, period: int = 20) -> pd.Series:
        """Simple Moving Average"""
        return df['close'].rolling(window=period).mean()

    @staticmethod
    def calculate_ema(df: pd.DataFrame, period: int = 20) -> pd.Series:
        """Exponential Moving Average"""
        return df['close'].ewm(span=period, adjust=False).mean()

    @staticmethod
    def calculate_rsi(df: pd.DataFrame, period: int = 14) -> pd.Series:
        """Relative Strength Index"""
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi

    @staticmethod
    def calculate_macd(df: pd.DataFrame, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """MACD"""
        ema_fast = df['close'].ewm(span=fast, adjust=False).mean()
        ema_slow = df['close'].ewm(span=slow, adjust=False).mean()
        macd = ema_fast - ema_slow
        macd_signal = macd.ewm(span=signal, adjust=False).mean()
        macd_hist = macd - macd_signal
        return macd, macd_signal, macd_hist

    @staticmethod
    def calculate_bollinger_bands(df: pd.DataFrame, period: int = 20, std_dev: int = 2) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Bollinger Bands"""
        sma = df['close'].rolling(window=period).mean()
        std = df['close'].rolling(window=period).std()
        upper = sma + (std * std_dev)
        lower = sma - (std * std_dev)
        return upper, sma, lower

    @staticmethod
    def calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
        """Average True Range"""
        df['tr'] = np.maximum(
            df['high'] - df['low'],
            np.maximum(
                abs(df['high'] - df['close'].shift(1)),
                abs(df['low'] - df['close'].shift(1))
            )
        )
        atr = df['tr'].rolling(window=period).mean()
        return atr

    # ============ PATTERN DETECTION ============

    def detect_double_top_bottom(self, df: pd.DataFrame, window: int = 15) -> List[Dict]:
        """Double Top/Bottom Pattern - Cleaned logic without future-peeking"""
        signals = []
        close = df['close'].values
        high = df['high'].values
        low = df['low'].values

        for i in range(window + 2, len(close) - 1):
            # Double Top: Two distinct peaks around same level, current price breaking below neckline/support
            peak1_idx = i - window
            peak2_idx = i - 2
            if peak1_idx >= 0 and peak2_idx > peak1_idx:
                p1 = high[peak1_idx]
                p2 = high[peak2_idx]
                if abs(p1 - p2) / p1 < 0.03:
                    neckline = low[peak1_idx:peak2_idx].min()
                    if close[i] < neckline and close[i-1] >= neckline:
                        signals.append({
                            'type': 'DOUBLE_TOP',
                            'index': i,
                            'price': close[i],
                            'pattern_high': max(p1, p2),
                            'confidence': 0.78,
                            'is_reversal': True
                        })

            # Double Bottom: Two distinct troughs around same level, current price breaking above resistance
            trough1_idx = i - window
            trough2_idx = i - 2
            if trough1_idx >= 0 and trough2_idx > trough1_idx:
                t1 = low[trough1_idx]
                t2 = low[trough2_idx]
                if abs(t1 - t2) / t1 < 0.03:
                    resistance = high[trough1_idx:trough2_idx].max()
                    if close[i] > resistance and close[i-1] <= resistance:
                        signals.append({
                            'type': 'DOUBLE_BOTTOM',
                            'index': i,
                            'price': close[i],
                            'pattern_low': min(t1, t2),
                            'confidence': 0.78,
                            'is_reversal': True
                        })

        return signals

    def detect_head_shoulders(self, df: pd.DataFrame, window: int = 30) -> List[Dict]:
        """Head & Shoulders Pattern - Confidence adjusted by market regime"""
        signals = []
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values

        # Detect market regime to adjust confidence
        regime = self.detect_market_regime(df)
        base_confidence = 0.80

        # In downtrend, reduce HEAD_SHOULDERS confidence to let LONG reversals compete
        if regime == "DOWNTREND":
            confidence = 0.62  # Reduced from 0.80 → allows LONG reversals with 2 votes to pass
        elif regime == "UPTREND":
            confidence = 0.75  # Still valid in uptrend but not dominant
        else:
            confidence = base_confidence

        for i in range(window, len(high) - window):
            # Left Shoulder, Head, Right Shoulder
            left_shoulder = high[i - window:i - window // 2].max()
            head = high[i - window // 2:i].max()
            right_shoulder = high[i:i + window // 2].max()
            neckline = min(low[i - window // 2], low[i + window // 2])

            if head > left_shoulder and head > right_shoulder:
                if abs(left_shoulder - right_shoulder) / head < 0.03:
                    if close[i] < neckline:
                        signals.append({
                            'type': 'HEAD_SHOULDERS',
                            'index': i,
                            'price': close[i],
                            'head': head,
                            'neckline': neckline,
                            'confidence': confidence,
                            'is_reversal': True  # Mark as reversal (needs 2+ votes if alone)
                        })

        return signals

    def detect_support_resistance_break(self, df: pd.DataFrame, period: int = 15) -> List[Dict]:
        """Support/Resistance Breakout - More Aggressive"""
        signals = []
        close = df['close'].values
        high = df['high'].values
        low = df['low'].values

        for i in range(period, len(close) - 5):
            # Support Break (downside) → SHORT
            support = low[i - period:i].min()
            if close[i] < support and close[i - 1] >= support:
                signals.append({
                    'type': 'SUPPORT_BREAK',
                    'index': i,
                    'price': close[i],
                    'level': support,
                    'confidence': 0.75,  # Increased from 0.70
                    'is_reversal': True  # Mark as reversal
                })

            # Resistance Break (upside) → LONG
            resistance = high[i - period:i].max()
            if close[i] > resistance and close[i - 1] <= resistance:
                signals.append({
                    'type': 'RESISTANCE_BREAK',
                    'index': i,
                    'price': close[i],
                    'level': resistance,
                    'confidence': 0.75,  # Increased from 0.70
                    'is_reversal': True  # Mark as reversal
                })

        return signals

    def detect_triangle(self, df: pd.DataFrame, window: int = 30) -> List[Dict]:
        """Triangle Pattern (Symmetrical, Ascending, Descending)"""
        signals = []
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values

        for i in range(window, len(high) - window // 2):
            slice_high = high[i - window:i]
            slice_low = low[i - window:i]

            # Check for contracting ranges (triangle formation)
            upper_range = slice_high[-window // 2:].max() - slice_high[-window // 2:].min()
            lower_range = slice_low[-window // 2:].max() - slice_low[-window // 2:].min()

            if upper_range < lower_range * 0.5 and upper_range > 0:
                # Triangle forming
                midline = (slice_high.max() + slice_low.min()) / 2
                if abs(close[i] - midline) < (slice_high.max() - slice_low.min()) * 0.1:
                    signals.append({
                        'type': 'TRIANGLE',
                        'index': i,
                        'price': close[i],
                        'upper': slice_high.max(),
                        'lower': slice_low.min(),
                        'confidence': 0.68
                    })

        return signals

    def detect_trend_continuation(self, df: pd.DataFrame, period: int = 15) -> List[Dict]:
        """Higher Highs & Lows (Uptrend) / Lower Highs & Lows (Downtrend) - More Sensitive"""
        signals = []
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values

        for i in range(period * 2, len(high) - 5):
            # Uptrend: HH & HL - More aggressive
            if (high[i] > high[i - period] and high[i - period] > high[i - period * 2] and
                low[i] > low[i - period] and low[i - period] > low[i - period * 2]):
                if close[i] > close[i - 1]:
                    signals.append({
                        'type': 'UPTREND_CONTINUATION',
                        'index': i,
                        'price': close[i],
                        'confidence': 0.75  # Increased from 0.72
                    })

            # Downtrend: LH & LL - Keep normal
            if (high[i] < high[i - period] and high[i - period] < high[i - period * 2] and
                low[i] < low[i - period] and low[i - period] < low[i - period * 2]):
                if close[i] < close[i - 1]:
                    signals.append({
                        'type': 'DOWNTREND_CONTINUATION',
                        'index': i,
                        'price': close[i],
                        'confidence': 0.75,  # Increased from 0.68 for more competitive SHORT
                        'is_reversal': True  # Mark as reversal (SHORT equivalent of UPTREND_CONTINUATION)
                    })

        return signals

    def detect_rsi_divergence(self, df: pd.DataFrame) -> List[Dict]:
        """RSI Divergence (Bullish/Bearish) - Much More Sensitive for LONG signals"""
        signals = []
        rsi = self.calculate_rsi(df)
        close = df['close'].values
        low = df['low'].values
        high = df['high'].values

        for i in range(30, len(close) - 5):
            # Bullish Divergence: Price makes LH, RSI makes HH → LONG
            # More aggressive: check wider range, lower RSI threshold
            if i >= 25:
                price_low = low[i - 25:i].min()
                price_idx = np.where(low[i - 25:i] == price_low)[0]

                if len(price_idx) > 0 and low[i] > price_low:
                    # Price made lower low
                    rsi_at_price_low = rsi.iloc[i - 25 + price_idx[0]]

                    if rsi.iloc[i] > rsi_at_price_low and rsi.iloc[i] < 70:
                        # RSI is higher at current point (HH in RSI) but price is lower → BULLISH
                        signals.append({
                            'type': 'BULLISH_DIVERGENCE',
                            'index': i,
                            'price': close[i],
                            'rsi': rsi.iloc[i],
                            'confidence': 0.78  # Increased from 0.75
                        })

            # Bearish Divergence: Price makes HH, RSI makes LH → SHORT
            if i >= 25:
                price_high = high[i - 25:i].max()
                price_idx = np.where(high[i - 25:i] == price_high)[0]

                if len(price_idx) > 0 and high[i] < price_high:
                    # Price made lower high
                    rsi_at_price_high = rsi.iloc[i - 25 + price_idx[0]]

                    if rsi.iloc[i] < rsi_at_price_high and rsi.iloc[i] > 30:
                        # RSI is lower at current point (LH in RSI) but price is higher → BEARISH
                        signals.append({
                            'type': 'BEARISH_DIVERGENCE',
                            'index': i,
                            'price': close[i],
                            'rsi': rsi.iloc[i],
                            'confidence': 0.80,  # Increased from 0.78 for more competitive SHORT
                            'is_reversal': True  # Mark as reversal (SHORT equivalent of BULLISH)
                        })

        return signals

    def detect_macd_crossover(self, df: pd.DataFrame) -> List[Dict]:
        """MACD Crossover Signals"""
        signals = []
        macd, macd_signal, macd_hist = self.calculate_macd(df)
        close = df['close'].values

        for i in range(1, len(macd)):
            # Bullish Crossover
            if macd.iloc[i - 1] < macd_signal.iloc[i - 1] and macd.iloc[i] > macd_signal.iloc[i]:
                signals.append({
                    'type': 'MACD_BULLISH',
                    'index': i,
                    'price': close[i],
                    'confidence': 0.68
                })

            # Bearish Crossover
            if macd.iloc[i - 1] > macd_signal.iloc[i - 1] and macd.iloc[i] < macd_signal.iloc[i]:
                signals.append({
                    'type': 'MACD_BEARISH',
                    'index': i,
                    'price': close[i],
                    'confidence': 0.75,  # Increased from 0.68
                    'is_reversal': True  # Mark as reversal (SHORT equivalent of MACD_BULLISH)
                })

        return signals

    def detect_pullback_to_support(self, df: pd.DataFrame, period: int = 20) -> List[Dict]:
        """
        Pullback to Support Pattern → LONG (No future peek)
        """
        signals = []
        close = df['close'].values
        high = df['high'].values
        low = df['low'].values

        for i in range(period + 5, len(close) - 1):
            support = low[i - period:i].min()
            resistance = high[i - period:i].max()

            if close[i] > support and close[i] < support * 1.02:
                if max(high[i - 10:i]) > resistance * 0.99:
                    if close[i] > close[i - 1]:
                        signals.append({
                            'type': 'PULLBACK_TO_SUPPORT',
                            'index': i,
                            'price': close[i],
                            'support': support,
                            'resistance': resistance,
                            'confidence': 0.68
                        })

        return signals

    def detect_bounce_from_support(self, df: pd.DataFrame, period: int = 15) -> List[Dict]:
        """
        Bounce from Support → LONG (No future peek)
        """
        signals = []
        close = df['close'].values
        low = df['low'].values
        high = df['high'].values

        for i in range(period, len(close) - 1):
            support = low[i - period:i].min()

            if low[i] <= support * 1.01 and low[i] >= support * 0.99:
                if close[i] > close[i - 1]:
                    signals.append({
                        'type': 'BOUNCE_FROM_SUPPORT',
                        'index': i,
                        'price': close[i],
                        'support': support,
                        'confidence': 0.76
                    })

        return signals

    def detect_rsi_oversold(self, df: pd.DataFrame, rsi_threshold: int = 30) -> List[Dict]:
        """
        RSI Oversold Detection → LONG
        When RSI drops below 30, market is oversold and ripe for reversal
        """
        signals = []
        rsi = self.calculate_rsi(df)
        close = df['close'].values

        for i in range(1, len(rsi) - 1):
            # RSI crosses below threshold (oversold)
            if rsi.iloc[i - 1] > rsi_threshold and rsi.iloc[i] <= rsi_threshold:
                signals.append({
                    'type': 'RSI_OVERSOLD',
                    'index': i,
                    'price': close[i],
                    'rsi': rsi.iloc[i],
                    'confidence': 0.68  # REDUCED from 0.72 for balance
                })

            # RSI deeply oversold + bouncing up
            if rsi.iloc[i] < 20 and close[i] > close[i - 1]:
                signals.append({
                    'type': 'RSI_EXTREME_OVERSOLD',
                    'index': i,
                    'price': close[i],
                    'rsi': rsi.iloc[i],
                    'confidence': 0.72  # REDUCED from 0.75 for balance
                })

        return signals

    def detect_volume_spike_reversal(self, df: pd.DataFrame, period: int = 20) -> List[Dict]:
        """
        Volume Spike on Down Candles → LONG (Reversal)
        Unusual volume on red candles suggests capitulation, precedes bounces
        """
        signals = []
        close = df['close'].values
        volume = df['volume'].values if 'volume' in df.columns else np.ones(len(close))

        avg_volume = pd.Series(volume).rolling(window=period).mean().values

        for i in range(period + 1, len(close) - 2):
            # Down candle with volume spike (2x+ average)
            if close[i] < close[i - 1] and volume[i] > avg_volume[i] * 2:
                # Next candle bounces up
                if close[i + 1] > close[i]:
                    signals.append({
                        'type': 'VOLUME_SPIKE_REVERSAL',
                        'index': i,
                        'price': close[i],
                        'volume_ratio': volume[i] / avg_volume[i],
                        'confidence': 0.73  # Volume capitulation = reversal
                    })

        return signals

    def detect_mean_reversion(self, df: pd.DataFrame, period: int = 20, std_dev: int = 2) -> List[Dict]:
        """
        Mean Reversion Pattern → LONG
        Price drops 2 std devs below moving average = oversold reversal
        """
        signals = []
        close = df['close'].values
        sma = self.calculate_sma(df, period)
        std = df['close'].rolling(window=period).std()

        for i in range(period + 1, len(close) - 2):
            lower_band = sma.iloc[i] - (std.iloc[i] * std_dev)

            # Price touches lower band (oversold)
            if close[i] < lower_band and close[i + 1] > close[i]:
                signals.append({
                    'type': 'MEAN_REVERSION',
                    'index': i,
                    'price': close[i],
                    'sma': sma.iloc[i],
                    'lower_band': lower_band,
                    'confidence': 0.74,  # Statistical reversal
                    'is_reversal': True  # Mark as reversal pattern
                })

        return signals

    def detect_aggressive_long_reversal(self, df: pd.DataFrame, period: int = 20) -> List[Dict]:
        """
        Aggressive LONG Reversal Pattern
        When RSI is extremely oversold (<25) OR price is 10%+ below 20-day MA
        High probability bounce setup (but high risk if continues down)
        """
        signals = []
        close = df['close'].values
        rsi = self.calculate_rsi(df, period=14)
        sma = self.calculate_sma(df, period=period)

        for i in range(period + 1, len(close) - 2):
            # Condition 1: RSI < 25 (extreme oversold)
            if rsi.iloc[i] < 25:
                # Next candle shows some recovery
                if close[i + 1] > close[i]:
                    signals.append({
                        'type': 'AGGRESSIVE_LONG_REVERSAL',
                        'index': i,
                        'price': close[i],
                        'rsi': rsi.iloc[i],
                        'confidence': 0.76,  # Extreme oversold
                        'is_reversal': True  # Mark as reversal pattern
                    })
                    continue

            # Condition 2: Price > 10% below 20-day MA (severe dip)
            if sma.iloc[i] > 0:
                drawdown = (sma.iloc[i] - close[i]) / sma.iloc[i]
                if drawdown > 0.10 and close[i + 1] > close[i]:
                    signals.append({
                        'type': 'AGGRESSIVE_LONG_REVERSAL',
                        'index': i,
                        'price': close[i],
                        'sma': sma.iloc[i],
                        'drawdown': drawdown,
                        'confidence': 0.75,  # Severe dip
                        'is_reversal': True
                    })

        return signals

    def detect_rsi_overbought(self, df: pd.DataFrame, rsi_threshold: int = 70) -> List[Dict]:
        """
        RSI Overbought Detection → SHORT
        When RSI rises above 70, market is overbought and ripe for reversal
        """
        signals = []
        rsi = self.calculate_rsi(df)
        close = df['close'].values

        for i in range(1, len(rsi) - 1):
            # RSI crosses above threshold (overbought)
            if rsi.iloc[i - 1] < rsi_threshold and rsi.iloc[i] >= rsi_threshold:
                signals.append({
                    'type': 'RSI_OVERBOUGHT',
                    'index': i,
                    'price': close[i],
                    'rsi': rsi.iloc[i],
                    'confidence': 0.78,  # INCREASED from 0.72 for more competitive SHORT signals
                    'is_reversal': True
                })

            # RSI extremely overbought + bouncing down
            if rsi.iloc[i] > 80 and close[i] < close[i - 1]:
                signals.append({
                    'type': 'RSI_EXTREME_OVERBOUGHT',
                    'index': i,
                    'price': close[i],
                    'rsi': rsi.iloc[i],
                    'confidence': 0.78,  # INCREASED from 0.75 for strong reversal signal
                    'is_reversal': True
                })

        return signals

    def detect_volume_spike_reversal_short(self, df: pd.DataFrame, period: int = 20) -> List[Dict]:
        """
        Volume Spike on UP Candles → SHORT (Reversal)
        Unusual volume on green candles suggests euphoria, precedes pullbacks
        """
        signals = []
        close = df['close'].values
        volume = df['volume'].values if 'volume' in df.columns else np.ones(len(close))

        avg_volume = pd.Series(volume).rolling(window=period).mean().values

        for i in range(period + 1, len(close) - 2):
            # Up candle with volume spike (2x+ average)
            if close[i] > close[i - 1] and volume[i] > avg_volume[i] * 2:
                # Next candle pulls back down
                if close[i + 1] < close[i]:
                    signals.append({
                        'type': 'VOLUME_SPIKE_EUPHORIA',
                        'index': i,
                        'price': close[i],
                        'volume_ratio': volume[i] / avg_volume[i],
                        'confidence': 0.73,  # Volume euphoria = reversal
                        'is_reversal': True
                    })

        return signals

    # ============ CRYPTO-SPECIFIC PATTERNS ============

    def detect_pump_dump(self, df: pd.DataFrame, period: int = 50) -> List[Dict]:
        """
        Pump & Dump Detection for crypto/memecoins.
        Detects: Sharp price spike followed by rapid decline - danger signal.
        Returns SHORT signal if price is collapsing after pump.
        Returns LONG signal if price is consolidating after pump (accumulation phase).
        """
        signals = []
        close = df['close'].values
        high = df['high'].values
        low = df['low'].values
        volume = df['volume'].values if 'volume' in df.columns else np.ones(len(close))

        avg_volume = pd.Series(volume).rolling(window=period).mean().values
        sma = pd.Series(close).ewm(span=20, adjust=False).mean().values

        for i in range(period + 1, len(close) - 2):
            # Pump detection: Price spiked >30% in recent window with volume 3x+
            price_change = (close[i] - close[i - period // 2]) / close[i - period // 2]
            volume_spike = volume[i] > avg_volume[i] * 3

            if price_change > 0.30 and volume_spike:
                # Massive pump detected - now check if dumping (SHORT)
                if close[i] < sma[i] * 0.95 and close[i] > close[i + 1]:
                    signals.append({
                        'type': 'PUMP_DUMP_DUMPING',
                        'index': i,
                        'price': close[i],
                        'pump_gain': price_change,
                        'confidence': 0.80,
                        'is_reversal': True,  # SHORT reversal signal
                        'risk_level': 'HIGH',
                        'direction': 'SHORT'
                    })
                elif close[i] > sma[i] * 1.02 and close[i] > close[i - 1]:
                    # Still in pump momentum - LONG
                    signals.append({
                        'type': 'PUMP_MOMENTUM',
                        'index': i,
                        'price': close[i],
                        'pump_gain': price_change,
                        'confidence': 0.72,
                        'is_reversal': False,
                        'risk_level': 'HIGH',
                        'direction': 'LONG'
                    })

        return signals

    def detect_accumulation_phase(self, df: pd.DataFrame, period: int = 30) -> List[Dict]:
        """
        Accumulation Phase Detection - Ideal for Altcoins before breakout.
        Pattern: Sideways movement with low volatility, volume drying up,
        then price compressing near support → LONG setup.
        """
        signals = []
        close = df['close'].values
        high = df['high'].values
        low = df['low'].values
        volume = df['volume'].values if 'volume' in df.columns else np.ones(len(close))

        atr = self.calculate_atr(df, period=14)
        avg_volume = pd.Series(volume).rolling(window=period).mean().values

        for i in range(period + 5, len(close) - 2):
            # Price range compression in last N candles
            window_high = high[i - period:i].max()
            window_low = low[i - period:i].min()
            range_pct = (window_high - window_low) / window_low

            # Volatility compression: range < 15% over period
            is_compressed = range_pct < 0.15

            # Volume declining (accumulation without distribution)
            recent_vol_avg = volume[i - 5:i].mean()
            older_vol_avg = volume[i - period:i - 5].mean()
            volume_drying = recent_vol_avg < older_vol_avg * 0.7 if older_vol_avg > 0 else False

            # Price near top of compression range (about to break out)
            near_top = close[i] > window_high * 0.92

            if is_compressed and volume_drying and near_top:
                signals.append({
                    'type': 'ACCUMULATION_BREAKOUT',
                    'index': i,
                    'price': close[i],
                    'range_high': window_high,
                    'range_low': window_low,
                    'confidence': 0.76,
                    'is_reversal': False,
                    'direction': 'LONG',
                    'breakout_level': window_high
                })

        return signals

    def detect_whale_activity(self, df: pd.DataFrame, period: int = 20) -> List[Dict]:
        """
        Whale Activity Detection for crypto.
        Detects unusually large volume candles that suggest institutional/whale accumulation.
        Signal: LONG if large green volume candle at support, SHORT if at resistance.
        """
        signals = []
        if 'open' not in df.columns:
            return signals  # Need open data to tell green from red candles

        close = df['close'].values
        high = df['high'].values
        low = df['low'].values
        open_price = df['open'].values
        volume = df['volume'].values if 'volume' in df.columns else np.ones(len(close))

        avg_volume = pd.Series(volume).rolling(window=period).mean().values

        for i in range(period + 1, len(close) - 2):
            # Whale candle: volume 5x+ average
            if not volume[i] > avg_volume[i] * 5:
                continue

            # Large green whale candle at support → LONG (accumulation)
            if close[i] > open_price[i] and volume[i] > avg_volume[i] * 5:
                # Bullish whale candle - check if near support
                support = low[i - period:i].min()
                near_support = close[i] <= support * 1.03
                if near_support:
                    signals.append({
                        'type': 'WHALE_ACCUMULATION',
                        'index': i,
                        'price': close[i],
                        'volume_ratio': volume[i] / avg_volume[i],
                        'confidence': 0.78,
                        'is_reversal': False,
                        'direction': 'LONG'
                    })

            # Large red whale candle at resistance → SHORT (distribution)
            if close[i] < open_price[i] and volume[i] > avg_volume[i] * 5:
                resistance = high[i - period:i].max()
                near_resistance = close[i] >= resistance * 0.97
                if near_resistance:
                    signals.append({
                        'type': 'WHALE_DISTRIBUTION',
                        'index': i,
                        'price': close[i],
                        'volume_ratio': volume[i] / avg_volume[i],
                        'confidence': 0.78,
                        'is_reversal': True,
                        'direction': 'SHORT'
                    })

        return signals

    def detect_meme_hype_cycle(self, df: pd.DataFrame, period: int = 30) -> List[Dict]:
        """
        Memecoin Hype Cycle Detection.
        For memecoins: detects social media hype patterns via volume/price correlation.
        Signal: LONG when volume surge + price breakout with strong momentum.
        """
        signals = []
        close = df['close'].values
        high = df['high'].values
        low = df['low'].values
        volume = df['volume'].values if 'volume' in df.columns else np.ones(len(close))

        avg_volume = pd.Series(volume).rolling(window=period).mean().values

        for i in range(period + 1, len(close) - 2):
            # Hype: Price breakout + volume 4x+ average + strong momentum
            price_change = (close[i] - close[i - 1]) / close[i - 1]
            volume_surge = volume[i] > avg_volume[i] * 4
            breakout = close[i] > high[i - period:i].max()
            momentum = close[i] > close[i - 3] and close[i - 3] > close[i - 6]

            if volume_surge and breakout and momentum and price_change > 0.05:
                signals.append({
                    'type': 'MEME_HYPE_BREAKOUT',
                    'index': i,
                    'price': close[i],
                    'volume_ratio': volume[i] / avg_volume[i],
                    'price_change_pct': price_change * 100,
                    'confidence': 0.75,
                    'is_reversal': False,
                    'direction': 'LONG',
                    'risk_level': 'VERY_HIGH'
                })

        return signals

    def find_all_patterns(self, df: pd.DataFrame) -> List[Dict]:
        """Find all patterns in dataframe - including crypto-specific patterns"""
        all_signals = []

        all_signals.extend(self.detect_double_top_bottom(df))
        all_signals.extend(self.detect_head_shoulders(df))
        all_signals.extend(self.detect_support_resistance_break(df))
        all_signals.extend(self.detect_triangle(df))
        all_signals.extend(self.detect_trend_continuation(df))
        all_signals.extend(self.detect_rsi_divergence(df))
        all_signals.extend(self.detect_macd_crossover(df))
        all_signals.extend(self.detect_pullback_to_support(df))      # LONG
        all_signals.extend(self.detect_bounce_from_support(df))       # LONG
        all_signals.extend(self.detect_rsi_oversold(df))              # REVERSAL LONG
        all_signals.extend(self.detect_volume_spike_reversal(df))     # REVERSAL LONG
        all_signals.extend(self.detect_mean_reversion(df))            # REVERSAL LONG
        all_signals.extend(self.detect_aggressive_long_reversal(df))  # AGGRESSIVE REVERSAL LONG
        all_signals.extend(self.detect_rsi_overbought(df))            # REVERSAL SHORT
        all_signals.extend(self.detect_volume_spike_reversal_short(df)) # REVERSAL SHORT

        # Crypto-specific patterns
        all_signals.extend(self.detect_pump_dump(df))                 # Pump/dump detection
        all_signals.extend(self.detect_accumulation_phase(df))        # Accumulation breakout
        all_signals.extend(self.detect_whale_activity(df))            # Whale accumulation/distribution
        all_signals.extend(self.detect_meme_hype_cycle(df))           # Memecoin hype breakout

        return all_signals

    def find_historical_patterns(self, df: pd.DataFrame, lookback: int = 50) -> List[Dict]:
        """Find similar historical patterns"""
        if len(df) < lookback:
            return []

        current_pattern = df[['close', 'high', 'low']].tail(lookback).values
        current_normalized = (current_pattern - current_pattern.mean(axis=0)) / current_pattern.std(axis=0)

        matches = []
        step = lookback // 2

        for i in range(step, len(df) - lookback):
            historical_pattern = df[['close', 'high', 'low']].iloc[i:i + lookback].values
            historical_normalized = (historical_pattern - historical_pattern.mean(axis=0)) / historical_pattern.std(axis=0)

            try:
                correlation = np.corrcoef(
                    current_normalized.flatten(),
                    historical_normalized.flatten()
                )[0, 1]

                if correlation > 0.75:
                    matches.append({
                        'type': 'PATTERN_SIMILARITY',
                        'index': i,
                        'correlation': correlation,
                        'confidence': min(0.95, 0.65 + (correlation - 0.75) * 1.2)
                    })
            except:
                pass

        return matches[:5]  # Top 5 matches
