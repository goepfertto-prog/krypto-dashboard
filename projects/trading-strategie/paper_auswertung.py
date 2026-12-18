"""Tägliche Paper-Trading-Auswertung.
Liest offene Signale ('pending') aus dem Scanner-Log, lädt Tageskerzen (yfinance) und trägt ein:
win = Ziel zuerst erreicht, loss = Stop zuerst (oder beides am selben Tag), timeout = nach 60 Tagen keins.
Danach Statistik je Strategie in paper_stats.json. Aufruf: python paper_auswertung.py
"""
import json
from datetime import datetime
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
    """candles: Liste (high, low, close) NACH dem Signaltag. -> (outcome, exit) oder None wenn noch offen."""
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


def main():
    import yfinance as yf
    rows = [json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines() if l.strip()]
    cache, changed = {}, 0
    for r in rows:
        if r.get("outcome") != "pending" or str(r.get("timestamp", "")) < START:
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
            df = yf.download(t, period="1y", interval="1d", progress=False, auto_adjust=False)
            if hasattr(df.columns, "levels"):
                df.columns = [c[0] for c in df.columns]
            cache[t] = df
        df = cache[t]
        after = df[df.index.date > day]  # erst ab dem Folgetag zählen (konservativ)
        res = decide(r["direction"], stop, target,
                     list(zip(after["High"], after["Low"], after["Close"])))
        if res:
            outcome, exit_price = res
            sign = 1 if r["direction"] == "LONG" else -1
            r.update(outcome=outcome, exit=round(float(exit_price), 6),
                     ret_pct=round(sign * (float(exit_price) - entry) / entry * 100, 2),
                     evaluated=datetime.now().strftime("%Y-%m-%d"))
            changed += 1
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
