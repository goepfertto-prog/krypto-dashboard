#!/usr/bin/env python
"""
Trading Strategy Signal Generator
Scans all asset classes with their best-matched strategies and sends alerts
when technical conditions are met.

Author: goepf
Created: 2026-12-11
"""

import sys
import os
import json
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import time

# Add project paths
PROJECT_ROOT = Path(__file__).resolve().parent
ENGINE_ROOT = PROJECT_ROOT / "projects" / "engine"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(ENGINE_ROOT))

# Path to the shared signal log (read by dashboard on port 8765)
SIGNAL_LOG_PATH = PROJECT_ROOT / "projects" / "engine" / "core_engine" / "signal_log.jsonl"


def ist_schon_offen(eintrag: dict, pfad=None) -> bool:
    """True, wenn dasselbe Signal (Symbol, Richtung, Strategie, Entry, Stop, Ziel) schon offen im Log steht."""
    pfad = pfad or SIGNAL_LOG_PATH
    felder = ('symbol', 'direction', 'strategy', 'entry', 'stop_loss', 'target_3')
    schluessel = tuple(eintrag.get(k) for k in felder)
    try:
        with open(pfad, encoding='utf-8') as f:
            for zeile in f:
                try:
                    r = json.loads(zeile)
                except ValueError:
                    continue
                if r.get('outcome') == 'pending' and tuple(r.get(k) for k in felder) == schluessel:
                    return True
    except FileNotFoundError:
        pass
    return False


def log_signal(signal: dict, outcome: str = "pending"):
    """Append a signal entry to signal_log.jsonl so the dashboard can compute performance.

    Always writes with outcome='pending' until an outcome-tracking loop updates it.
    """
    log_entry = {
        'timestamp': signal.get('entry_time', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
        'symbol': signal.get('symbol', ''),
        'direction': signal.get('direction', ''),
        'entry': signal.get('entry'),
        'stop_loss': signal.get('stop_loss'),
        'target_3': signal.get('target_3'),
        'confidence': signal.get('confidence'),
        'risk_reward_ratio': signal.get('risk_reward_ratio'),
        'timeframe': signal.get('timeframe', ''),
        'strategy': signal.get('strategy', ''),
        'num_votes': signal.get('num_votes', 1),
        'patterns_voted': signal.get('patterns_voted', []),
        'outcome': outcome,
    }
    if ist_schon_offen(log_entry):
        logger.info(f"Signal schon offen im Log, nicht doppelt gespeichert: {log_entry['symbol']} {log_entry['direction']}")
        return
    try:
        SIGNAL_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(SIGNAL_LOG_PATH, 'a', encoding='utf-8') as f:
            f.write(json.dumps(log_entry, ensure_ascii=False) + '\n')
    except Exception as e:
        logger.warning(f"Konnte Signal nicht ins Log schreiben: {e}")

from core_engine.core import health
from core_engine.analysis.asset_scanner import MultiAssetScanner
from core_engine.analysis.pattern_recognition import PatternRecognizer
from core_engine.analysis.signal_consensus import SignalConsensus
from core_engine.notifiers.ntfy_notifier import NtfyNotifier

# ---------------------------------------------------------------------------
# Logging konfigurieren
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(name)s | %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('signal_generator.log', encoding='utf-8')
    ],
    force=True
)
logger = logging.getLogger("signal_generator")

# ---------------------------------------------------------------------------
# Konfiguration: Asset-Klasse → beste Strategie + Parameter
# ---------------------------------------------------------------------------
STRATEGY_CONFIG = {
    'CRYPTO': {
        'best': 'Trend 55/200 (ATR)',
        'timeframe': '1d',
        # Einstiegs-Logik: Preis bricht über vorheriges High (Donchian/ATR)
        'entry_condition': 'breakout_above_recent_high',
        'stop_cond': 'below_recent_low',
        'target_cond': 'atr_multiple',
        'risk_management': {
            'max_daily_trades': 5,
            'cooldown_bars': 10,
            'position_size_pct': 1.0,
        },
    },
    'STOCK': {
        'best': 'Earnings Momentum & PEAD',
        'timeframe': '1d',
        # Einstiegs-Logik: nach starken fundamentalen Katalysatoren
        'entry_condition': 'price_above_52w_high_or_earnings_gap',
        'stop_cond': 'below_20d_sma',
        'target_cond': 'multiple_of_atr',
        'risk_management': {
            'max_daily_trades': 3,
            'cooldown_bars': 5,
            'position_size_pct': 1.5,
        },
    },
    'FOREX': {
        'best': 'Smart Money / Liquidity Sweeps (BOS / CHoCH)',
        'timeframe': '1h',
        # Einstiegs-Logik: Bruch von institutionellen Orderblocks
        'entry_condition': 'bos_break_or_choh',
        'stop_cond': 'below_orderblock',
        'target_cond': 'fibonacci_retracement',
        'risk_management': {
            'max_daily_trades': 4,
            'cooldown_bars': 8,
            'position_size_pct': 1.0,
        },
    },
    'COMMODITY': {
        'best': 'Pairs Trading / Statistical Arbitrage',
        'timeframe': '1d',
        # Einstiegs-Logik: Spread-Abweichung von historischem Mittelwert
        'entry_condition': 'spread_deviation_mean_reversion',
        'stop_cond': 'spread_widens_beyond_2sigma',
        'target_cond': 'spread_reverts_to_mean',
        'risk_management': {
            'max_daily_trades': 2,
            'cooldown_bars': 15,
            'position_size_pct': 2.0,
        },
    },
}

