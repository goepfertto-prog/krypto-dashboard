"""Trend-Test (10 Jahre, taeglich): Donchian-55-Ausbruch nur in Richtung SMA200, Stop 2xATR, Ziel 4xATR.
Eine feste Einstellung (nichts optimiert). 60% Einstellung / 40% ungesehener Test.
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "strategyanalyst"))
import backtest_real as b

b.MAX_HOLD.update({"FOREX": 60, "CRYPTO": 60, "COMMODITY": 60})
GROUPS = {
 "FOREX": ["EURUSD=X","GBPUSD=X","USDJPY=X","AUDUSD=X","USDCHF=X","USDCAD=X","NZDUSD=X"],
 "GOLD": ["GC=F"], "SILBER": ["SI=F"],
 "CRYPTO": ["BTC-USD","ETH-USD","BNB-USD","XRP-USD","ADA-USD","DOGE-USD","LTC-USD"],
}
ASSET = {"FOREX": "FOREX", "GOLD": "COMMODITY", "SILBER": "COMMODITY", "CRYPTO": "CRYPTO"}

def signals(df, n=55, k_stop=2.0, k_tgt=4.0):
    atr = b.atr(df, 14); sma = df["close"].rolling(200).mean()
    hi = df["high"].rolling(n).max().shift(1); lo = df["low"].rolling(n).min().shift(1)
    out = []
    for i in range(200, len(df)):
        c, a = df["close"].iloc[i], atr.iloc[i]
        if a != a or a <= 0: continue
        if c > hi.iloc[i] and c > sma.iloc[i]:
            out.append({"index": i, "dir": "LONG", "stop": c - k_stop*a, "target": c + k_tgt*a})
        elif c < lo.iloc[i] and c < sma.iloc[i]:
            out.append({"index": i, "dir": "SHORT", "stop": c + k_stop*a, "target": c - k_tgt*a})
    return out

def main():
    res = []
    for g, tickers in GROUPS.items():
        ins, oos = [], []
        for t in tickers:
            df = b.load(t, "1d", "10y")
            df = df[df.close > 0]
            if len(df) < 400: continue
            tr = b.simulate(df, signals(df), asset=ASSET[g]); cut = int(len(df)*0.6)
            ins += [x for x in tr if x["index"] < cut]; oos += [x for x in tr if x["index"] >= cut]
        pc = lambda tr: round(sum(x["ret_pct"] for x in tr)/len(tr), 3) if tr else 0
        res.append({"gruppe": g, "in_sample": b.metrics(ins), "out_of_sample": b.metrics(oos),
                    "avg_pct_in": pc(ins), "avg_pct_oos": pc(oos)})
        print(g, "\n  IN ", res[-1]["in_sample"], res[-1]["avg_pct_in"], "\n  OOS", res[-1]["out_of_sample"], res[-1]["avg_pct_oos"])
    (HERE / "backtest_trend.json").write_text(json.dumps(res, indent=1), encoding="utf-8")

if __name__ == "__main__":
    main()
