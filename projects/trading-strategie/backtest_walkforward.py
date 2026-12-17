"""Mehrjahres-Backtest (10 Jahre, taeglich) mit getrenntem Test-Zeitraum.
Erste 60% = Einstellung (in-sample), letzte 40% = ungesehener Test (out-of-sample).
Nutzt die Logik/Kosten aus strategyanalyst/backtest_real.py. Aufruf: python backtest_walkforward.py
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "strategyanalyst"))
import backtest_real as b

# Breite Liste inkl. schwacher Werte, um Auswahl-Verzerrung zu senken
STOCKS = ["NVDA","AAPL","MSFT","TSLA","AMZN","GOOGL","META","JPM","XOM","WMT","MCD","AVGO",
 "INTC","PFE","T","VZ","BA","DIS","KO","PEP","IBM","CSCO","CVX","GE","F","GM","C","BAC","WFC",
 "MRK","JNJ","PG","HD","NKE","SBUX","CAT","MMM","ORCL","AMD","NFLX","CRM","ADBE","UNH","CVS","WBA","KHC"]
PAIRS = [("GC=F","SI=F"),("CL=F","BZ=F")]

def split(trades, cut):
    return [t for t in trades if t["index"] < cut], [t for t in trades if t["index"] >= cut]

def pct(tr):
    p = [t["ret_pct"] for t in tr]
    return {"n": len(p), "avg_pct_pro_trade": round(sum(p)/len(p), 3) if p else 0.0,
            "summe_pct": round(sum(p), 1), "schlechtester_pct": round(min(p), 2) if p else 0.0}

def row(name, ins, oos):
    return {"strategie": name, "in_sample": b.metrics(ins), "out_of_sample": b.metrics(oos),
            "pct_in": pct(ins), "pct_oos": pct(oos)}

def main():
    out = []
    ins_all, oos_all = [], []
    for t in STOCKS:
        df = b.load(t, "1d", "10y")
        if len(df) < 300: continue
        tr = b.simulate(df, b.earnings_signals(df, pead=False), asset="STOCK")
        i, o = split(tr, int(len(df)*0.6)); ins_all += i; oos_all += o
    out.append(row("Aktien Earnings-Momentum", ins_all, oos_all))
    ins_all, oos_all = [], []
    for a, c in PAIRS:
        d1, d2 = b.load(a, "1d", "10y"), b.load(c, "1d", "10y")
        d1, d2 = d1[d1.close > 0], d2[d2.close > 0]  # WTI war 2020 negativ -> log ungueltig
        tr = b.pairs_trades(d1, d2)
        i, o = split(tr, int(min(len(d1), len(d2))*0.6)); ins_all += i; oos_all += o
    out.append(row("Rohstoff-Pairs Z-Score", ins_all, oos_all))
    (HERE / "backtest_walkforward.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for r in out:
        print(r["strategie"])
        for k in ("in_sample", "out_of_sample", "pct_in", "pct_oos"): print(" ", k, r[k])

if __name__ == "__main__":
    main()