# ---------------------------------------------------------------------------
# Pattern-Recognizer & Consensus initialisieren
# ---------------------------------------------------------------------------
try:
    from analysis.pattern_recognition import PatternRecognizer
    from analysis.signal_consensus import SignalConsensus

    recognizer = PatternRecognizer()
    consensus = SignalConsensus(min_confidence=0.75, min_votes=1)
    logger.info("✓ PatternRecognizer & SignalConsensus initialisiert")
except Exception as e:
    logger.warning(f"⚠️ Konnte PatternRecognizer/Consensus nicht laden: {e}")
    recognizer = None
    consensus = None

# ---------------------------------------------------------------------------
# NTFY-Notifier initialisieren (falls konfiguriert)
# ---------------------------------------------------------------------------
# Direkter Pfad zur globalen settings.json
SETTINGS_PATH = Path.home() / ".claude" / "settings.json"
ntfy_channel = None
try:
    import json
    if SETTINGS_PATH.exists():
        with open(SETTINGS_PATH, 'r', encoding='utf-8') as f:
            settings = json.load(f)
        ntfy_channel = settings.get('ntfy_channel', '').strip()
        logger.info(f"✓ NTFY-Kanal geladen: {ntfy_channel}")
except Exception as e:
    logger.warning(f"⚠️ Konnte settings.json nicht lesen: {e}")
# In der Cloud (GitHub Actions) kommt der Kanal als Secret über die Umgebung
ntfy_channel = os.environ.get('NTFY_CHANNEL', '').strip() or ntfy_channel

if ntfy_channel:
    from core_engine.notifiers.ntfy_notifier import NtfyNotifier
    notifier = NtfyNotifier(channel=ntfy_channel, enabled=True)
    logger.info(f"✓ NTFY-Notifier aktiv (Kanal: {ntfy_channel})")
else:
    notifier = None
    logger.info("⊗ NTFY-Notifier deaktiviert (kein Kanal in ~/.claude/settings.json)")

# ---------------------------------------------------------------------------
# Hilfsfunktionen: Signal-Färmung & -Versand
# ---------------------------------------------------------------------------


def format_signal_ntfy(signal: dict) -> str:
    """Format signal for NTFY push (plain text, mobile-friendly)"""
    direction = signal['direction']
    sym = str(signal['symbol']).split('\n')[0]
    timeframe = str(signal['timeframe']).split('\n')[0]
    conf = signal['confidence'] * 100

    prefix = "LONG" if direction == 'LONG' else "SHORT"
    entry = signal.get('entry', 'N/A')
    stop = signal.get('stop_loss', 'N/A')
    target = signal.get('target_3', 'N/A')
    rr = signal.get('risk_reward_ratio', 1.0)

    patterns = signal.get('patterns_voted', [])
    if isinstance(patterns, list) and patterns and isinstance(patterns[0], dict):
        pattern_str = ', '.join([p.get('type', str(p))[:12] for p in patterns[:2]])
    else:
        pattern_str = str(patterns)[:30]

    msg = f"""
{direction} Signal | {sym} | {timeframe}

Entry:  {entry:.4f}
Stop:   {stop:.4f}
Target: {target:.4f}

Conf: {conf:.1f}% | R:R 1:{rr:.2f}
Patterns: {pattern_str}
""".strip()
    return msg


def signal_ist_gueltig(signal: dict) -> tuple:
    """Prüfe die Reihenfolge der Preise: LONG Stop < Entry < Target 3, SHORT Target 3 < Entry < Stop."""
    direction = signal.get('direction', '')
    entry = signal.get('entry')
    target_3 = signal.get('target_3')
    stop = signal.get('stop_loss')
    if entry is None or target_3 is None or stop is None:
        return False, "fehlendes Entry, Stop oder Target 3"
    if entry <= 0 or target_3 <= 0 or stop <= 0:
        return False, f"Entry, Stop oder Target 3 nicht positiv (Entry={entry}, Stop={stop}, Target3={target_3})"
    if direction not in ('LONG', 'SHORT'):
        return False, f"unbekannte Richtung {direction!r}"
    if direction == 'LONG' and not target_3 > entry:
        return False, f"LONG Target 3 ({target_3}) muss über Entry ({entry}) liegen"
    if direction == 'SHORT' and not target_3 < entry:
        return False, f"SHORT Target 3 ({target_3}) muss unter Entry ({entry}) liegen"
    if direction == 'LONG' and not stop < entry:
        return False, f"LONG Stop ({stop}) muss unter Entry ({entry}) liegen"
    if direction == 'SHORT' and not stop > entry:
        return False, f"SHORT Stop ({stop}) muss über Entry ({entry}) liegen"
    return True, ""


