"""Signal-Zentrale: schickt nur noch Signale der Strategien, die den Test vom 25.12.2026 bestanden haben.

Regeln (Tageskerzen, nur fertige Kerzen, nichts optimiert):
  Krypto-Trend      BTC/ETH kaufen, wenn EMA 20 über EMA 50 UND Bitcoin über seiner 200-Tage-Linie, sonst raus
  Index-Rücksetzer  US100/US500 kaufen, wenn der Schluss im unteren Fünftel der Tagesspanne liegt (IBS < 0,2),
                    verkaufen, wenn er im oberen Fünftel liegt (IBS > 0,8). Berechnet aus QQQ und SPY.
  Gold-Minen        Gold kaufen, solange Goldminen (GDX) stärker laufen als Gold (GLD): Verhältnis über 50-Tage-Schnitt
  Nasdaq-Tagestrend Intraday. Das Live-Signal kommt aus TradingView (tradingview/nasdaq_tagestrend.pine);
                    hier wird nur nach Börsenschluss das Papier-Ergebnis des Tages ins Journal geschrieben.

Ablauf: Kurse laden -> Soll-Position berechnen -> mit signal_zustand.json vergleichen -> bei Wechsel Handy-Nachricht (ntfy)
und Eintrag in signal_log.jsonl. Mehrfaches Starten am selben Tag ist unschädlich (jede Kerze zählt einmal).
Nachts entstandene Nachrichten werden auf 07:00 Uhr deutscher Zeit gelegt.
Aufruf: python signal_zentrale.py [--probe]   (--probe: nichts senden, nichts speichern)
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests

HIER = Path(__file__).resolve().parent
LOG = HIER.parent / "engine" / "core_engine" / "signal_log.jsonl"
ZUSTAND = HIER / "signal_zustand.json"
JOURNAL = "https://goepfertto-prog.github.io/krypto-dashboard/journal.html"
NY, BERLIN, UTC = ZoneInfo("America/New_York"), ZoneInfo("Europe/Berlin"), timezone.utc
UA = {"User-Agent": "Mozilla/5.0"}

# groesse = Positionswert in % vom Konto (nicht Margin); stop = Notstop in % unter Einstieg (0 = keiner);
# kosten = angenommene Kosten für Kauf + Verkauf in %; halten = Haltekosten in % pro Jahr
MAERKTE = {
    "btc": dict(strategie="Krypto-Trend", markt="Bitcoin", symbol="BTC/USD", groesse=5, stop=20, kosten=.56, halten=0,
                hinweis="Echte Coins kaufen (Börse mit höchstens 0,3 % Gebühr), nicht als CFD",
                test="43 % Treffer, meist etwa ein Monat, 2 bis 3 Käufe im Jahr"),
    "eth": dict(strategie="Krypto-Trend", markt="Ethereum", symbol="ETH/USD", groesse=5, stop=20, kosten=.56, halten=0,
                hinweis="Echte Coins kaufen (Börse mit höchstens 0,3 % Gebühr), nicht als CFD",
                test="43 % Treffer, meist etwa ein Monat, 2 bis 3 Käufe im Jahr"),
    "us100": dict(strategie="Index-Rücksetzer", markt="US100 (Nasdaq)", symbol="US100", groesse=20, stop=0, kosten=.02, halten=8,
                  hinweis="CFD US100, die Haltekosten sind im Test eingerechnet",
                  test="67 % Treffer, meist 2 Tage, etwa 28 Käufe im Jahr"),
    "us500": dict(strategie="Index-Rücksetzer", markt="US500 (S&P 500)", symbol="US500", groesse=20, stop=0, kosten=.02, halten=8,
                  hinweis="CFD US500, die Haltekosten sind im Test eingerechnet",
                  test="66 % Treffer, meist 2 Tage, etwa 28 Käufe im Jahr"),
    "gold": dict(strategie="Gold-Minen", markt="Gold", symbol="XAU/USD", groesse=40, stop=6, kosten=.1, halten=0,
                 hinweis="Am günstigsten als Gold-ETC im Depot, beim CFD vorher die Haltekosten prüfen",
                 test="54 % Treffer, von wenigen Tagen bis zu mehreren Wochen, etwa 11 Käufe im Jahr"),
}
NQ = "Nasdaq-Tagestrend"
NQ_KOSTEN = .00008


# ---------- Regeln (identisch zum Backtest) ----------

def ema(x, n):
    return pd.Series(x, dtype=float).ewm(span=n, adjust=False, min_periods=n).mean().values


def pos_ruecksetzer(o, h, l, c, unten=.2, oben=.8):
    """1 = gekauft. Rein bei IBS < unten, raus bei IBS > oben."""
    h, l, c = (np.asarray(x, float) for x in (h, l, c))
    spanne = h - l
    ibs = np.where(spanne > 0, (c - l) / np.where(spanne > 0, spanne, 1), .5)
    pos, p = np.zeros(len(c), int), 0
    for i, b in enumerate(ibs):
        if p and b > oben:
            p = 0
        elif not p and b < unten:
            p = 1
        pos[i] = p
    return pos, ibs


def pos_krypto(coin, btc):
    """coin, btc: Schlusskurse mit Datumsindex."""
    schnell, langsam = ema(coin.values, 20), ema(coin.values, 50)
    ueber200 = (btc > btc.rolling(200).mean()).reindex(coin.index).fillna(False).values
    with np.errstate(invalid="ignore"):
        return ((schnell > langsam) & ueber200).astype(int)


def pos_goldminen(gold_ac, minen_ac, n=50):
    q = (minen_ac / gold_ac.reindex(minen_ac.index)).dropna()
    return (q > q.rolling(n).mean()).astype(int)


def tagestrend(P, rueck=14, kosten=NQ_KOSTEN):
    """P: Tage x 14 Kurse (09:30, 10:00 ... 15:30, 16:00 New York). Liste (tag, s_ein, s_aus, richtung, ein, aus, ergebnis)."""
    P = np.asarray(P, float)
    weg, T = np.abs(P / P[:, :1] - 1), []
    for d in range(rueck, len(P)):
        o, vor = P[d, 0], P[d - 1, -1]
        hoch, tief, pos, n = max(o, vor), min(o, vor), 0, P.shape[1]
        for s in range(1, n):
            x = P[d, s]
            if s == n - 1:
                if pos:
                    T.append((d, s0, s, pos, e, x, pos * (x / e - 1) - kosten))
                break
            zone, mittel = weg[d - rueck:d, s].mean(), P[d, :s + 1].mean()
            oben, unten = hoch * (1 + zone), tief * (1 - zone)
            if (pos == 1 and x < max(oben, mittel)) or (pos == -1 and x > min(unten, mittel)):
                T.append((d, s0, s, pos, e, x, pos * (x / e - 1) - kosten))
                pos = 0
            if not pos and x > oben:
                pos, e, s0 = 1, x, s
            elif not pos and x < unten:
                pos, e, s0 = -1, x, s
    return T


# ---------- Kursdaten ----------

def _versuche(fns, was):
    fehler = []
    for runde in range(3):
        for fn in fns:
            try:
                d = fn()
                if d is not None and len(d) > 60:
                    return d
                fehler.append(f"{fn.__name__}: leer")
            except Exception as ex:
                fehler.append(f"{fn.__name__}: {type(ex).__name__} {str(ex)[:80]}")
        time.sleep(5 * (runde + 1))
    raise RuntimeError(f"Keine Kursdaten für {was}: " + " | ".join(fehler[-4:]))


def yahoo_direkt(sym, spanne, takt):
    for host in ("query1", "query2"):
        r = requests.get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}", headers=UA, timeout=30,
                         params={"interval": takt, "range": spanne, "events": "div,split"})
        if r.status_code == 200:
            break
    r.raise_for_status()
    x = r.json()["chart"]["result"][0]
    q = x["indicators"]["quote"][0]
    ac = (x["indicators"].get("adjclose") or [{}])[0].get("adjclose") or q["close"]
    d = pd.DataFrame({"o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"], "ac": ac},
                     index=pd.to_datetime(x["timestamp"], unit="s", utc=True))
    return d.dropna()


def yahoo_paket(sym, spanne, takt):
    import yfinance as yf
    d = yf.Ticker(sym).history(period=spanne, interval=takt, auto_adjust=False)
    d = d.rename(columns={"Open": "o", "High": "h", "Low": "l", "Close": "c", "Adj Close": "ac"})
    if "ac" not in d:
        d["ac"] = d["c"]
    d.index = d.index.tz_convert("UTC")
    return d[["o", "h", "l", "c", "ac"]].dropna()


def lade_us(sym, jetzt=None):
    """Fertige US-Tageskerzen."""
    def direkt():
        return yahoo_direkt(sym, "3y", "1d")

    def paket():
        return yahoo_paket(sym, "3y", "1d")
    d = _versuche([paket, direkt], sym)
    d.index = pd.DatetimeIndex(d.index.tz_convert(NY).date)
    d = d[~d.index.duplicated(keep="last")]
    ny = (jetzt or datetime.now(UTC)).astimezone(NY)
    grenze = ny.date() if (ny.hour, ny.minute) >= (16, 10) else ny.date() - timedelta(days=1)
    return d[d.index <= pd.Timestamp(grenze)]


def lade_krypto(coin, jetzt=None):
    """Fertige Tageskerzen (Tageswechsel 00:00 UTC)."""
    def aus(z):
        d = pd.DataFrame(z, columns=["t", "o", "h", "l", "c"]).astype(float)
        d.index = pd.to_datetime(d.t, unit="s")
        return d[["o", "h", "l", "c"]].sort_index()

    def binance():
        r = requests.get("https://data-api.binance.vision/api/v3/klines", timeout=30,
                         params={"symbol": f"{coin}USDT", "interval": "1d", "limit": 1000})
        r.raise_for_status()
        return aus([[x[0] / 1000, *x[1:5]] for x in r.json()])

    def kraken():
        r = requests.get("https://api.kraken.com/0/public/OHLC", timeout=30,
                         params={"pair": {"BTC": "XBTUSD", "ETH": "ETHUSD"}[coin], "interval": 1440})
        r.raise_for_status()
        return aus([x[:5] for k, v in r.json()["result"].items() if k != "last" for x in v])

    def yahoo():
        d = yahoo_paket(f"{coin}-USD", "3y", "1d")
        d.index = d.index.tz_localize(None).normalize()
        return d[["o", "h", "l", "c"]]
    d = _versuche([binance, kraken, yahoo], coin)
    d = d[~d.index.duplicated(keep="last")]
    heute = pd.Timestamp((jetzt or datetime.now(UTC)).astimezone(UTC).date())
    return d[d.index < heute]


def lade_qqq_marken(jetzt=None):
    """Tage x 14 Kurse an den 30-Minuten-Marken aus 5-Minuten-Kerzen (nur vollständige Handelstage)."""
    def direkt():
        return yahoo_direkt("QQQ", "60d", "5m")

    def paket():
        return yahoo_paket("QQQ", "60d", "5m")
    d = _versuche([paket, direkt], "QQQ 5 Min")
    t = d.index.tz_convert(NY)
    m = np.asarray(t.hour * 60 + t.minute) - 570
    d = d.assign(tag=pd.DatetimeIndex(t.date), m=m)[(m >= 0) & (m < 390)]
    zeilen, tage = [], []
    ny = (jetzt or datetime.now(UTC)).astimezone(NY)
    for tag, g in d.groupby("tag"):
        g = g.set_index("m")
        if len(g) < 74 or (tag.date() == ny.date() and ny.hour < 16):
            continue
        zeilen.append([g.o.get(s, np.nan) for s in range(0, 390, 30)] + [g.c.iloc[-1]])
        tage.append(tag)
    P = pd.DataFrame(zeilen, index=pd.DatetimeIndex(tage))
    return P[P.notna().all(axis=1)]


# ---------- Zustand, Journal, Nachrichten ----------

def zahl(x, stellen=None):
    if stellen is None:
        stellen = 0 if abs(x) >= 1000 else 2
    return f"{x:,.{stellen}f}".replace(",", "§").replace(".", ",").replace("§", ".")


def prozent(x):
    return f"{x:+.1f}".replace(".", ",") + " %"


def lese_log():
    if not LOG.exists():
        return []
    return [json.loads(z) for z in LOG.read_text(encoding="utf-8").splitlines() if z.strip()]


def schreibe_log(rows):
    tmp = LOG.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    tmp.replace(LOG)


def zustellung(jetzt):
    """Zwischen 22:30 und 06:50 Uhr erst um 07:00 Uhr zustellen, sonst sofort (None)."""
    b = jetzt.astimezone(BERLIN)
    hm = (b.hour, b.minute)
    if (6, 50) <= hm < (22, 30):
        return None
    tag = b.date() + timedelta(days=1) if hm >= (22, 30) else b.date()
    return int(datetime(tag.year, tag.month, tag.day, 7, 0, tzinfo=BERLIN).timestamp())


def sende(titel, text, jetzt, wichtig=True, probe=False):
    kanal = os.environ.get("NTFY_CHANNEL", "").strip()
    wann = zustellung(jetzt)
    print(f"--- {titel} (Zustellung: {'sofort' if wann is None else datetime.fromtimestamp(wann, BERLIN):%d.%m. %H:%M})\n{text}\n"
          if wann else f"--- {titel} (Zustellung: sofort)\n{text}\n")
    if probe:
        return True
    if not kanal:
        raise RuntimeError("NTFY_CHANNEL fehlt")
    paket = {"topic": kanal, "title": titel, "message": text, "click": JOURNAL,
             "priority": 4 if wichtig else 2, "tags": ["bell" if wichtig else "memo"]}
    if wann:
        paket["delay"] = str(wann)
    for n in range(4):
        r = requests.post("https://ntfy.sh/", data=json.dumps(paket).encode("utf-8"), timeout=30)
        if r.status_code == 200:
            return True
        time.sleep(5 * (n + 1))
    raise RuntimeError(f"ntfy: HTTP {r.status_code} {r.text[:120]}")


def ergebnis(m, ein, aus, tage):
    return (aus / ein - 1) * 100 - m["kosten"] - m["halten"] * tage / 365


def schritt(key, m, pos, kerze, kurs, tief_seit, z, rows, jetzt):
    """Vergleicht Soll-Position mit dem Zustand. Rückgabe: Nachricht (titel, text) oder None. Ändert z und rows."""
    alt = z.get(key, {"pos": 0})
    stempel = jetzt.astimezone(BERLIN).strftime("%Y-%m-%d %H:%M:%S")
    offen = next((r for r in reversed(rows) if r.get("zentrale") == key and r.get("outcome") == "pending"), None)
    if alt.get("pos") and offen:
        # Notstop zuerst prüfen
        stop = offen.get("stop_loss")
        gestoppt = bool(stop) and tief_seit(alt["kerze_ein"]) <= stop
        if gestoppt or not pos:
            aus = min(stop, kurs) if gestoppt and kurs < stop else (stop if gestoppt else kurs)
            tage = max(1, (pd.Timestamp(kerze) - pd.Timestamp(alt["kerze_ein"])).days)
            ret = ergebnis(m, offen["entry"], aus, tage)
            offen.update(outcome="win" if ret > 0 else "loss", exit=round(aus, 2), ret_pct=round(ret, 2),
                         evaluated=jetzt.astimezone(BERLIN).strftime("%Y-%m-%d"))
            z[key] = {"pos": 0, "kerze": kerze, "sperre": bool(gestoppt and pos)}
            grund = "Notstop erreicht" if gestoppt else "Die Regel sagt raus"
            return (f"VERKAUFEN: {m['markt']}",
                    f"{m['strategie']}: {grund} (Kerze {pd.Timestamp(kerze):%d.%m.}).\n"
                    f"Einstieg {zahl(offen['entry'])}, jetzt {zahl(aus)}\nErgebnis Papier: {prozent(ret)} nach Kosten, {tage} Tage")
        z[key] = {**alt, "kerze": kerze}
        return None
    if alt.get("pos") and not pos:   # Journal-Zeile fehlt: trotzdem Verkauf melden
        z[key] = {"pos": 0, "kerze": kerze}
        return (f"VERKAUFEN: {m['markt']}", f"{m['strategie']}: Die Regel sagt raus (Kerze {pd.Timestamp(kerze):%d.%m.}), Kurs {zahl(kurs)}")
    if alt.get("sperre"):
        if not pos:
            z[key] = {"pos": 0, "kerze": kerze}
        else:
            z[key] = {**alt, "kerze": kerze}
        return None
    if pos:
        stop = round(kurs * (1 - m["stop"] / 100), 2) if m["stop"] else None
        rows.append({"timestamp": stempel, "symbol": m["symbol"], "direction": "LONG", "entry": round(kurs, 2), "stop_loss": stop,
                     "target_3": None, "confidence": None, "risk_reward_ratio": None, "timeframe": "1d",
                     "strategy": m["strategie"], "num_votes": 1, "patterns_voted": [], "outcome": "pending", "zentrale": key})
        z[key] = {"pos": 1, "kerze": kerze, "kerze_ein": kerze}
        stoptext = (f"Notstop: {zahl(stop)} (−{m['stop']} %)" if stop else
                    "Kein Stop: Jeder Stop machte den Test schlechter, deshalb die Position klein halten")
        return (f"KAUFEN: {m['markt']}",
                f"{m['strategie']}, Kurs {zahl(kurs)} (Kerze {pd.Timestamp(kerze):%d.%m.})\n"
                f"Größe: {m['groesse']} % vom Konto (bei 500 $ also {5 * m['groesse']} $ Positionswert)\n{stoptext}\n"
                f"Verkauf: Nachricht kommt, sobald die Regel dreht\n{m['hinweis']}\nTest: {m['test']}")
    z[key] = {"pos": 0, "kerze": kerze}
    return None


def journal_tagestrend(P, faktor, z, rows, start):
    """Papier-Ergebnis der noch nicht erfassten Handelstage."""
    neu = [d for d in P.index if d > pd.Timestamp(z.get("nq_tag", start))]
    for (d, s0, s1, r, e, x, g) in tagestrend(P.values):
        tag = P.index[d]
        if tag not in neu:
            continue
        uhr = datetime(tag.year, tag.month, tag.day, 9, 30, tzinfo=NY) + timedelta(minutes=30 * s0)
        rows.append({"timestamp": uhr.astimezone(BERLIN).strftime("%Y-%m-%d %H:%M:%S"), "symbol": "US100",
                     "direction": "LONG" if r > 0 else "SHORT", "entry": round(e * faktor, 1), "stop_loss": None, "target_3": None,
                     "confidence": None, "risk_reward_ratio": None, "timeframe": "30m", "strategy": NQ, "num_votes": 1,
                     "patterns_voted": [], "outcome": "win" if g > 0 else "loss", "exit": round(x * faktor, 1),
                     "ret_pct": round(g * 100, 2), "evaluated": tag.strftime("%Y-%m-%d"), "zentrale": "nq"})
    if len(neu):
        z["nq_tag"] = str(max(neu).date())
    return len(neu)


def wochenbericht(z, rows, stand, jetzt):
    b = jetzt.astimezone(BERLIN)
    woche = f"{b.isocalendar()[0]}-W{b.isocalendar()[1]:02d}"
    if b.weekday() != 6 or z.get("wochenbericht") == woche:
        return None
    z["wochenbericht"] = woche
    ab = (b - timedelta(days=7)).strftime("%Y-%m-%d")
    zu = [r for r in rows if r.get("zentrale") and r.get("outcome") in ("win", "loss") and str(r.get("evaluated", "")) > ab]
    offen = [r for r in rows if r.get("zentrale") and r.get("outcome") == "pending"]
    t = [f"Offen: {r['symbol']} seit {pd.Timestamp(r['timestamp']):%d.%m.} {prozent((stand[r['zentrale']] / r['entry'] - 1) * 100)}"
         for r in offen] or ["Offen: nichts"]
    tr = [r for r in zu if r["zentrale"] != "nq"]
    nq = [r["ret_pct"] for r in zu if r["zentrale"] == "nq"]
    t.append(f"Diese Woche geschlossen: {len(tr)}" + (f", Summe {prozent(sum(r['ret_pct'] for r in tr))}" if tr else ""))
    t.append(f"{NQ}: {len(nq)} Trades, Summe {prozent(sum(nq))}")
    return ("Wochenstand Signale (Papier)", "\n".join(t))


def lauf(jetzt=None, probe=False):
    jetzt = jetzt or datetime.now(UTC)
    z = json.loads(ZUSTAND.read_text(encoding="utf-8")) if ZUSTAND.exists() else {}
    rows, nachrichten, fehler, stand = lese_log(), [], [], {}
    erster = "gestartet" not in z
    if erster:
        z["gestartet"] = jetzt.astimezone(BERLIN).strftime("%Y-%m-%d")
        z["nq_tag"] = jetzt.astimezone(NY).strftime("%Y-%m-%d")

    def bearbeite(key, pos, kerzen, kurs):
        kerze = str(kerzen.index[-1].date())
        alter = (jetzt.astimezone(UTC).date() - kerzen.index[-1].date()).days
        if alter > 6:
            fehler.append(f"{MAERKTE[key]['markt']}: Kurse {alter} Tage alt")
            return
        stand[key] = float(kurs)
        tief = lambda ab: float((kerzen.l[kerzen.index > pd.Timestamp(ab)] * (kurs / kerzen.c.iloc[-1])).min()) \
            if (kerzen.index > pd.Timestamp(ab)).any() else float("inf")
        n = schritt(key, MAERKTE[key], int(pos), kerze, float(kurs), tief, z, rows, jetzt)
        if n:
            nachrichten.append(n)

    def krypto():
        btc, eth = lade_krypto("BTC", jetzt), lade_krypto("ETH", jetzt)
        for key, d in (("btc", btc), ("eth", eth)):
            bearbeite(key, pos_krypto(d.c, btc.c)[-1], d, d.c.iloc[-1])

    def index():
        for key, etf, idx in (("us100", "QQQ", "^NDX"), ("us500", "SPY", "^GSPC")):
            d, i = lade_us(etf, jetzt), lade_us(idx, jetzt)
            bearbeite(key, pos_ruecksetzer(d.o, d.h, d.l, d.c)[0][-1], d, i.c.reindex(d.index).ffill().iloc[-1])

    def gold():
        g, m, spot = lade_us("GLD", jetzt), lade_us("GDX", jetzt), lade_us("GC=F", jetzt)
        p = pos_goldminen(g.ac, m.ac)
        bearbeite("gold", p.iloc[-1], g, spot.c[spot.index <= g.index[-1]].iloc[-1])

    def nasdaq():
        P, q, i = lade_qqq_marken(jetzt), lade_us("QQQ", jetzt), lade_us("^NDX", jetzt)
        journal_tagestrend(P, float(i.c.iloc[-1] / q.c.iloc[-1]), z, rows, z["nq_tag"])

    for teil in (krypto, index, gold, nasdaq):
        try:
            teil()
        except Exception as ex:
            fehler.append(f"{teil.__name__}: {ex}")
    if erster:
        an = [f"{MAERKTE[k]['markt']}: {'KAUFEN, siehe Extra-Nachricht' if z.get(k, {}).get('pos') else 'abwarten'}" for k in MAERKTE]
        nachrichten.insert(0, ("Neue Signal-Regeln aktiv", "Ab jetzt kommen nur noch Signale aus den geprüften Strategien.\n" + "\n".join(an)
                               + "\nPapierhandel zuerst, keine Anlageberatung"))
    w = wochenbericht(z, rows, stand, jetzt)
    if w:
        nachrichten.append(w)
    # Nachrichten erst in den Zustand legen und speichern, dann senden: Bei einem Sendefehler holt der nächste Lauf sie nach,
    # und es entstehen keine doppelten Journal-Einträge.
    z["post"] = z.get("post", []) + [list(n) for n in nachrichten]
    merke = lambda: probe or ZUSTAND.write_text(json.dumps(z, indent=1, ensure_ascii=False), encoding="utf-8")
    if not probe:
        schreibe_log(rows)
    merke()
    while z["post"]:
        titel, text = z["post"][0]
        try:
            sende(titel, text, jetzt, wichtig=not titel.startswith("Wochenstand"), probe=probe)
        except Exception as ex:
            fehler.append(f"Senden: {ex}")
            break
        z["post"].pop(0)
        merke()
    print("Zustand:", json.dumps(z, ensure_ascii=False))
    if fehler:
        print("FEHLER:", *fehler, sep="\n  ")
        return 1
    print(f"Fertig: {len(nachrichten)} Nachricht(en).")
    return 0


if __name__ == "__main__":
    sys.exit(lauf(probe="--probe" in sys.argv))
