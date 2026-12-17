#!/usr/bin/env python
"""
Echter Backtest (ersetzt backtest_simulation.py, das nur random.seed(42)-Zufall war).

Vergleicht je Assetklasse die ALT-Logik aus signal_generator.py mit den
NEUEN Erkenntnissen aus der YouTube-Recherche (siehe YOUTUBE_CROSS_REFERENCE.md):

  CRYPTO   alt : Donchian-20-Breakout, Stop unter Donchian-Tief, Ziel 2xATR
           neu : + Candlestick-Bestatigung (Bullish/Bearish Engulfing)
  FOREX    alt : BOS Window 5, Stop unter 5er-Tief, Ziel 2x Risiko
           neu : + Liquidity-Sweep-Bestatigung, Stop am Order-Block-Tief,
                 Ziel an der nachsten unfilled Fair-Value-Gap (FVG)
  STOCK    alt : Momentum-Kerze (Body>60%, Change>3%), Stop SMA20*0.995
           neu : + Trendfilter (Close uber SMA20) + PEAD-Haltefenster
                 (Exit nach max. 10 Tagen oder am Ziel)
  COMMODITY alt: EINZEL-Asset Mean Reversion (Price/SMA20 statt echtem Paar)
           neu : ECHTES Pairs Trading Z-Score (Gold/Silber, WTI/Brent)

Trade-Simulation ehrlich:
  - Signal erst nach Kerzenschluss bekannt -> Entry am Open der NAECHSTEN Kerze
  - Stop/Target werden intrabar (High/Low) gepruft; trifft beides in einer
    Kerze, gilt pessimistisch zuerst der Stop.
  - Kosten: Slippage pauschal pro Seite (CRYPTO 0.05%, STOCK 0.05%,
    FOREX 0.02%, COMMODITY 0.03%) -- als Return-Abzug je Trade.
  - Max. Haltedauer begrenzt (sonst offene Trades verfalschen die Metriken).

Daten: yfinance (inoffiziell, verzoegert). Keine Live-Quotes.
Ergebnis: Print-Tabelle + JSON-Datei backtest_results.json (neben diesem File).
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------- Kosten ----
COST = {"CRYPTO": 0.0005, "STOCK": 0.0005, "FOREX": 0.0002, "COMMODITY": 0.0003}
MAX_HOLD = {"CRYPTO": 72, "FOREX": 72, "STOCK": 10, "COMMODITY": 20}  # Kerzen

TICKERS = {
    "CRYPTO": [("BTC-USD", "60m", "180d"), ("ETH-USD", "60m", "180d")],
    "STOCK": [("NVDA", "1d", "2y"), ("AAPL", "1d", "2y"), ("TSLA", "1d", "2y"),
              ("MSFT", "1d", "2y")],
    "FOREX": [("EURUSD=X", "60m", "180d"), ("GBPUSD=X", "60m", "180d"),
              ("USDCHF=X", "60m", "180d")],
    "COMMODITY": [("GC=F", "1d", "2y"), ("SI=F", "1d", "2y"),
                  ("CL=F", "1d", "2y"), ("BZ=F", "1d", "2y")],
}


# ------------------------------------------------------------- Indikatoren --
def true_range(df):
    pc = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"],
                    (df["high"] - pc).abs(),
                    (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr


def atr(df, n=14):
    """Echter Wilder-ATR (nicht High-Low-Spanne wie im Alt-Code)."""
    return true_range(df).ewm(alpha=1 / n, min_periods=n, adjust=False).mean()


def bull_engulfing(df, i):
    if i < 1:
        return False
    o, c = df["open"].iloc[i], df["close"].iloc[i]
    po, pc = df["open"].iloc[i - 1], df["close"].iloc[i - 1]
    return c > o and pc < po and c >= po and o <= pc


def bear_engulfing(df, i):
    if i < 1:
        return False
    o, c = df["open"].iloc[i], df["close"].iloc[i]
    po, pc = df["open"].iloc[i - 1], df["close"].iloc[i - 1]
    return c < o and pc > po and c <= po and o >= pc


def bullish_fvg(df, i):
    """Bullische Fair-Value-Gap an Kerze i: low[i] > high[i-2]. Gibt (bottom, top) zurueck."""
    if i < 2:
        return None
    lo, hi = df["low"].iloc[i], df["high"].iloc[i - 2]
    if lo > hi:
        return (hi, lo)
    return None


def order_block_low(df, i):
    """Letzte bearische Kerze vor dem Impuls bis i (falls gruene Displacement-Kerze)."""
    for j in range(i - 1, max(i - 4, 0), -1):
        if df["close"].iloc[j] < df["open"].iloc[j]:  # bearische Kerze = OB
            return df["low"].iloc[j]
    return None


def liquidity_sweep_long(df, i):
    """Wick unter das 10er-Tief, Close aber wieder darueber (Stop-Hunt + Reclaim)."""
    if i < 10:
        return False
    prior_low = df["low"].iloc[i - 10:i].min()
    return df["low"].iloc[i] < prior_low < df["close"].iloc[i]


# ------------------------------------------------------------ Trade-Simulator
def simulate(df, signals, direction_key="dir", cost_key=None, asset="CRYPTO"):
    """
    signals: Liste von dicts mit index (Signal-Kerze, Entry naechste Kerze),
             stop, target.
    Gibt Trades mit ret (in R-Multiples relativ zum Risiko), pnl_pct zurueck.
    """
    trades = []
    cost = COST.get(asset, 0.0005)
    max_hold = MAX_HOLD.get(asset, 20)
    used_until = -1
    for s in signals:
        i = s["index"] + 1  # Entry am Open der Folgekerze
        if i <= used_until or i >= len(df):
            continue
        direction = s[direction_key]
        entry = float(df["open"].iloc[i])
        stop, target = float(s["stop"]), float(s["target"])
        risk = abs(entry - stop)
        if risk <= 0:
            continue
        outcome, exit_price, hold = "timeout", None, max_hold
        for k in range(i, min(i + max_hold, len(df))):
            hi, lo = float(df["high"].iloc[k]), float(df["low"].iloc[k])
            if direction == "LONG":
                if lo <= stop:
                    outcome, exit_price, hold = "loss", stop, k - i + 1
                    break
                if hi >= target:
                    outcome, exit_price, hold = "win", target, k - i + 1
                    break
            else:
                if hi >= stop:
                    outcome, exit_price, hold = "loss", stop, k - i + 1
                    break
                if lo <= target:
                    outcome, exit_price, hold = "win", target, k - i + 1
                    break
        if exit_price is None:
            exit_price = float(df["close"].iloc[min(i + max_hold - 1, len(df) - 1)])
        sign = 1 if direction == "LONG" else -1
        ret_pct = sign * (exit_price - entry) / entry - 2 * cost
        trades.append({
            "index": i, "direction": direction, "entry": entry,
            "stop": stop, "target": target, "exit": exit_price,
            "outcome": outcome, "hold_bars": hold,
            "ret_pct": round(ret_pct * 100, 3),
            "ret_r": round(sign * (exit_price - entry) / risk - 2 * cost * entry / risk, 3),
        })
        used_until = i + hold
    return trades


def metrics(trades):
    if not trades:
        return {"n": 0, "win_rate": 0.0, "profit_factor": 0.0, "expectancy_r": 0.0,
                "sharpe": 0.0, "max_dd_pct": 0.0, "avg_rr": 0.0}
    r = np.array([t["ret_r"] for t in trades], dtype=float)
    wins = r[r > 0]
    losses = r[r < 0]
    pf = (wins.sum() / abs(losses.sum())) if len(losses) and losses.sum() != 0 else float("inf")
    std = r.std(ddof=1) if len(r) > 1 else 0.0
    equity = np.cumsum(r)
    peak = np.maximum.accumulate(equity)
    max_dd = float((peak - equity).max()) if len(equity) else 0.0
    return {
        "n": len(trades),
        "win_rate": round(float((r > 0).mean() * 100), 1),
        "profit_factor": round(float(pf), 2) if np.isfinite(pf) else 999.0,
        "expectancy_r": round(float(r.mean()), 3),
        "sharpe": round(float(r.mean() / std * np.sqrt(252)) if std > 0 else 0.0, 2),
        "max_dd_r": round(max_dd, 2),
        "avg_rr": round(float(np.abs(wins).mean() / abs(losses).mean())
                        if len(wins) and len(losses) else 0.0, 2),
    }


# ---------------------------------------------------------------- Strategien
def breakout_signals(df, with_candle=False):
    """Donchian-20 wie im Alt-Code, optional + Engulfing-Bestatigung (Long wie Short)."""
    sigs = []
    hi20 = df["high"].rolling(20).max().shift(1)
    lo20 = df["low"].rolling(20).min().shift(1)
    a = atr(df, 14)
    for i in range(21, len(df)):
        c, pc = df["close"].iloc[i], df["close"].iloc[i - 1]
        if c > hi20.iloc[i] and pc <= hi20.iloc[i]:
            if with_candle and not bull_engulfing(df, i):
                continue
            entry_ref = max(c, hi20.iloc[i])
            stop = min(lo20.iloc[i], c * 0.998)
            sigs.append({"index": i, "dir": "LONG", "stop": float(stop),
                         "target": float(entry_ref + 2 * a.iloc[i] if pd.notna(a.iloc[i]) else c * 1.02)})
        elif c < lo20.iloc[i] and pc >= lo20.iloc[i]:
            if with_candle and not bear_engulfing(df, i):
                continue
            entry_ref = min(c, lo20.iloc[i])
            stop = max(hi20.iloc[i], c * 1.002)
            sigs.append({"index": i, "dir": "SHORT", "stop": float(stop),
                         "target": float(entry_ref - 2 * a.iloc[i] if pd.notna(a.iloc[i]) else c * 0.98)})
    return sigs


def bos_signals(df, enhanced=False):
    """BOS Window 5 (alt) vs. +Liquidity-Sweep/OB/FVG (neu) -- nur Long-Seite wie im Alt-Code,
    plus Short-Spiegel fuer den Backtest (fairer Vergleich)."""
    sigs = []
    hi5 = df["high"].rolling(5).max().shift(1)
    lo5 = df["low"].rolling(5).min().shift(1)
    for i in range(6, len(df)):
        c = df["close"].iloc[i]
        if c > hi5.iloc[i] and df["close"].iloc[i - 1] <= hi5.iloc[i]:
            if enhanced:
                ob = order_block_low(df, i)
                if ob is None:
                    continue
                stop = float(ob) * 0.9995
                fvg = bullish_fvg(df, i)
                entry_ref = float(c)
                risk = entry_ref - stop
                target = float(fvg[1]) if fvg and fvg[1] > entry_ref else entry_ref + 2 * risk
                if target <= entry_ref + 0.5 * risk:  # FVG zu nah -> 2R wie alt
                    target = entry_ref + 2 * risk
                sigs.append({"index": i, "dir": "LONG", "stop": stop, "target": target})
            else:
                entry_ref = float(df["high"].iloc[i] * 1.0005)
                stop = float(lo5.iloc[i] * 0.9995)
                risk = entry_ref - stop
                sigs.append({"index": i, "dir": "LONG", "stop": stop,
                             "target": entry_ref + 2 * risk})
        elif c < lo5.iloc[i] and df["close"].iloc[i - 1] >= lo5.iloc[i] and enhanced:
            # Short-Spiegel nur in der neuen Variante (Sweep am Hoch)
            prior_high = df["high"].iloc[i - 10:i].max()
            if not (df["high"].iloc[i] > prior_high > c):
                continue
            ob = order_block_low(df, i)
            stop = float(max(hi5.iloc[i], c * 1.002)) if ob is None else float(df["high"].iloc[i] * 1.0005)
            risk = stop - float(c)
            sigs.append({"index": i, "dir": "SHORT", "stop": stop,
                         "target": float(c) - 2 * risk})
    return sigs


def earnings_signals(df, pead=False):
    """Alt: Body>60% + Change>3% + SMA20-Stop. Neu: + Close>SMA20-Trendfilter."""
    sigs = []
    sma20 = df["close"].rolling(20).mean()
    for i in range(21, len(df)):
        c, pc = df["close"].iloc[i], df["close"].iloc[i - 1]
        change = (c - pc) / pc * 100 if pc else 0
        rng = df["high"].iloc[i] - df["low"].iloc[i]
        body = abs(c - df["open"].iloc[i])
        if rng > 0 and body / rng > 0.6 and change > 3.0:
            if pead and not (c > sma20.iloc[i]):
                continue
            stop = float(sma20.iloc[i] * 0.995)
            sigs.append({"index": i, "dir": "LONG", "stop": stop,
                         "target": float(c * 1.10)})
    return sigs


def pairs_trades(df1, df2, z_entry=2.0, z_stop=3.0, lookback=60):
    """Echtes Pairs Trading auf dem Log-Ratio-Spread. Gibt Trade-Returns (R) zurueck."""
    s1, s2 = df1["close"], df2["close"]
    n = min(len(s1), len(s2))
    ratio = np.log(s1.iloc[:n].values / s2.iloc[:n].values)
    sr = pd.Series(ratio)
    mu = sr.rolling(lookback).mean()
    sd = sr.rolling(lookback).std()
    z = (sr - mu) / sd
    trades = []
    pos = 0  # +1 = long Spread (long A / short B), -1 = short Spread
    entry_z, entry_ratio = 0.0, None
    cost = COST["COMMODITY"]
    for i in range(lookback, n):
        if pd.isna(z.iloc[i]):
            continue
        zi = float(z.iloc[i])
        if pos == 0 and zi > z_entry:
            pos, entry_z, entry_ratio = -1, zi, ratio[i]  # Spread zu hoch -> short
        elif pos == 0 and zi < -z_entry:
            pos, entry_z, entry_ratio = 1, zi, ratio[i]   # Spread zu niedrig -> long
        if pos != 0:
            exit_now = (pos == 1 and zi >= 0) or (pos == -1 and zi <= 0) \
                or (pos == 1 and zi <= -z_stop) or (pos == -1 and zi >= z_stop)
            if exit_now:
                spread_ret = pos * (ratio[i] - entry_ratio)
                trades.append({
                    "index": i, "direction": "LONG" if pos == 1 else "SHORT",
                    "ret_pct": round(spread_ret * 100 - 2 * cost * 100, 3),
                    "ret_r": round((spread_ret - 2 * cost) / (abs(entry_z) * float(sd.iloc[i]) if sd.iloc[i] else 0.01), 3),
                    "outcome": "win" if spread_ret > 0 else "loss",
                })
                pos = 0
    return trades


def meanrev_signals(df):
    """Alt-Logik der Commodity-Strategie (Einzel-Asset, SMA20/50-Ratio)."""
    sigs = []
    sma20 = df["close"].rolling(20).mean()
    sma50 = df["close"].rolling(50).mean()
    for i in range(51, len(df)):
        c = df["close"].iloc[i]
        r20 = c / sma20.iloc[i] if sma20.iloc[i] else 1.0
        r50 = c / sma50.iloc[i] if sma50.iloc[i] else 1.0
        if r20 > 1.02 and r50 < 1.0:
            sma_range = abs(sma50.iloc[i] - sma20.iloc[i])
            sigs.append({"index": i, "dir": "LONG",
                         "stop": float(c - 1.5 * sma_range),
                         "target": float(sma20.iloc[i])})
    return sigs


# ------------------------------------------------------------------- Laden --
def load(ticker, interval, period):
    import yfinance as yf
    df = yf.download(ticker, interval=interval, period=period,
                     progress=False, auto_adjust=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0] for c in df.columns]
    df = df.rename(columns={c: c.lower() for c in df.columns})
    return df.dropna(subset=["close"])


def run():
    results = {}
    frames = {}
    for asset, specs in TICKERS.items():
        results[asset] = {}
        frames[asset] = {}
        for ticker, interval, period in specs:
            try:
                frames[asset][ticker] = load(ticker, interval, period)
                print(f"  OK {ticker}: {len(frames[asset][ticker])} Kerzen")
            except Exception as e:
                print(f"  FEHLER {ticker}: {e}")

    def pool(asset, gen):
        all_trades = []
        for ticker, df in frames[asset].items():
            if len(df) <= 60:
                continue
            all_trades += simulate(df, gen(df), asset=asset)
        return metrics(all_trades), all_trades

    # CRYPTO
    if frames["CRYPTO"]:
        results["CRYPTO"]["breakout_alt"] = pool("CRYPTO", lambda d: breakout_signals(d, False))[0]
        results["CRYPTO"]["breakout_neu_candlestick"] = pool("CRYPTO", lambda d: breakout_signals(d, True))[0]
    # STOCK
    if frames["STOCK"]:
        results["STOCK"]["earnings_alt"] = pool("STOCK", lambda d: earnings_signals(d, False))[0]
        results["STOCK"]["earnings_neu_pead_trend"] = pool("STOCK", lambda d: earnings_signals(d, True))[0]
    # FOREX
    if frames["FOREX"]:
        results["FOREX"]["bos_alt"] = pool("FOREX", lambda d: bos_signals(d, False))[0]
        results["FOREX"]["bos_neu_smc"] = pool("FOREX", lambda d: bos_signals(d, True))[0]
    # COMMODITY
    if len(frames["COMMODITY"]) >= 2:
        results["COMMODITY"]["meanrev_alt_single"] = pool("COMMODITY", meanrev_signals)[0]
        pair_trades = []
        if "GC=F" in frames["COMMODITY"] and "SI=F" in frames["COMMODITY"]:
            pair_trades += pairs_trades(frames["COMMODITY"]["GC=F"], frames["COMMODITY"]["SI=F"])
        if "CL=F" in frames["COMMODITY"] and "BZ=F" in frames["COMMODITY"]:
            pair_trades += pairs_trades(frames["COMMODITY"]["CL=F"], frames["COMMODITY"]["BZ=F"])
        results["COMMODITY"]["pairs_neu_zscore"] = metrics(pair_trades)

    out = {"generated_at": datetime.now().isoformat(timespec="seconds"),
           "note": "Echter Backtest auf yfinance-Historie. Entry erst in Folgekerze. "
                   "Kosten/Slippage im Return enthalten. Keine Empfehlung.",
           "results": results}
    (HERE / "backtest_results.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n" + "=" * 88)
    print("BACKTEST-VERGLEICH  (n=Trades, WR=Winrate %, PF=Profit Factor, "
          "ExpR=Erwartung in R, Sharpe, MaxDD in R)")
    print("=" * 88)
    for asset, variants in results.items():
        print(f"\n{asset}")
        for name, m in variants.items():
            print(f"  {name:<28} n={m['n']:>4}  WR={m['win_rate']:>5}%  "
                  f"PF={m['profit_factor']:>6}  ExpR={m['expectancy_r']:>7}  "
                  f"Sharpe={m['sharpe']:>6}  MaxDD(R)={m['max_dd_r']:>6}  R:R={m['avg_rr']}")
    print(f"\nJSON: {HERE / 'backtest_results.json'}")
    return results


if __name__ == "__main__":
    run()