def send_signal(signal: dict):
    """Send signal via NTFY or console output"""
    ok, grund = signal_ist_gueltig(signal)
    if not ok:
        logger.warning(f"⛔ Signal verworfen (Stop/Target falsch): {signal.get('symbol')} {signal.get('direction')} — {grund}")
        return
    title = f"{signal['direction']} {str(signal['symbol']).split(chr(10))[0]} @ {signal['confidence']*100:.0f}%"

    if notifier:
        try:
            # Normiere Signal für NTFY-Format (notifier erwartet bestimmte Keys)
            ntfy_signal = {
                'direction': signal['direction'],
                'symbol': signal['symbol'],
                'timeframe': signal['timeframe'],
                'entry': signal.get('entry', 0),
                'stop_loss': signal.get('stop_loss', 0),
                'target_3': signal.get('target_3', 0),
                'confidence': signal.get('confidence', 0),
                'num_votes': signal.get('num_votes', 1),
                'risk_reward_ratio': signal.get('risk_reward_ratio', 1.0),
                'patterns_voted': signal.get('patterns_voted', [{'type': signal.get('strategy', 'Custom')}])
            }
            success = notifier.send_signal(ntfy_signal)
            if success:
                logger.info(f"▶️ NTFY gesendet: {title}")
                log_signal(signal, outcome="pending")
                return
        except Exception as e:
            logger.warning(f"NTFY send failed: {e}")

    # Fallback: Console output
    logger.info(f"📢 SIGNAL (console): {title}")
    logger.info(f"   Entry:  {signal.get('entry', 'N/A')}")
    logger.info(f"   Stop:   {signal.get('stop_loss', 'N/A')}")
    logger.info(f"   Target: {signal.get('target_3', 'N/A')}")
    logger.info(f"   R:R:    1:{signal.get('risk_reward_ratio', 1.0):.2f}")

    # Log signal for dashboard outcome tracking
    log_signal(signal, outcome="pending")


# ---------------------------------------------------------------------------
# Kerzen-Analyse: Prüfe, ob eine Kerze geschlossen hat (nicht live)
# ---------------------------------------------------------------------------


def is_candle_closed(df: pd.DataFrame, bar_index: int) -> bool:
    """Prüfe, ob die Kerze an bar_index geschlossen ist (existiert schon)"""
    if df is None or len(df) < bar_index + 2:
        return False
    # Wenn wir auf Kerze blicken, die schon vollstaendig ist (mindestens 2 Zeilen davor)
    return bar_index < len(df) - 1


# ---------------------------------------------------------------------------
# Candlestick- / SMC-Helfer (aus dem Backtest / YouTube-Recherche)
# ---------------------------------------------------------------------------


def bull_engulfing(df: pd.DataFrame, i: int) -> bool:
    """Bullish Engulfing an Index i: Kerze i schliesst ueber o_i und o/i schliesst ueber o_{i-1}."""
    if i < 1 or len(df) <= i:
        return False
    o, c = df['open'].iloc[i], df['close'].iloc[i]
    po, pc = df['open'].iloc[i - 1], df['close'].iloc[i - 1]
    return c > o and pc < po and c >= po and o <= pc


def bear_engulfing(df: pd.DataFrame, i: int) -> bool:
    """Bearish Engulfing an Index i: Kerze i schliesst unter o_i und o/i schliesst unter o_{i-1}."""
    if i < 1 or len(df) <= i:
        return False
    o, c = df['open'].iloc[i], df['close'].iloc[i]
    po, pc = df['open'].iloc[i - 1], df['close'].iloc[i - 1]
    return c < o and pc > po and c <= po and o >= pc


def bullish_fvg(df: pd.DataFrame, i: int):
    """Bullische Fair-Value-Gap an Index i: low[i] > high[i-2] -> (bottom, top)."""
    if i < 2 or len(df) <= i:
        return None
    lo, hi = df['low'].iloc[i], df['high'].iloc[i - 2]
    if lo > hi:
        return (hi, lo)
    return None


def order_block_low(df: pd.DataFrame, i: int):
    """Letzte bearische Kerze vor Index i (näher als 3 Kerzen zurueck), als Order-Block."""
    for j in range(i - 1, max(i - 4, 0), -1):
        if df['close'].iloc[j] < df['open'].iloc[j]:
            return df['low'].iloc[j]
    return None


def liquidity_sweep_long(df: pd.DataFrame, i: int) -> bool:
    """Liquidity Sweep: Wick unter das Min der letzten 10 Kerzen, Close aber wieder darueber."""
    if i < 10 or len(df) <= i:
        return False
    prior_low = df['low'].iloc[i - 10:i].min()
    return df['low'].iloc[i] < prior_low < df['close'].iloc[i]


# ---------------------------------------------------------------------------
# Strategie-spezifische Erkennungs-Funktionen
# ---------------------------------------------------------------------------


def check_breakout_strategy(df: pd.DataFrame, symbol: str, timeframe: str) -> dict | None:
    """
    Trend Following Breakout Strategie (Donchian/ATR)
    Eintritt: Preis bricht über das Hoch der letzten N Perioden
    NEU: Candlestick-Bestatigung (Engulfing) reduziert Fakeouts, wie in YouTube
    Analyse (Brad Goh / TradingLab) empfohlen.
    """
    if df is None or len(df) < 50:
        return None

    try:
        # Donchian Channel: Hoch der letzten 20 Perioden
        window = min(20, len(df) - 1)
        recent_high = df['high'].rolling(window=window).max().iloc[-2]  # Vorletzte Periode
        recent_low = df['low'].rolling(window=window).min().iloc[-2]

        current_price = df['close'].iloc[-1]
        prev_close = df['close'].iloc[-2]

        # Breakout: aktueller Preis > recent_high UND Preis ist ueber prev_close gebrochen
        if current_price > recent_high and prev_close <= recent_high:
            # ATR-basiertes Stop & Target
            atr = df['high'].rolling(window=14).max().iloc[-1] - df['low'].rolling(window=14).min().iloc[-1]
            atr = max(atr, 0.01)  # Vermeide Division durch 0

            # Eintritt bei Breakout-Preis
            entry_price = max(current_price, recent_high + 0.0001)

            # Stop: etwas unter dem Breakout-Level oder recent_low
            stop_loss = min(recent_low, current_price * 0.998)

            # Target: 1x bis 2x ATR vom Eintritt
            target_1 = entry_price + atr
            target_2 = entry_price + 2 * atr

            # NEW: Candlestick-Bestatigung (Engulfing) vor Entry
            # Nur signale, wenn das Breakout-Muster von Engulfing oder Pin-Bar bestatigt ist
            i = len(df) - 1
            if not (bull_engulfing(df, i) or bear_engulfing(df, i)):
                # Optional: Pin-Bar Check koennte hier eingefuegt werden
                return None  # Keine Bestatigung -> Signal verworfen

            signal = {
                'symbol': symbol,
                'timeframe': timeframe,
                'direction': 'LONG',
                'entry': round(entry_price, 4),
                'stop_loss': round(stop_loss, 4),
                'target_3': round(target_2, 4),
                'risk_reward_ratio': round(2.0, 2),  # Target 2x ATR vs Stop ~1x ATR
                'confidence': 0.78,
                'patterns_voted': [{'type': 'Breakout', 'strength': 'recent_high'},
                                   {'type': 'Engulfing-Candle'}],
                'strategy': STRATEGY_CONFIG['CRYPTO']['best'],
                'entry_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'data_timestamp': df['timestamp'].iloc[-1] if 'timestamp' in df.columns else 'unknown',
            }

            return signal

    except Exception as e:
        logger.warning(f"Breakout-Check Fehler für {symbol}: {e}")

    return None


