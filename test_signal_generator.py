#!/usr/bin/env python
"""Unit-Tests für signal_generator Strategien"""
import pandas as pd
import pytest
import sys
from pathlib import Path

# Mock imports um Module zu laden ohne echte Verbindungen
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent / "projects" / "engine"))

# Wir testen nur die Hilfsfunktionen und Strategie-Logik isoliert, ohne PatternRecognizer-Import zu triggern
# (Die Importe in signal_generator.py sind defensiv mit try/except behandelt)

def make_df(ohlc_list):
    """Erstelle DataFrame aus Liste von (open, high, low, close)"""
    data = {
        'open': [x[0] for x in ohlc_list],
        'high': [x[1] for x in ohlc_list],
        'low': [x[2] for x in ohlc_list],
        'close': [x[3] for x in ohlc_list],
    }
    return pd.DataFrame(data)


def test_bull_engulfing():
    from signal_generator import bull_engulfing
    df = make_df([
        (100, 101, 99, 99.5),   # rote Kerze
        (99, 102, 98, 101),     # grüne schließt über prev open und unter prev close? Nein - needs check
    ])
    # Bullish Engulfing: c > o, pc < po, c >= po, o <= pc
    # Kerze 0: o=100, c=99.5 (rot)
    # Kerze 1: o=99, c=101 (grün, o <= pc=99.5 ✓, c >= po=100 ✓)
    assert bull_engulfing(df, 1) == True

    # Kein Engulfing
    df2 = make_df([
        (100, 101, 99, 100.5),
        (100, 102, 99, 101),
    ])
    assert bull_engulfing(df2, 1) == False


def test_bear_engulfing():
    from signal_generator import bear_engulfing
    df = make_df([
        (99, 102, 98, 101),     # grüne Kerze
        (102, 103, 98, 99.5),   # rote Kerze, o >= pc=101 ✓, c <= po=99 ✓? c=99.5 > 99 -> False
    ])
    # c=99.5, po=99 -> c <= po ist False
    assert bear_engulfing(df, 1) == False

    df2 = make_df([
        (99, 102, 98, 101),
        (102, 103, 98, 98.5),   # c=98.5 <= po=99 ✓, o=102 >= pc=101 ✓
    ])
    assert bear_engulfing(df2, 1) == True


def test_bullish_fvg():
    from signal_generator import bullish_fvg
    df = make_df([
        (100, 105, 100, 104),   # high=105
        (104, 106, 103, 105),
        (105, 110, 106, 109),   # low=106 > high[i-2]=105 -> FVG (105, 106)
    ])
    result = bullish_fvg(df, 2)
    assert result == (105, 106)


def test_breakout_strategy_requires_engulfing():
    """Breakout ohne Engulfing sollte kein Signal geben."""
    from signal_generator import check_breakout_strategy

    # Erstelle 50 Kerzen mit flachen Preisen, dann ein Breakout ohne Engulfing
    base = [(100, 101, 99, 100)] * 50
    # Breakout-Kerze: schließt über 20er-Hoch (101), aber kein Engulfing (prev auch grün)
    base.append((100.5, 103, 100, 102))  # kein bull engulfing (prev nicht rot)
    df = make_df(base)
    sig = check_breakout_strategy(df, 'BTC-USD', '1h')
    assert sig is None, "Breakout ohne Engulfing sollte verworfen werden"


def test_earnings_momentum_no_sma_filter():
    """PEAD ohne Trendfilter: starke Kerze gibt Signal auch wenn unter SMA20."""
    from signal_generator import check_earnings_momentum_strategy

    # 30 Kerzen bei ~100, letzte Kerze +4% mit starkem Körper
    base = [(100, 101, 99, 100)] * 29
    base.append((100, 105, 100, 104))  # +4%, body=4, range=5 -> ratio 0.8
    df = make_df(base)
    sig = check_earnings_momentum_strategy(df, 'AAPL', '1d')
    assert sig is not None
    assert sig['direction'] == 'LONG'


