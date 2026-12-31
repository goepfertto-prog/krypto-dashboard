"""Tägliche Paper-Trading-Auswertung der ALTEN Signale (mit festem Ziel). Neue Signale (Feld "zentrale") bucht signal_zentrale.py.
Liest offene Signale aus dem Scanner-Log, lädt Tageskerzen (yfinance, Krypto von Binance) und trägt ein:
win = Ziel zuerst erreicht, loss = Stop zuerst (oder beides am selben Tag), timeout = nach 60 Tagen keins.
Ausgewertet werden alle Signale, die Statistik zählt weiter erst ab dem Neustart am 17.12.2026.
Danach Statistik je Strategie in paper_stats.json. Aufruf: python paper_auswertung.py
"""
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOG = HERE.parent / "engine" / "core_engine" / "signal_log.jsonl"
MAX_DAYS = 60
START = "2026-12-17 09:31"  # Neustart mit getesteten Regeln; ältere Einträge = altes, fehlerhaftes System
SPECIAL = {"XAUUSD": "GC=F", "XAGUSD": "SI=F", "GOLD/SILBER": "GC=F", "WTI/BRENT": "CL=F",
           "GOLD": "GC=F", "SILBER": "SI=F", "WTI": "CL=F", "BRENT": "BZ=F"}


def yf_ticker(symbol):
    s = str(symbol).strip()
    if "\n" in s or not s:
        return None  # kaputte Alt-Einträge (pandas-Ausgabe statt Symbol)
    if s.upper() in SPECIAL:
        return SPECIAL[s.upper()]
    if s.endswith("/USDT"):
        return s.split("/")[0] + "-USD"
    if "/" in s and len(s) == 7:  # EUR/USD
        return s.replace("/", "") + "=X"
    return s


def decide(direction, stop, target, candles):
    """candles: Liste (high, low, close) ab dem ersten Prüftag. -> (outcome, exit) oder None wenn noch offen."""
    for n, (h, l, c) in enumerate(candles[:MAX_DAYS], 1):
        if direction == "LONG":
            if l <= stop:
                return "loss", stop
            if h >= target:
                return "win", target
        else:
            if h >= stop:
                return "loss", stop
            if l <= target:
                return "win", target
        if n == MAX_DAYS:
            return "timeout", c
    return None


def erster_pruef_tag(timestamp, ticker):
    """Erster Handelstag, der zählt. Aktien-Signale aus der Nacht (vor 8 Uhr) entstehen vor Börsenbeginn: Der Tag zählt schon mit.
    Sonst enthielte die Tageskerze Kurse von vor dem Signal, dann erst ab dem Folgetag. Krypto, Währungen und
    Rohstoffe (Kürzel mit -USD, =X, =F) handeln auch nachts, dort immer ab dem Folgetag."""
    zeit = datetime.fromisoformat(str(timestamp))
    aktie = not ticker.endswith(("-USD", "=X", "=F"))
    return zeit.date() if aktie and zeit.hour < 8 else zeit.date() + timedelta(days=1)


def binance_tage(symbol):
    """Tageskerzen eines USDT-Paares. Yahoo führt unter manchen Kürzeln (PEPE-USD, ARB-USD) andere Coins."""
    import pandas as pd
    import requests
    x = requests.get("https://data-api.binance.vision/api/v3/klines", timeout=30,
                     params={"symbol": symbol.replace("/", ""), "interval": "1d", "limit": 400}).json()
    d = pd.DataFrame([[float(v) for v in z[1:5]] for z in x], columns=["Open", "High", "Low", "Close"], index=pd.to_datetime([z[0] for z in x], unit="ms"))
    return d[d.index < pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()]


def main():
    import yfinance as yf
    rows = [json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines() if l.strip()]
    cache, changed = {}, 0
    for r in rows:
        # Ergebnisse ohne Ausstiegskurs stammen vom alten, fehlerhaften System: neu auswerten
        if r.get("zentrale") or (r.get("outcome") not in ("pending", None) and r.get("exit") is not None):
            continue
        t = yf_ticker(r.get("symbol"))
        try:
            entry, stop, target = float(r["entry"]), float(r["stop_loss"]), float(r["target_3"])
            day = datetime.fromisoformat(str(r["timestamp"])).date()
        except Exception:
            continue
        if not t or stop <= 0 or target <= 0:
            continue
        if t not in cache:
            try:
                if str(r["symbol"]).endswith("/USDT"):
                    df = binance_tage(r["symbol"])
                else:
                    df = yf.download(t, period="1y", interval="1d", progress=False, auto_adjust=False)
                    if hasattr(df.columns, "levels"):
                        df.columns = [c[0] for c in df.columns]
            except Exception as ex:
                print(f"{t}: {type(ex).__name__} {str(ex)[:80]}")
                df = None
            cache[t] = df
        df = cache[t]
        if df is None or df.empty:
            continue
        am_tag = df[df.index.date <= day]
        if am_tag.empty or not .7 < entry / float(am_tag["Close"].iloc[-1]) < 1.4:
            continue  # Kürzel passt nicht zum Kurs des Signals
        after = df[df.index.date >= erster_pruef_tag(r["timestamp"], t)]
        kerzen, res = list(zip(after["High"], after["Low"], after["Close"])), None
        for n in range(1, len(kerzen) + 1):
            res = decide(r["direction"], stop, target, kerzen[:n])
            if res:
                break
        if res:
            outcome, exit_price = res
            sign = 1 if r["direction"] == "LONG" else -1
            r.update(outcome=outcome, exit=round(float(exit_price), 10),
                     ret_pct=round(sign * (float(exit_price) - entry) / entry * 100, 2),
                     evaluated=after.index[n - 1].strftime("%Y-%m-%d"))
            changed += 1
        elif r.get("outcome") not in ("pending", None):
            r["outcome"] = None  # weder Ziel noch Stop erreicht: offen
    # shortcut: Datei wird komplett neu geschrieben; schreibt der Scanner genau in dieser Sekunde, geht 1 Zeile verloren
    tmp = LOG.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    tmp.replace(LOG)

    stats = {}
    for r in rows:
        if r.get("outcome") in ("win", "loss", "timeout", "pending") and str(r.get("timestamp", "")) >= START:
            s = stats.setdefault(r.get("strategy") or "unbekannt",
                                 {"win": 0, "loss": 0, "timeout": 0, "pending": 0, "summe_pct": 0.0})
            s[r["outcome"]] += 1
            s["summe_pct"] = round(s["summe_pct"] + float(r.get("ret_pct") or 0), 2)
    for s in stats.values():
        done = s["win"] + s["loss"] + s["timeout"]
        s["trefferquote_pct"] = round(s["win"] / done * 100, 1) if done else None
    out = {"stand": datetime.now(ZoneInfo("Europe/Berlin")).strftime("%Y-%m-%d %H:%M"), "neu_ausgewertet": changed, "je_strategie": stats}
    (HERE / "paper_stats.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