# Tageskerzen-Schluss je Markt (Zeitzone, Stunde): nur fertige Kerzen auswerten,
# sonst kann ein Ausbruch bis Kerzenschluss wieder verschwinden (Backtest nutzt nur fertige Kerzen).
KERZENSCHLUSS = {
    'CRYPTO': ('UTC', 24.0),                    # Binance/Yahoo-Tageskerze endet 00:00 UTC
    'STOCK': ('America/New_York', 16.25),       # US-Börsenschluss 16:00 ET + 15 Min Puffer
    'COMMODITY': ('America/New_York', 17.25),   # Futures-Tagesschluss 17:00 ET + 15 Min Puffer
}


def nur_fertige_kerzen(df: pd.DataFrame, asset_class: str, jetzt=None) -> pd.DataFrame:
    """Entfernt die letzte Tageskerze, solange sie noch nicht geschlossen ist."""
    if df is None or df.empty or 'timestamp' not in df.columns or asset_class not in KERZENSCHLUSS:
        return df
    tz, stunde = KERZENSCHLUSS[asset_class]
    ts = pd.Timestamp(df['timestamp'].iloc[-1])
    ts = ts.tz_localize(tz) if ts.tzinfo is None else ts.tz_convert(tz)
    schluss = ts.normalize() + pd.Timedelta(hours=stunde)
    jetzt = jetzt if jetzt is not None else pd.Timestamp.now(tz='UTC')
    return df if jetzt >= schluss else df.iloc[:-1].reset_index(drop=True)


def check_trend_strategy(df: pd.DataFrame, symbol: str, timeframe: str) -> dict | None:
    """Trend 55/200: Schluss über 55-Tage-Hoch und über SMA200 -> LONG (Spiegelbild SHORT).
    Stop 2xATR, Ziel 4xATR. Gleiche Regel wie projects/trading-strategie/backtest_trend.py
    (10J-Test: Krypto PF 1.49, Gold 1.99, Silber 2.28 im ungesehenen Zeitraum).
    """
    if df is None or len(df) < 256:
        return None
    close = df['close']
    tr = pd.concat([df['high'] - df['low'],
                    (df['high'] - close.shift()).abs(),
                    (df['low'] - close.shift()).abs()], axis=1).max(axis=1)
    atr = float(tr.rolling(14).mean().iloc[-1])
    sma200 = float(close.rolling(200).mean().iloc[-1])
    hi55 = float(df['high'].rolling(55).max().shift(1).iloc[-1])
    lo55 = float(df['low'].rolling(55).min().shift(1).iloc[-1])
    c = float(close.iloc[-1])
    if not atr > 0:
        return None
    if c > hi55 and c > sma200:
        direction, stop, target = 'LONG', c - 2 * atr, c + 4 * atr
    elif c < lo55 and c < sma200:
        direction, stop, target = 'SHORT', c + 2 * atr, c - 4 * atr
    else:
        return None
    if stop <= 0 or target <= 0:
        return None
    return {
        'symbol': symbol,
        'timeframe': timeframe,
        'direction': direction,
        'entry': round(c, 6),
        'stop_loss': round(stop, 6),
        'target_3': round(target, 6),
        'risk_reward_ratio': 2.0,
        'confidence': 0.75,
        'patterns_voted': [{'type': 'Trend 55/200', 'strength': 'donchian55_sma200'}],
        'strategy': 'Trend 55/200 (ATR)',
        'entry_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'data_timestamp': df['timestamp'].iloc[-1] if 'timestamp' in df.columns else 'unknown',
    }