def test_pairs_trading_zscore_download_fallback():
    """Pairs Trading Fallback: SMA-Divergenz (scipy nicht nötig)"""
    from signal_generator import check_pairs_trading_strategy

    # Erstelle zwei Serien die stark divergieren
    s1_up = [(100 + i*0.5, 101 + i*0.5, 99 + i*0.5, 100 + i*0.5) for i in range(70)]
    s2_flat = [(100, 101, 99, 100)] * 70
    df1 = make_df(s1_up)
    df2 = make_df(s2_flat)

    sig = check_pairs_trading_strategy(df1, df2, 'Gold', 'Silber', '1d')
    # Kann None sein (Z-Score nicht extrem) oder ein Signal - nur prüfen dass kein Crash
    if sig is not None:
        assert 'pair_zscore' in sig or 'patterns_voted' in sig


def test_bos_strategy():
    from signal_generator import check_bos_strategy

    # Basis: flache Kerzen, letzte bricht über 5er-Hoch
    base = [(100, 101, 99, 100)] * 30
    base.append((100, 103, 100, 102))  # high 103 > prev 5er high 101
    df = make_df(base)
    sig = check_bos_strategy(df, 'EURUSD=X', '1h')
    assert sig is not None
    assert sig['direction'] == 'LONG'
    assert sig['entry'] > sig['stop_loss']  # Long: entry über stop


if __name__ == '__main__':
    pytest.main([__file__, '-v'])


def test_pairs_stop_ist_positiv():
    import numpy as np, pandas as pd
    import signal_generator as sg
    rng = np.random.default_rng(1)
    base = 100 + np.cumsum(rng.normal(0, 1, 200))
    a = base.copy(); a[-1] *= 1.08  # Spread reisst aus
    df1 = pd.DataFrame({'close': a}); df2 = pd.DataFrame({'close': base})
    s = sg.check_pairs_trading_strategy(df1, df2, 'A', 'B', '1d')
    assert s is None or (s['stop_loss'] > 0 and s['target_3'] > 0 and s['risk_reward_ratio'] >= 1.0)


def test_trend_strategy_long_und_short():
    import numpy as np, pandas as pd
    import signal_generator as sg
    up = np.linspace(100, 200, 300)
    df = pd.DataFrame({'open': up, 'high': up * 1.01, 'low': up * 0.99, 'close': up})
    df.loc[299, ['close', 'high']] = [215, 216]  # Ausbruch über 55-Tage-Hoch
    s = sg.check_trend_strategy(df, 'BTC/USDT', '1d')
    assert s and s['direction'] == 'LONG' and 0 < s['stop_loss'] < s['entry'] < s['target_3']
    down = up[::-1].copy()
    df2 = pd.DataFrame({'open': down, 'high': down * 1.01, 'low': down * 0.99, 'close': down})
    df2.loc[299, ['close', 'low']] = [90, 89]
    s2 = sg.check_trend_strategy(df2, 'XAUUSD', '1d')
    assert s2 and s2['direction'] == 'SHORT' and s2['target_3'] < s2['entry'] < s2['stop_loss']
    assert sg.check_trend_strategy(df.iloc[:200], 'X', '1d') is None  # zu wenig Daten


def test_nur_fertige_kerzen():
    import pandas as pd
    import signal_generator as sg
    krypto = pd.DataFrame({'timestamp': pd.to_datetime(['2026-12-16', '2026-12-17']), 'close': [1, 2]})
    # 17.12. 09:00 UTC: heutige Krypto-Kerze läuft noch -> weg
    assert len(sg.nur_fertige_kerzen(krypto, 'CRYPTO', pd.Timestamp('2026-12-17 09:00', tz='UTC'))) == 1
    # 18.12. 00:05 UTC: Kerze vom 17. ist fertig -> bleibt
    assert len(sg.nur_fertige_kerzen(krypto, 'CRYPTO', pd.Timestamp('2026-12-18 00:05', tz='UTC'))) == 2
    aktie = pd.DataFrame({'timestamp': pd.DatetimeIndex(['2026-12-16', '2026-12-17']).tz_localize('America/New_York'), 'close': [1, 2]})
    # 21:30 UTC = 16:30 ET -> US-Kerze fertig
    assert len(sg.nur_fertige_kerzen(aktie, 'STOCK', pd.Timestamp('2026-12-17 21:30', tz='UTC'))) == 2
    # 20:00 UTC = 15:00 ET -> Handel läuft noch
    assert len(sg.nur_fertige_kerzen(aktie, 'STOCK', pd.Timestamp('2026-12-17 20:00', tz='UTC'))) == 1
    # Gold: 21:30 UTC = 16:30 ET -> Futures-Tag noch offen (Schluss 17:00 ET)
    assert len(sg.nur_fertige_kerzen(aktie, 'COMMODITY', pd.Timestamp('2026-12-17 21:30', tz='UTC'))) == 1


