"""Signal-Zentrale: schickt nur Signale der vier Strategien, die den Test bestanden haben, und führt sie im Journal nach.

Regeln (Tageskerzen, nur fertige Kerzen):
  Krypto-Trend      BTC/ETH kaufen, wenn EMA 20 über EMA 50 UND Bitcoin über seiner 200-Tage-Linie, sonst raus
  Index-Rücksetzer  US100/US500 kaufen, wenn der Schluss im unteren Fünftel der Tagesspanne liegt (IBS < 0,2),
                    verkaufen, wenn er im oberen Fünftel liegt (IBS > 0,8). Berechnet aus QQQ und SPY.
  Gold-Minen        Gold kaufen, solange Goldminen (GDX) stärker laufen als Gold (GLD): Verhältnis über 50-Tage-Schnitt
  Nasdaq-Tagestrend Intraday. Das Live-Signal kommt aus TradingView (tradingview/nasdaq_tagestrend.pine);
                    hier wird nach Börsenschluss das Papier-Ergebnis des Tages nachgerechnet.

Ablauf je Lauf:
  1. Offene Signale buchen: Einstieg und Ausstieg sind der erste echte Kurs ab der Uhrzeit, ab der man handeln kann
     (07:00 Uhr deutscher Zeit, nur an Handelstagen). Notstop gegen Stundenkerzen rund um die Uhr.
  2. Kurse laden und prüfen (kurse.py). Fällt eine Prüfung durch, gibt es kein Signal, sondern eine Fehlermeldung.
  3. Soll-Position berechnen, bei Wechsel Journal-Eintrag und Handy-Nachricht zur handelbaren Uhrzeit.
Jede Kerze zählt einmal, mehrfaches Starten ist unschädlich. Nachrichten bleiben im Zustand, bis sie verschickt sind.
Aufruf: python signal_zentrale.py [--probe]   (--probe: nichts senden, nichts speichern)
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import requests

import kurse as k
from kurse import BERLIN, NY, UTC, DatenFehler, NochNichtDa

HIER = Path(__file__).resolve().parent
LOG = HIER.parent / "engine" / "core_engine" / "signal_log.jsonl"
ZUSTAND = HIER / "signal_zustand.json"
JOURNAL = "https://goepfertto-prog.github.io/krypto-dashboard/journal.html"

# groesse = Positionswert in % vom Konto (nicht Margin); stop = Notstop in % unter dem Einstieg (0 = keiner);
# kosten = Kauf + Verkauf zusammen in %; halten = Haltekosten in % pro Jahr (Zins + 4 %, Stand Dez. 2026 rund 8 %)
# t_* = Testwerte in genau dieser Ausführung (07:00 Uhr, mit Kosten): Treffer %, Schnitt je Trade %, Trades pro Jahr, tiefster Rückgang %
_COIN = dict(strategie="Krypto-Trend", groesse=5, stop=30, kosten=.56, halten=0, t_treffer=43, t_schnitt=27.8, t_jahr=2.7, t_tief=-49,
             hinweis="Echte Coins kaufen (Börse mit höchstens 0,3 % Gebühr), nicht als CFD",
             test="43 % Treffer, meist etwa ein Monat, 2 bis 3 Käufe im Jahr")
_INDEX = dict(strategie="Index-Rücksetzer", groesse=20, stop=0, kosten=.012, halten=8,
              hinweis="CFD. Mit Hebel 1:1 laut Capital.com keine Haltekosten, bitte in den Orderdetails prüfen")
MAERKTE = {
    "btc": dict(_COIN, markt="Bitcoin", symbol="BTC/USD"),
    "eth": dict(_COIN, markt="Ethereum", symbol="ETH/USD"),
    "us100": dict(_INDEX, markt="US100 (Nasdaq)", symbol="US100", t_treffer=67, t_schnitt=.38, t_jahr=27.5, t_tief=-20,
                  test="67 % Treffer, Schnitt +0,4 % je Trade, meist 2 Handelstage, schlechtester Trade −8,7 %"),
    "us500": dict(_INDEX, markt="US500 (S&P 500)", symbol="US500", t_treffer=66, t_schnitt=.22, t_jahr=26.8, t_tief=-24,
                  test="66 % Treffer, Schnitt +0,2 % je Trade, meist 2 Handelstage, schlechtester Trade −8,8 %"),
    "gold": dict(strategie="Gold-Minen", markt="Gold", symbol="XAU/USD", groesse=40, stop=6, kosten=.02, halten=8,
                 t_treffer=47, t_schnitt=.57, t_jahr=9.2, t_tief=-26,
                 hinweis="CFD mit Hebel 1:1 (laut Capital.com ohne Haltekosten, in den Orderdetails prüfen) oder Gold-ETC im Depot",
                 test="47 % Treffer, Schnitt +0,6 % je Trade, von wenigen Tagen bis zu mehreren Wochen"),
}
NQ = "Nasdaq-Tagestrend"
PAUSE_AB = 1.25             # Warnung, wenn eine Regel ein Viertel tiefer fällt als je im Test
NQ_REGEL = dict(strategie=NQ, markt="US100 (Nasdaq)", symbol="US100", groesse=50, stop=.8, kosten=.008, t_treffer=40, t_schnitt=.027, t_jahr=234, t_tief=-12)
REGELN = {**MAERKTE, "nq": NQ_REGEL}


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


def tagestrend_tag(weg, vortag, o, h, l, verzug=2, stop=.008, rutsch=2e-4):
    """Ein Handelstag mit Minutenkursen, so wie er wirklich gehandelt wird: Signal an jeder 30-Minuten-Marke, Order 'verzug' Minuten
    später, Notstop dazwischen. o, h, l: 391 Werte (09:30 bis 16:00 New York), weg: übliche Bewegung je Marke (14 Werte).
    Rückgabe: Liste (Minute rein, Minute raus, Richtung, Einstieg, Ausstieg, Grund)."""
    hoch, tief, pos, gestoppt, summe, T = max(o[0], vortag), min(o[0], vortag), 0, False, o[0], []
    me, e = 0, 0.0                          # Minute und Kurs des Einstiegs
    for s in range(1, 14):
        m, x = 30 * s, o[30 * s]
        summe += x
        mittel = summe / (s + 1)
        if pos and not gestoppt:
            grenze = e * (1 - pos * stop)
            for q in range(max(me, m - 30), m):
                if (pos == 1 and l[q] <= grenze) or (pos == -1 and h[q] >= grenze):
                    aus = min(grenze, o[q]) if pos == 1 else max(grenze, o[q])
                    T.append((me, q, pos, e, aus * (1 - pos * rutsch), "Notstop"))
                    gestoppt = True
                    break
        if s == 13:
            if pos and not gestoppt:
                T.append((me, m, pos, e, x, "Börsenschluss"))
            break
        oben, unten, ab = hoch * (1 + weg[s]), tief * (1 - weg[s]), min(m + verzug, 390)
        if (pos == 1 and x < max(oben, mittel)) or (pos == -1 and x > min(unten, mittel)):
            if not gestoppt:
                T.append((me, ab, pos, e, o[ab], "Regel dreht"))
            pos, gestoppt = 0, False
        if not pos and (x > oben or x < unten):
            pos, me, e = (1 if x > oben else -1), ab, o[ab]
    return T


def minuten_reihe(g):
    """g: Kerzen eines Tages mit Spalten m (Minute seit 09:30), o, h, l, c, 1 oder 5 Minuten. Ergebnis: o, h, l je Minute 0 bis 390."""
    g = g[(g.m >= 0) & (g.m < 390)].drop_duplicates("m").set_index("m").reindex(range(391))
    letzter = g.c.ffill().iloc[-1]
    g.loc[390, "o"] = letzter
    o = g.o.bfill()                         # fehlt eine Minute, gilt die nächste (nie ein früherer, besserer Kurs)
    return o.values, g.h.fillna(o).values, g.l.fillna(o).values


# ---------- Journal ----------

def lese_log():
    if not LOG.exists():
        return []
    return [json.loads(z) for z in LOG.read_text(encoding="utf-8").splitlines() if z.strip()]


def schreibe_log(rows):
    tmp = LOG.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    tmp.replace(LOG)


def zeit(s):
    return datetime.fromisoformat(s)


def berlin(t, muster="%Y-%m-%d %H:%M:%S"):
    return t.astimezone(BERLIN).strftime(muster)


def runde(x):
    return round(float(x), 2)


def aktiv(rows, key):
    """Offene Position, für die noch kein Verkaufssignal gekommen ist."""
    return next((r for r in reversed(rows) if r.get("zentrale") == key and r.get("outcome") == "pending" and not r.get("ausstieg_ab")), None)


def schliesse(r, m, kurs, t, quelle, grund):
    tage = max(0.0, (t - zeit(r["entry_zeit"])).total_seconds() / 86400)
    brutto = (kurs / r["entry"] - 1) * 100
    abzug = m["kosten"] + m["halten"] * tage / 365
    r.update(outcome="win" if brutto - abzug > 0 else "loss", exit=runde(kurs), exit_zeit=t.isoformat(timespec="seconds"), exit_quelle=quelle,
             grund=grund, tage=round(tage, 1), brutto_pct=round(brutto, 2), abzug_pct=round(abzug, 2), ret_pct=round(brutto - abzug, 2),
             evaluated=berlin(t, "%Y-%m-%d"))


def buche(rows, jetzt):
    """Trägt Einstiege, Ausstiege und Notstops mit echten Kursen nach. Rückgabe: Nachrichten."""
    post = []
    for r in rows:
        key = r.get("zentrale")
        if key not in MAERKTE or r.get("outcome") != "pending":
            continue
        m = MAERKTE[key]

        def erster_kurs(feld):
            t, alter = zeit(r[feld]), jetzt - zeit(r[feld])
            if alter < timedelta(minutes=10):
                return None
            # bei Datenlücken länger suchen, damit kein Trade ewig offen bleibt
            return k.kurs_um(key, t, 90 if alter < timedelta(hours=30) else 720 if alter < timedelta(hours=72) else 14400)
        if r.get("entry") is None:
            x = erster_kurs("einstieg_ab")
            if not x:
                continue
            r.update(entry=runde(x[0]), entry_zeit=x[1].isoformat(timespec="seconds"), entry_quelle=x[2],
                     stop_loss=runde(x[0] * (1 - m["stop"] / 100)) if m["stop"] else None)
        bis = min(jetzt, zeit(r["ausstieg_ab"])) if r.get("ausstieg_ab") else jetzt
        if r.get("stop_loss") and bis > zeit(r["entry_zeit"]):
            s = k.stop_treffer(key, zeit(r["entry_zeit"]), bis, r["entry"], r["stop_loss"])
            if s:
                schliesse(r, m, s[0], s[1], "Stundenkerzen", "Notstop")
                post.append((f"NOTSTOP: {m['markt']}",
                             f"Der Kurs hat den Notstop {zahl(r['stop_loss'])} erreicht ({berlin(s[1], '%d.%m. %H:%M')} Uhr). Falls dein Stop beim Broker "
                             f"nicht ausgelöst hat: jetzt schließen.\nErgebnis Papier: {prozent(r['ret_pct'])} nach Kosten"))
                continue
        if r.get("ausstieg_ab"):
            x = erster_kurs("ausstieg_ab")
            if x:
                schliesse(r, m, x[0], x[1], x[2], "Regel dreht")
    return post


def schritt(key, m, pos, kerze, kurs, z, rows, jetzt, seit=None):
    """Vergleicht die Soll-Position mit dem Journal. Rückgabe: Nachricht (Titel, Text, Zeitpunkt) oder None. Ändert z und rows."""
    if z.get(key, {}).get("kerze") == kerze:
        return None
    z[key] = {"pos": int(pos), "kerze": kerze}
    ab, offen, tag = k.handelbar_ab(key in ("btc", "eth"), jetzt), aktiv(rows, key), f"Schlusskurs {pd.Timestamp(kerze):%d.%m.}"
    if pos and not offen:
        rows.append({"timestamp": berlin(jetzt), "symbol": m["symbol"], "direction": "LONG", "entry": None, "stop_loss": None, "target_3": None,
                     "confidence": None, "risk_reward_ratio": None, "timeframe": "1d", "strategy": m["strategie"], "num_votes": 1,
                     "patterns_voted": [], "outcome": "pending", "zentrale": key, "groesse_pct": m["groesse"], "kerze_ein": kerze,
                     "regel_seit": seit or kerze, "richtkurs": runde(kurs), "einstieg_ab": ab.isoformat(timespec="seconds")})
        return (f"KAUFEN: {m['markt']}", kauftext(m, kurs, tag, seit if seit and seit != kerze else None), ab)
    if offen and not pos:
        offen.update(kerze_aus=kerze, ausstieg_ab=ab.isoformat(timespec="seconds"))
        text = f"{m['strategie']}: Die Regel sagt raus ({tag}). Kurs zuletzt {zahl(kurs)}"
        if offen.get("entry"):
            tage = (jetzt - zeit(offen["entry_zeit"])).total_seconds() / 86400
            text += (f"\nEinstieg {zahl(offen['entry'])}, Zwischenstand Papier "
                     f"{prozent((kurs / offen['entry'] - 1) * 100 - m['kosten'] - m['halten'] * tage / 365)} nach Kosten")
        return (f"VERKAUFEN: {m['markt']}", text + "\nDas genaue Ergebnis steht am nächsten Tag im Journal", ab)
    return None


def kauftext(m, kurs, tag, seit=None):
    stop = (f"Notstop: {m['stop']} % unter deinem Einstieg (bei {zahl(kurs)} wären das {zahl(kurs * (1 - m['stop'] / 100))})" if m["stop"] else
            "Kein Stop: Jeder Stop machte den Test schlechter, deshalb die Position klein halten")
    return (f"{m['strategie']}, {tag}, Kurs zuletzt {zahl(kurs)}" + (f". Die Regel ist schon seit {pd.Timestamp(seit):%d.%m.} an" if seit else "") +
            f"\nGröße: {m['groesse']} % vom Konto (bei 500 $ also {5 * m['groesse']} $ Positionswert)\n{stop}\n"
            f"Verkauf: Nachricht kommt, sobald die Regel dreht\n{m['hinweis']}\nTest: {m['test']}")


def tagestrend_buchen(marken, fuenf, minuten, faktor, z, rows):
    """Papier-Ergebnis der noch nicht erfassten Handelstage, mit 2 Minuten Verzug und Notstop. Rückgabe: Hinweise zu fehlenden Tagen."""
    P, weg = marken.values, np.abs(marken.values / marken.values[:, :1] - 1)
    ab, hinweise = pd.Timestamp(z["nq_tag"]), []
    for t in pd.bdate_range(ab + pd.Timedelta(days=1), marken.index[-1]):
        if k.ist_us_tag(t.date()) and not k.halber_tag(t.date()) and t not in marken.index:
            hinweise.append(f"{NQ}: Kurse vom {t:%d.%m.} sind lückenhaft, kein Ergebnis für diesen Tag")
    for d in range(14, len(marken)):
        tag = marken.index[d]
        if tag <= ab:
            continue
        g = minuten[minuten.tag == tag]
        genau = ((g.m >= 0) & (g.m < 390)).sum() >= 370
        o, h, l = minuten_reihe(g if genau else fuenf[fuenf.tag == tag])     # Minutenkurse gibt es nur 7 Tage lang
        for me, ma, r, e, x, grund in tagestrend_tag(weg[d - 14:d].mean(axis=0), P[d - 1, -1], o, h, l):
            uhr = lambda q: datetime(tag.year, tag.month, tag.day, 9, 30, tzinfo=NY) + timedelta(minutes=int(q))
            brutto = r * (x / e - 1) * 100
            netto = brutto - NQ_REGEL["kosten"]
            rows.append({"timestamp": berlin(uhr(me)), "symbol": "US100", "direction": "LONG" if r > 0 else "SHORT", "entry": round(e * faktor, 1),
                         "stop_loss": round(e * faktor * (1 - r * .008), 1), "target_3": None, "confidence": None, "risk_reward_ratio": None,
                         "timeframe": "30m", "strategy": NQ, "num_votes": 1, "patterns_voted": [], "outcome": "win" if netto > 0 else "loss",
                         "exit": round(x * faktor, 1), "ret_pct": round(netto, 3), "evaluated": tag.strftime("%Y-%m-%d"), "zentrale": "nq",
                         "groesse_pct": 50, "entry_zeit": uhr(me).astimezone(UTC).isoformat(), "exit_zeit": uhr(ma).astimezone(UTC).isoformat(),
                         "entry_quelle": "QQQ 1 Min" if genau else "QQQ 5 Min", "exit_quelle": "QQQ 1 Min" if genau else "QQQ 5 Min", "grund": grund, "tage": 0,
                         "brutto_pct": round(brutto, 3), "abzug_pct": NQ_REGEL["kosten"]})
        z["nq_tag"] = str(tag.date())
    return hinweise


# ---------- Bilanz ----------

def geschlossen(rows, key):
    return [r for r in rows if r.get("zentrale") == key and r.get("ret_pct") is not None and r.get("outcome") in ("win", "loss")]


def bilanz(rows, key):
    """Anzahl, Treffer %, Schnitt %, Summe aufs Konto %, tiefster Rückgang der Regel in % (bezogen auf den Positionswert), Pause nötig?"""
    e = [r["ret_pct"] for r in geschlossen(rows, key)]
    kurve = np.cumprod([1.0] + [1 + x / 100 for x in e])
    tief = float((kurve / np.maximum.accumulate(kurve) - 1).min() * 100)
    m = REGELN[key]
    return dict(n=len(e), treffer=100 * sum(x > 0 for x in e) / len(e) if e else None, schnitt=float(np.mean(e)) if e else None,
                konto=sum(e) * m["groesse"] / 100, tief=tief, pause=tief < PAUSE_AB * m["t_tief"])


def wochenbericht(z, rows, stand, jetzt):
    b = jetzt.astimezone(BERLIN)
    woche = f"{b.isocalendar()[0]}-W{b.isocalendar()[1]:02d}"
    if b.weekday() != 6 or z.get("wochenbericht") == woche:
        return None
    z["wochenbericht"] = woche
    ab, t = (b - timedelta(days=7)).strftime("%Y-%m-%d"), []
    for r in rows:
        if r.get("zentrale") in MAERKTE and r.get("outcome") == "pending":
            name = MAERKTE[r["zentrale"]]["markt"]
            t.append(f"Offen: {name}, wartet auf den Einstieg am {berlin(zeit(r['einstieg_ab']), '%d.%m.')}" if r.get("entry") is None else
                     f"Offen: {name} seit {berlin(zeit(r['entry_zeit']), '%d.%m.')}" +
                     (f", {prozent((stand[r['zentrale']] / r['entry'] - 1) * 100)}" if r["zentrale"] in stand else ""))
    t = t or ["Offen: nichts"]
    zu = [r for r in rows if r.get("zentrale") and r.get("outcome") in ("win", "loss") and str(r.get("evaluated", "")) > ab]
    konto = lambda x: sum(r["ret_pct"] * REGELN[r["zentrale"]]["groesse"] / 100 for r in x)
    t.append(f"Diese Woche fertig: {len(zu)} Trades, {sum(r['outcome'] == 'win' for r in zu)} aufgegangen, {prozent(konto(zu), 2)} aufs Konto")
    alle = [r for r in rows if r.get("zentrale") and r.get("outcome") in ("win", "loss")]
    t.append(f"Seit Start am {pd.Timestamp(z['gestartet']):%d.%m.%Y}: {len(alle)} Trades, {prozent(konto(alle), 2)} aufs Konto")
    t += [f"PAUSIEREN: {REGELN[x]['strategie']} ({REGELN[x]['markt']}) ist deutlich tiefer gefallen als je im Test" for x in REGELN if bilanz(rows, x)["pause"]]
    return ("Wochenstand Signale (Papier)", "\n".join(t), k.handelbar_ab(True, jetzt))


# ---------- Nachrichten ----------

def zahl(x, stellen=None):
    if stellen is None:
        stellen = 0 if abs(x) >= 1000 else 2
    return f"{x:,.{stellen}f}".replace(",", "§").replace(".", ",").replace("§", ".")


def prozent(x, stellen=1):
    return f"{x:+.{stellen}f}".replace(".", ",").replace("-", "−") + " %"


def bei_ntfy():
    """Gegenprobe: Welche Nachrichten der letzten 12 Stunden (und welche geplanten) liegen wirklich bei ntfy? None = Abfrage fehlgeschlagen."""
    kanal = os.environ.get("NTFY_CHANNEL", "").strip()
    if not kanal:
        return None
    try:
        r = requests.get(f"https://ntfy.sh/{kanal}/json", params={"poll": 1, "since": "12h", "scheduled": 1}, timeout=30)
        r.raise_for_status()
        m = [json.loads(x) for x in r.text.splitlines() if x.strip()]
        return [f"{berlin(datetime.fromtimestamp(x['time'], UTC), '%d.%m. %H:%M')} {x.get('title', '')}" for x in m if x.get("event") == "message"][-10:]
    except Exception as ex:
        print(f"ntfy-Gegenprobe: {type(ex).__name__}")
        return None


def liegt_schon(kanal, titel, text):
    """Liegt genau diese Nachricht schon bei ntfy (letzte 12 Stunden oder vorgemerkt)? Auch bei einer fehlgeschlagenen Abfrage: nein."""
    try:
        r = requests.get(f"https://ntfy.sh/{kanal}/json", params={"poll": 1, "since": "12h", "scheduled": 1}, timeout=30)
        r.raise_for_status()
        m = [json.loads(x) for x in r.text.splitlines() if x.strip()]
        return any(x.get("event") == "message" and x.get("title") == titel and x.get("message", "").strip() == text.strip() for x in m)
    except Exception as ex:
        print(f"ntfy-Abfrage vor dem Senden: {type(ex).__name__}")
        return False


def sende(titel, text, ab, jetzt, wichtig=True, probe=False):
    """Schickt die Nachricht zum Zeitpunkt ab. ntfy kann höchstens 3 Tage vorausplanen.
    Nichts doppelt: Brach ein Lauf nach dem Senden ab oder kam nur die Antwort von ntfy nicht an, liegt die Nachricht schon dort."""
    spaeter = ab - jetzt > timedelta(minutes=1)
    print(f"--- {titel} (Zustellung: {berlin(ab, '%d.%m. %H:%M') if spaeter else 'sofort'})\n{text}\n")
    if probe:
        return
    kanal = os.environ.get("NTFY_CHANNEL", "").strip()
    if not kanal:
        raise RuntimeError("NTFY_CHANNEL fehlt")
    paket = {"topic": kanal, "title": titel, "message": text, "click": JOURNAL,
             "priority": 4 if wichtig else 2, "tags": ["bell" if wichtig else "memo"]}
    if spaeter:
        paket["delay"] = str(int(ab.timestamp()))
    grund = ""
    for n in range(4):
        if liegt_schon(kanal, titel, text):
            print("Liegt schon bei ntfy, wird nicht noch einmal gesendet")
            return
        try:
            r = requests.post("https://ntfy.sh/", data=json.dumps(paket).encode("utf-8"), timeout=30)
            if r.status_code == 200:
                return
            grund = f"HTTP {r.status_code} {r.text[:120]}"
        except requests.RequestException as ex:      # Name der Adresse nicht ausgeben, das Protokoll ist öffentlich
            grund = type(ex).__name__
        time.sleep(5 * (n + 1))
    if liegt_schon(kanal, titel, text):
        return
    raise RuntimeError(f"ntfy: {grund}")


# ---------- Ein Lauf ----------

def lauf(jetzt=None, probe=False):
    jetzt = jetzt or datetime.now(UTC)
    z = json.loads(ZUSTAND.read_text(encoding="utf-8")) if ZUSTAND.exists() else {}
    z.setdefault("gestartet", berlin(jetzt, "%Y-%m-%d"))
    z.setdefault("nq_tag", str(k.letzter_us_tag(jetzt)))
    rows, post, fehler, hinweise, stand = lese_log(), [], [], [], {}
    k.GOLD_BASIS.clear()
    k.GOLD_BASIS.update({"wert": z["gold_basis"]} if z.get("gold_basis") else {})
    erwartet = k.letzter_us_tag(jetzt)

    def bearbeite(key, pos, kurs):
        """pos: Soll-Position je Kerze (Reihe mit Datum)."""
        kerze, m = str(pos.index[-1].date()), MAERKTE[key]
        stand[key] = float(kurs)
        aus = pos[pos == 0]
        seit = None if not pos.iloc[-1] or aus.empty else str(pos.index[pos.index > aus.index[-1]][0].date())
        n = schritt(key, m, int(pos.iloc[-1]), kerze, float(kurs), z, rows, jetzt, seit)
        if n:
            post.append(n)
        offen = aktiv(rows, key)
        if offen and offen.get("entry"):     # Zwischenstand fürs Journal
            tage = (jetzt - zeit(offen["entry_zeit"])).total_seconds() / 86400
            offen.update(stand_pct=round((kurs / offen["entry"] - 1) * 100 - m["kosten"] - m["halten"] * tage / 365, 2), stand_am=kerze)
        pruefbar = pos.index[260:]           # davor fehlt den Durchschnitten der Vorlauf
        for r in rows:                       # Selbstkontrolle: ergeben die heutigen Kurse noch dieselben Signale?
            if r.get("zentrale") == key and pd.Timestamp(r.get("kerze_ein", "1900-01-01")) in pruefbar:
                ok = pos[pd.Timestamp(r["kerze_ein"])] == 1 and (not r.get("kerze_aus") or pos.get(pd.Timestamp(r["kerze_aus"]), 0) == 0)
                if not ok and r.get("regel_ok") is not False:
                    fehler.append(f"{m['markt']}: Signal vom {r['kerze_ein']} ergibt sich aus den heutigen Kursen nicht mehr")
                r["regel_ok"] = bool(ok)

    def buchen():
        q = k.messe_gold_basis()
        if q:
            z["gold_basis"] = k.GOLD_BASIS["wert"] = round(q, 6)
        post.extend((*n, k.handelbar_ab(True, jetzt)) for n in buche(rows, jetzt))

    def krypto():
        gestern = jetzt.astimezone(UTC).date() - timedelta(days=1)
        d = {x: k.pruefe_kerzen(k.lade_krypto(x.upper(), jetzt), MAERKTE[x]["markt"], gestern, sprung=1, krypto=True) for x in ("btc", "eth")}
        for x in d:
            bearbeite(x, pd.Series(pos_krypto(d[x].c, d["btc"].c), index=d[x].index), d[x].c.iloc[-1])

    def us(sym, zweite):
        return k.pruefe_kerzen(k.lade_us(sym, jetzt), sym, erwartet, vergleich=lambda: k.lade_us(zweite, jetzt).c)

    def index():
        for key, etf, idx, fut in (("us100", "QQQ", "^NDX", "NQ=F"), ("us500", "SPY", "^GSPC", "ES=F")):
            d = us(etf, idx)
            k.pruefe_ibs(d, idx, fut, erwartet, etf)
            i = k.lade_us(idx, jetzt).c
            bearbeite(key, pd.Series(pos_ruecksetzer(d.o, d.h, d.l, d.c)[0], index=d.index), i[i.index <= d.index[-1]].iloc[-1])

    def gold():
        g, m = us("GLD", "GC=F"), us("GDX", "GDXJ")
        for x, n in ((g, "GLD"), (m, "GDX")):
            if abs(x.ac.iloc[-1] / x.c.iloc[-1] - 1) > .001:
                raise DatenFehler(f"{n}: bereinigter Kurs passt nicht zum Schlusskurs")
        q = k.GOLD_BASIS.get("wert")
        if not q:
            raise DatenFehler("Gold: Verhältnis Kassa zu Future unbekannt")
        f = k.lade_us("GC=F", jetzt).c
        bearbeite("gold", pos_goldminen(g.ac, m.ac), f[f.index <= g.index[-1]].iloc[-1] * q)

    def nasdaq():
        d5 = k.lade_intraday("60d", "5m")
        P = k.marken(d5, jetzt)
        if P.index[-1] > pd.Timestamp(z["nq_tag"]):
            q, i = k.lade_us("QQQ", jetzt).c, k.lade_us("^NDX", jetzt).c
            hinweise.extend(tagestrend_buchen(P, d5, k.lade_intraday("7d", "1m"), float((i / q).dropna().iloc[-1]), z, rows))

    schluss = datetime(erwartet.year, erwartet.month, erwartet.day, 16, 0, tzinfo=NY)
    for teil in (buchen, krypto, index, gold, nasdaq):
        try:
            teil()
        except NochNichtDa as ex:            # Kerze kommt später: erst ab 8 Stunden nach Börsenschluss ein Fehler
            (fehler if jetzt - schluss > timedelta(hours=8) else hinweise).append(f"{teil.__name__}: {ex}")
        except Exception as ex:
            fehler.append(f"{teil.__name__}: {type(ex).__name__} {ex}")
    # Ausfall-Meldung: Position offen, aber die Regel konnte nicht geprüft werden
    for key in ("us100", "us500", "gold", "btc", "eth"):
        krypto_ = key in ("btc", "eth")
        soll = str(jetzt.astimezone(UTC).date() - timedelta(days=1)) if krypto_ else str(erwartet)
        ueberfaellig = jetzt.astimezone(UTC).hour >= 5 if krypto_ else jetzt - schluss > timedelta(hours=8)
        if aktiv(rows, key) and ueberfaellig and z.get(key, {}).get("kerze", "") < soll and z.get("warnung", {}).get(key) != soll:
            z.setdefault("warnung", {})[key] = soll
            post.append((f"NICHT GEPRÜFT: {MAERKTE[key]['markt']}", "Du hast hier laut Journal eine offene Position, aber die Kursdaten der letzten Nacht fehlen oder "
                         "sind unglaubwürdig. Heute kommt deshalb kein Signal. Der nächste Lauf versucht es wieder", k.handelbar_ab(True, jetzt)))
    w = wochenbericht(z, rows, stand, jetzt)
    if w:
        post.append(w)
    # Erst speichern, dann senden: Bei einem Sendefehler holt der nächste Lauf die Nachricht nach, ohne doppelte Einträge.
    z["post"] = z.get("post", []) + [{"titel": n[0], "text": n[1], "ab": n[2].isoformat(timespec="seconds")} for n in post]

    def merke():
        if not probe:
            ZUSTAND.write_text(json.dumps(z, indent=1, ensure_ascii=False), encoding="utf-8")
    if not probe:
        schreibe_log(rows)
    merke()
    n_vorher = len(z["post"])
    for n in list(z["post"]):
        if zeit(n["ab"]) - jetzt > timedelta(hours=71):      # weiter kann ntfy nicht vorausplanen: nächster Lauf
            continue
        try:
            sende(n["titel"], n["text"], zeit(n["ab"]), jetzt, wichtig=not n["titel"].startswith("Wochenstand"), probe=probe)
        except Exception as ex:
            fehler.append(f"Senden: {ex}")
            break
        z["post"].remove(n)
        merke()
    if not probe:
        if post or n_vorher > len(z["post"]):
            time.sleep(15)                   # ntfy legt Nachrichten einige Sekunden verzögert ab
        z["bei_ntfy"] = bei_ntfy()
        merke()
    print("Zustand:", json.dumps(z, ensure_ascii=False))
    print(*(f"Hinweis: {h}" for h in hinweise), sep="\n")
    if fehler:
        print("FEHLER:", *fehler, sep="\n  ")
        return 1
    print(f"Fertig: {len(post)} neue Nachricht(en).")
    return 0


if __name__ == "__main__":
    sys.exit(lauf(probe="--probe" in sys.argv))