def check_earnings_momentum_strategy(df: pd.DataFrame, symbol: str, timeframe: str) -> dict | None:
    """
    Earnings Momentum & PEAD Strategie
    Eintritt: Aktie nach Quartalszahlen mit starkem Gap & Momentum
    NEU: PEAD-Trendfilter (Close > SMA20) ENTFERNT - Backtest zeigte: WR 58.4% -> 43.3%, PF 1.42 -> 0.87.
    Ohne Trendfilter funktioniert PEAD-Drift besser.
    """
    if df is None or len(df) < 30:
        return None

    try:
        current_price = df['close'].iloc[-1]
        prev_close = df['close'].iloc[-2]
        price_change_pct = (current_price - prev_close) / prev_close * 100 if prev_close else 0

        # Look for gap-like behavior: large single-candle move
        high_low_range = df['high'].iloc[-1] - df['low'].iloc[-1]
        body_size = abs(df['close'].iloc[-1] - df['open'].iloc[-1])

        # Strong momentum: große Körper, kleine Schatten
        if body_size > 0 and high_low_range > 0:
            momentum_ratio = body_size / high_low_range

            # Wenn die Kerze stark war (> 60% Körper) UND Preis ist stark gestiegen
            if momentum_ratio > 0.6 and price_change_pct > 3.0:
                # 20-Tage SMA als Stop (OHNE Trendfilter: Close > SMA20 entfernt!)
                sma_20 = df['close'].rolling(window=20).mean().iloc[-1]
                stop_loss = sma_20 * 0.995  # Leicht unter SMA
                # Seit der Trendfilter weg ist, kann der Kurs UNTER dem SMA20 liegen -> Stop läge über
                # dem Einstieg (z. B. JPM 18.12.2026: Entry 300.90, Stop 310.29). So ein Trade ist
                # unmöglich, daher kein Signal.
                if not stop_loss < current_price:
                    return None

                # Target: Multiple des aktuellen Preises basierend auf Historico
                target_1 = current_price * 1.05
                target_2 = current_price * 1.10
                rr = (target_2 - current_price) / (current_price - stop_loss)

                signal = {
                    'symbol': symbol,
                    'timeframe': timeframe,
                    'direction': 'LONG',
                    'entry': round(current_price, 2),
                    'stop_loss': round(stop_loss, 2),
                    'target_3': round(target_2, 2),
                    'risk_reward_ratio': round(rr, 2),  # echt berechnet statt fest 1.5
                    'confidence': 0.72,
                    'patterns_voted': [{'type': 'Momentum Candle', 'strength': 'strong_close'}],
                    'strategy': STRATEGY_CONFIG['STOCK']['best'],
                    'entry_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'data_timestamp': df['timestamp'].iloc[-1] if 'timestamp' in df.columns else 'unknown',
                }

                return signal

    except Exception as e:
        logger.warning(f"Earnings momentum check Fehler für {symbol}: {e}")

    return None


def check_bos_strategy(df: pd.DataFrame, symbol: str, timeframe: str) -> dict | None:
    """
    Smart Money / Liquidity Sweeps (BOS / CHoCH)
    Eintritt: Break of Structure / Change of Character
    NEU: Optionale SMC-Erweiterung (Order-Block-Stop, FVG-Target) — im Backtest praktisch neutral
    (PF 0.79 vs 0.90), daher als optionale Verfeinerung, nicht als Pflichtfilter.
    """
    if df is None or len(df) < 30:
        return None

    try:
        # Einfacher BOS-Erkennung: Preis bricht über vorheriges Hoch
        highs = df['high'].rolling(window=5).max()
        lows = df['low'].rolling(window=5).min()

        current_high = df['high'].iloc[-1]
        prev_high_5 = highs.iloc[-2]
        current_low = df['low'].iloc[-1]
        prev_low_5 = lows.iloc[-2]
        i = len(df) - 1

        # Bullish BOS: Preis bricht über das Hoch der letzten 5 Kerzen
        if current_high > prev_high_5 and df['close'].iloc[-2] <= prev_high_5:
            # Eintritt minimal über dem Bruch
            entry_price = current_high * 1.0005

            # Stop: Order-Block-Tief wenn vorhanden, sonst unter Liquidity Pool
            ob_low = order_block_low(df, i)
            if ob_low is not None and ob_low < entry_price:
                stop_loss = ob_low * 0.9995
            else:
                stop_loss = prev_low_5 * 0.9995

            risk = entry_price - stop_loss

            # Target: FVG wenn plausibel, sonst 2x Risiko
            fvg = bullish_fvg(df, i)
            if fvg and fvg[1] > entry_price + 0.5 * risk:
                target_2 = fvg[1]
            else:
                target_2 = entry_price + 2 * risk

            signal = {
                'symbol': symbol,
                'timeframe': timeframe,
                'direction': 'LONG',
                'entry': round(entry_price, 4),
                'stop_loss': round(stop_loss, 4),
                'target_3': round(target_2, 4),
                'risk_reward_ratio': round((target_2 - entry_price) / risk if risk else 2.0, 2),
                'confidence': 0.75,
                'patterns_voted': [{'type': 'BOS', 'strength': 'structure_break'}],
                'strategy': STRATEGY_CONFIG['FOREX']['best'],
                'entry_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'data_timestamp': df['timestamp'].iloc[-1] if 'timestamp' in df.columns else 'unknown',
            }

            return signal

    except Exception as e:
        logger.warning(f"BOS-Check Fehler für {symbol}: {e}")

    return None