def test_signal_ist_gueltig():
    import signal_generator as sg
    assert sg.signal_ist_gueltig({'direction': 'LONG', 'entry': 100, 'stop_loss': 95, 'target_3': 110})[0]
    assert sg.signal_ist_gueltig({'direction': 'SHORT', 'entry': 100, 'stop_loss': 105, 'target_3': 90})[0]
    assert not sg.signal_ist_gueltig({'direction': 'LONG', 'entry': 100, 'stop_loss': 95, 'target_3': 90})[0]
    assert not sg.signal_ist_gueltig({'direction': 'SHORT', 'entry': 100, 'stop_loss': 105, 'target_3': 110})[0]
    assert not sg.signal_ist_gueltig({'direction': 'LONG', 'entry': 100, 'stop_loss': 95, 'target_3': -5})[0]
    assert not sg.signal_ist_gueltig({'direction': 'LONG', 'entry': None, 'stop_loss': 95, 'target_3': 110})[0]
    # Stop auf der falschen Seite (Fall JPM 18.12.2026)
    assert not sg.signal_ist_gueltig({'direction': 'LONG', 'entry': 300.9, 'stop_loss': 310.29, 'target_3': 330.99})[0]
    assert not sg.signal_ist_gueltig({'direction': 'SHORT', 'entry': 100, 'stop_loss': 95, 'target_3': 90})[0]
    assert not sg.signal_ist_gueltig({'direction': 'LONG', 'entry': 100, 'stop_loss': None, 'target_3': 110})[0]


def test_earnings_momentum_kein_signal_wenn_stop_ueber_entry():
    """Kurs unter SMA20 -> Stop (SMA20) läge über dem Einstieg -> kein Signal."""
    from signal_generator import check_earnings_momentum_strategy
    base = [(110, 111, 109, 110)] * 29
    base.append((100, 105, 100, 104))  # +4 % gegenüber Vortag 100? Vortag 110 -> wird unten angepasst
    base[-2] = (100, 101, 99, 100)
    df = make_df(base)
    assert check_earnings_momentum_strategy(df, 'JPM', '1d') is None


def test_earnings_momentum_rr_berechnet():
    from signal_generator import check_earnings_momentum_strategy
    base = [(100, 101, 99, 100)] * 29
    base.append((100, 105, 100, 104))
    sig = check_earnings_momentum_strategy(make_df(base), 'AAPL', '1d')
    assert sig and 0 < sig['stop_loss'] < sig['entry'] < sig['target_3']
    rr = (sig['target_3'] - sig['entry']) / (sig['entry'] - sig['stop_loss'])
    assert abs(sig['risk_reward_ratio'] - rr) < 0.05


def test_gleiches_offenes_signal_nur_einmal(tmp_path):
    import json, signal_generator as sg
    log = tmp_path / "log.jsonl"
    e = {'symbol': 'JPM', 'direction': 'LONG', 'strategy': 'X', 'entry': 100, 'stop_loss': 95, 'target_3': 110}
    assert not sg.ist_schon_offen(e, log)
    log.write_text(json.dumps(dict(e, outcome='pending')) + "\n", encoding='utf-8')
    assert sg.ist_schon_offen(e, log)
    assert not sg.ist_schon_offen(dict(e, entry=101), log)
    log.write_text(json.dumps(dict(e, outcome='win')) + "\n", encoding='utf-8')
    assert not sg.ist_schon_offen(e, log)