def check_pairs_trading_strategy(df1: pd.DataFrame, df2: pd.DataFrame, symbol1: str, symbol2: str, timeframe: str) -> dict | None:
    """
    Echtes Pairs Trading / Statistical Arbitrage mit Z-Score.
    Eintritt: Spread-Abweichung vom historischen Mittelwert (>|2| Standardabweichungen).
    """
    if df1 is None or df2 is None or len(df1) < 60 or len(df2) < 60:
        return None

    try:
        from scipy.stats import pearsonr

        s1, s2 = df1['close'], df2['close']
        n = min(len(s1), len(s2))

        # Lineare Regression: log(s1) = a + b * log(s2) + spread
        log_s1 = np.log(s1.iloc[:n].values)
        log_s2 = np.log(s2.iloc[:n].values)
        # Ordinary least squares manually
        mean_x = np.mean(log_s2)
        mean_y = np.mean(log_s1)
        ss_xx = np.sum((log_s2 - mean_x) ** 2)
        if ss_xx == 0:
            return None
        beta = np.sum((log_s2 - mean_x) * (log_s1 - mean_y)) / ss_xx
        alpha = mean_y - beta * mean_x

        # Spread berechnen: log(s1) - alpha - beta * log(s2)
        ratio = log_s1 - alpha - beta * log_s2

        # Z-Score des Spreads (rolling mean/std über 60 Perioden)
        sr = pd.Series(ratio)
        z = (sr - sr.rolling(60).mean()) / sr.rolling(60).std()

        # Aktueller Z-Score
        current_z = float(z.iloc[-1]) if len(z) > 0 else 0.0

        # Wenn Spread zuweit abweichend: Einstieg in Richtung Mittelwert
        z_entry = 2.0  # Entry bei |z| > 2

        if abs(current_z) > z_entry:
            # Positionsrichtung: Spread korrigieren -> zu niedrig/hoch
            pos = -np.sign(current_z)  # +1 = long spread (long s1 / short s2), -1 = short spread

            entry_price_1 = float(df1['close'].iloc[-1])
            entry_price_2 = float(df2['close'].iloc[-1])

            # Stop/Target in Spread-Einheiten, auf Preis von Bein 1 umgerechnet:
            # Stop bei |z|=3.5 (weiter weg), Target bei z=0 (Mittelwert)
            sd = float(sr.rolling(60).std().iloc[-1])
            az = abs(current_z)
            stop_price = entry_price_1 * (1 - pos * sd * (3.5 - az))
            target_price = entry_price_1 * (1 + pos * sd * az)
            risk = abs(entry_price_1 - stop_price)
            rr = abs(target_price - entry_price_1) / risk if risk else 0.0
            if stop_price <= 0 or target_price <= 0 or rr < 1.0:
                return None

            signal = {
                'symbol': f"{symbol1}/{symbol2}",
                'timeframe': timeframe,
                'direction': 'LONG' if pos > 0 else 'SHORT',
                'entry': round(entry_price_1, 4),
                'stop_loss': round(stop_price, 4),
                'target_3': round(target_price, 4),
                'risk_reward_ratio': round(rr, 2),
                'confidence': min(0.9, 0.6 + abs(current_z) * 0.1),
                'patterns_voted': [{'type': 'Pairs Trading', 'strength': f'z_score_{abs(current_z):.1f}'}],
                'strategy': STRATEGY_CONFIG['COMMODITY']['best'],
                'entry_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'data_timestamp': f"{df1['timestamp'].iloc[-1] if 'timestamp' in df1.columns else 'unknown'} / {df2['timestamp'].iloc[-1] if 'timestamp' in df2.columns else 'unknown'}",
                # Zusätzliche Keys für die Backtest-Logik
                'pair_zscore': current_z,
                'pair_beta': beta,
                'pair_symbol1': symbol1,
                'pair_symbol2': symbol2,
            }

            return signal

    except ImportError:
        # scipy nicht verfügbar: fallback auf einfache SMA-Vergleichs-Logik
        logger.warning("scipy nicht verfuegbar, nutze SMA-Fallback für Pairs Trading")
    except Exception as e:
        logger.warning(f"Pairs trading Z-Score Fehler: {e}")

    # Fallback: Original SMA-basierte Logik
    return _pairs_fallback_sma(df1, df2, symbol1, symbol2, timeframe)


def _pairs_fallback_sma(df1: pd.DataFrame, df2: pd.DataFrame, symbol1: str, symbol2: str, timeframe: str) -> dict | None:
    """Deaktiviert: Preisverhaeltnis zweier Assets ist kein Spread, erzeugte negative Stops."""
    return None
    if df1 is None or df2 is None or len(df1) < 30 or len(df2) < 30:
        return None

    try:
        sma_20_1 = df1['close'].rolling(window=20).mean().iloc[-1]
        sma_20_2 = df2['close'].rolling(window=20).mean().iloc[-1]

        price_1 = df1['close'].iloc[-1]
        price_2 = df2['close'].iloc[-1]

        ratio = price_1 / price_2 if df2['close'].iloc[-1] else 0

        COST_FB = {"COMMODITY": 0.0003}  # Kosten für Commodity

        # Wenn Ratio stark von 1.0 abweicht: Mean Reversion Einstieg
        if ratio > 1.05:  # s1 deutlich teurer als s2
            entry_price = (price_1 + price_2) / 2
            stop_loss = entry_price - 1.5 * abs(sma_20_1 - sma_20_2)
            target_1 = entry_price + 2.0 * abs(sma_20_1 - sma_20_2)
            target_2 = sma_20_1  # Rückkehr zur kurzen MA

            risk = abs(entry_price - stop_loss)
            rr = risk > 0 and (target_1 - entry_price) / risk or 1.0

            return {
                'symbol': f"{symbol1}/{symbol2}",
                'timeframe': timeframe,
                'direction': 'SHORT',  # Spread too high: short s1 / long s2
                'entry': round(entry_price, 4),
                'stop_loss': round(stop_loss, 4),
                'target_3': round(target_2, 4),
                'risk_reward_ratio': round(max(rr, 1.0), 2),
                'confidence': 0.65,
                'patterns_voted': [{'type': 'Mean Reversion', 'strength': 'spread_divergence'}],
                'strategy': STRATEGY_CONFIG['COMMODITY']['best'],
                'entry_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'data_timestamp': f"{df1['timestamp'].iloc[-1] if 'timestamp' in df1.columns else 'unknown'} / {df2['timestamp'].iloc[-1] if 'timestamp' in df2.columns else 'unknown'}",
            }
        elif ratio < 0.95:  # s1 deutlich billiger als s2
            entry_price = (price_1 + price_2) / 2
            stop_loss = entry_price + 1.5 * abs(sma_20_1 - sma_20_2)
            target_1 = entry_price - 2.0 * abs(sma_20_1 - sma_20_2)
            target_2 = sma_20_1

            risk = abs(entry_price - stop_loss)
            rr = risk > 0 and (entry_price - target_1) / risk or 1.0

            return {
                'symbol': f"{symbol1}/{symbol2}",
                'timeframe': timeframe,
                'direction': 'LONG',  # Spread too low: long s1 / short s2
                'entry': round(entry_price, 4),
                'stop_loss': round(stop_loss, 4),
                'target_3': round(target_2, 4),
                'risk_reward_ratio': round(max(rr, 1.0), 2),
                'confidence': 0.65,
                'patterns_voted': [{'type': 'Mean Reversion', 'strength': 'spread_divergence'}],
                'strategy': STRATEGY_CONFIG['COMMODITY']['best'],
                'entry_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'data_timestamp': f"{df1['timestamp'].iloc[-1] if 'timestamp' in df1.columns else 'unknown'} / {df2['timestamp'].iloc[-1] if 'timestamp' in df2.columns else 'unknown'}",
            }
    except Exception as e:
        logger.warning(f"Pairs SMA-Fallback Fehler: {e}")

    return None


# ---------------------------------------------------------------------------
# Haupt-Scanning-Funktion
# ---------------------------------------------------------------------------


def scan_asset_class(asset_class: str, symbols: list, scanner: MultiAssetScanner) -> list:
    """
    Scanne eine Asset-Klasse mit ihrer priorisierten Strategie.
    Gibt Liste von Signalen zurück.
    """
    signals = []
    config = STRATEGY_CONFIG.get(asset_class, {})
    commodity_dfs = {}  # Für COMMODITY: Mapping yf-symbol -> df

    if not symbols:
        logger.warning(f"⚠️ Keine Symbole für {asset_class}")
        return signals

    # Zeitframe aus Konfiguration holen
    timeframe = config.get('timeframe', '1d')

    logger.info(f"\n📡 Scanne {asset_class} mit '{config.get('best', 'Unbekannt')}' Strategie")
    logger.info(f"   Zeitframe: {timeframe} | Symbole: {len(symbols)}")

    # COMMODITY: Alle DataFrames vorab holen für Pairs Trading
    if asset_class == 'COMMODITY':
        for symbol in symbols[:12]:
            commodity_yf_symbols = {
                'XAUUSD': ('Gold', 'GC=F'),
                'XAGUSD': ('Silber', 'SI=F'),
                'WTI': ('WTI', 'CL=F'),
                'Brent': ('Brent', 'BZ=F'),
            }
            if symbol in commodity_yf_symbols:
                name, yf_symbol = commodity_yf_symbols[symbol]
                df = scanner.fetch_commodity_data(name, yf_symbol)
                df = nur_fertige_kerzen(df, 'COMMODITY')
                if df is not None and not df.empty:
                    commodity_dfs[yf_symbol] = df
                    time.sleep(0.3)

        # Pairs je Paar EINMAL (vorher pro Symbol wiederholt -> doppelte Signale),
        # dazu Trend-Regel für Gold und Silber einzeln.
        for a, b2, n1, n2 in [('GC=F', 'SI=F', 'Gold', 'Silber'), ('CL=F', 'BZ=F', 'WTI', 'Brent')]:
            if a in commodity_dfs and b2 in commodity_dfs:
                s = check_pairs_trading_strategy(commodity_dfs[a], commodity_dfs[b2], n1, n2, timeframe)
                if s:
                    signals.append(s)
        for yf_symbol, name in [('GC=F', 'XAUUSD'), ('SI=F', 'XAGUSD')]:
            s = check_trend_strategy(commodity_dfs.get(yf_symbol), name, timeframe)
            if s:
                signals.append(s)
        for s in signals:
            logger.info(f"  ✓ {s['symbol']}: {s['direction']} ({s['strategy']})")
        return signals

    # Entsprechenden Recognizer je nach Asset-Klasse wählen
    for symbol in symbols[:12]:  # Limit auf 12 pro Klasse (Rate Limiting)
        try:
            # Daten holen
            if asset_class == 'CRYPTO':
                df = scanner.fetch_crypto_ohlcv(symbol, timeframe=timeframe, limit=300)  # SMA200 + 55 braucht >255
            elif asset_class == 'STOCK':
                df = scanner.fetch_stock_data(symbol)
            elif asset_class == 'FOREX':
                # Forex Paare formatieren
                if '/' in symbol:
                    parts = symbol.split('/')
                    df = scanner.fetch_forex_data(parts[0], parts[1])
                else:
                    continue
            elif asset_class == 'COMMODITY':
                # Rohstoffe - Mappe Scanner-Symbole auf YF-Symbole
                # Scanner gibt XAUUSD, XAGUSD, WTI, Brent zurück
                commodity_yf_symbols = {
                    'XAUUSD': ('Gold', 'GC=F'),
                    'XAGUSD': ('Silber', 'SI=F'),
                    'WTI': ('WTI', 'CL=F'),
                    'Brent': ('Brent', 'BZ=F'),
                }
                if symbol in commodity_yf_symbols:
                    name, yf_symbol = commodity_yf_symbols[symbol]
                    df = commodity_dfs.get(yf_symbol)
                    # Für Signal-Darstellung Namen nutzen
                    signal_symbol = name
                else:
                    continue

                # Symbol für Signal überschreiben
                symbol = signal_symbol

            df = nur_fertige_kerzen(df, asset_class)
            if df is None or df.empty or len(df) < 30:
                logger.warning(f"  ✗ {symbol}: Unzureichende Daten")
                continue

            # Eigene Logik-basierte Signale erzeugen (Pairs Trading hat Priorität vor Consensus)
            # Strategie-spezifische Prüfung
            sig = None
            if asset_class == 'CRYPTO':
                sig = check_trend_strategy(df, symbol, timeframe)
            elif asset_class == 'STOCK':
                sig = check_earnings_momentum_strategy(df, symbol, timeframe)
            # Kein Consensus-Fallback mehr: Muster-Voting ist nicht per Backtest belegt.

            if sig:
                sig['strategy'] = config.get('best', sig.get('strategy', 'Unknown'))
                signals.append(sig)
                logger.info(f"  ✓ {symbol}: {sig['direction']} @ {sig['confidence']*100:.0f}% ({sig['strategy']})")

        except Exception as e:
            logger.error(f"✗ Fehler beim Scannen von {symbol}: {e}")
            continue

        # Klein Pause zwischen API-Aufrufen
        time.sleep(0.3)

    return signals


# ---------------------------------------------------------------------------
# Hauptfunktion
# ---------------------------------------------------------------------------


def main():
    logger.info("="*70)
    logger.info("🚀 TRADING STRATEGY SIGNAL GENERATOR")
    logger.info("="*70)
    logger.info(f"Startzeit: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("Warnung: Alle Daten sind verzögert (free sources). Keine Live-Quotes.")
    logger.info("Signale = technische Fakten, keine Kauf-/Verkaufsempfehlungen.")
    logger.info("="*70)

    # Engine & Scanner initialisieren
    try:
        scanner = MultiAssetScanner(alpha_vantage_key=None)
        health.acquire_lock()
        logger.info("✓ Scanner & Health-Sperre initialisiert")
    except Exception as e:
        logger.error(f"✗ Initialisierungsfehler: {e}")
        return

    try:
        # Alle Assets scannen
        all_assets = scanner.get_all_assets()

        all_signals = []

        # Jede Asset-Klasse scannen
        # FOREX aus: weder BOS noch Trend bestehen den 10J-Test (siehe projects/trading-strategie)
        for asset_class in ['CRYPTO', 'STOCK', 'COMMODITY']:
            symbols = all_assets.get(asset_class, [])
            if not symbols:
                logger.warning(f"⚠️ Keine Symbole für {asset_class} verfügbar")
                continue

            signals = scan_asset_class(asset_class, symbols, scanner)
            all_signals.extend(signals)

        # Signale sortieren und top auswählen
        if all_signals:
            # Nach Konfidenz sortieren
            all_signals.sort(key=lambda s: s.get('confidence', 0), reverse=True)

            logger.info(f"\n📊 GESAMTERGEBNIS: {len(all_signals)} Signale generiert")
            logger.info("-"*70)

            # Top 8 Signale anzeigen und senden
            for i, signal in enumerate(all_signals[:8], 1):
                try:
                    # Signal senden
                    send_signal(signal)

                    # Detaillierte Console-Infos
                    logger.info(f"\n[{i/8*100:.0f}%] {signal['direction']} | {str(signal['symbol'])[-6:]:>6} | {signal['timeframe']}")
                    logger.info(f"    Strategie: {signal.get('strategy', 'N/A')}")
                    logger.info(f"    Entry:  {signal.get('entry', 'N/A')}")
                    logger.info(f"    Stop:   {signal.get('stop_loss', 'N/A')}")
                    logger.info(f"    Target: {signal.get('target_3', 'N/A')}")
                    logger.info(f"    R:R:    1:{signal.get('risk_reward_ratio', 1.0):.2f}")
                    logger.info(f"    Konfidenz: {signal.get('confidence', 0)*100:.1f}%")
                    logger.info(f"    Muster: {', '.join([p['type'][:10] for p in signal.get('patterns_voted', [])[:2]])}")
                    logger.info("-"*40)

                except Exception as e:
                    logger.error(f"Fehler beim Senden des Signals {i}: {e}")

            # Zusammenfassung
            long_signals = len([s for s in all_signals if s.get('direction') == 'LONG'])
            short_signals = len([s for s in all_signals if s.get('direction') == 'SHORT'])
            logger.info(f"\n📈 Gesamt: {len(all_signals)} Signale")
            logger.info(f"   LONG:  {long_signals}")
            logger.info(f"   SHORT: {short_signals}")
            logger.info(f"   Top-Strategien: ")
            strat_counts = {}
            for s in all_signals:
                sname = s.get('strategy', 'Unknown')
                strat_counts[sname] = strat_counts.get(sname, 0) + 1
            for s, c in sorted(strat_counts.items(), key=lambda x: -x[1])[:5]:
                logger.info(f"   - {s}: {c} Signale")

        else:
            logger.warning("⚠️ Keine Signale in diesem Scan generiert")

    except Exception as e:
        logger.error(f"✗ Hauptscan-Fehler: {e}", exc_info=True)

    finally:
        try:
            health.release_lock()
        except Exception:
            pass
        logger.info(f"\n{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Scan abgeschlossen")


if __name__ == "__main__":
    main()
