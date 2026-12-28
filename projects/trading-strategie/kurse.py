"""Kursdaten für die Signal-Zentrale: laden, prüfen, echte Kurse zu einer Uhrzeit nachschlagen.

Grundsatz: Lieber kein Signal als ein Signal aus falschen Daten. Jede Kerzenreihe läuft durch pruefe_kerzen().
Zeiten sind immer UTC, Börsentage immer New Yorker Kalendertage.
"""
import lzma
import time
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests

NY, BERLIN, UTC = ZoneInfo("America/New_York"), ZoneInfo("Europe/Berlin"), timezone.utc
UA = {"User-Agent": "Mozilla/5.0"}


class DatenFehler(RuntimeError):
    """Daten sind da, aber nicht vertrauenswürdig: kein Signal."""


class NochNichtDa(RuntimeError):
    """Die letzte Kerze fehlt noch: im nächsten Lauf erneut versuchen."""


# ---------- Kalender ----------

@lru_cache(None)
def us_feiertage(jahr):
    def ntr(monat, wochentag, n):          # n-ter Wochentag im Monat, n=-1 = letzter
        tage = [date(jahr, monat, t) for t in range(1, 32) if t <= 28 or _gibt_es(jahr, monat, t)]
        treffer = [t for t in tage if t.weekday() == wochentag]
        return treffer[n - 1] if n > 0 else treffer[n]

    def beobachtet(t):
        return t - timedelta(days=1) if t.weekday() == 5 else t + timedelta(days=1) if t.weekday() == 6 else t
    f = {ntr(1, 0, 3), ntr(2, 0, 3), karfreitag(jahr), ntr(5, 0, -1), ntr(9, 0, 1), ntr(11, 3, 4),
         beobachtet(date(jahr, 7, 4)), beobachtet(date(jahr, 12, 25))}
    if jahr >= 2022:
        f.add(beobachtet(date(jahr, 6, 19)))
    neujahr = date(jahr, 1, 1)
    if neujahr.weekday() != 5:             # Neujahr am Samstag wird nicht nachgeholt
        f.add(beobachtet(neujahr))
    return frozenset(f)


def _gibt_es(j, m, t):
    try:
        date(j, m, t)
        return True
    except ValueError:
        return False


def karfreitag(j):
    a, b, c = j % 19, j // 100, j % 100
    d, e, f = b // 4, b % 4, (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    q = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * q) // 451
    monat, tag = divmod(h + q - 7 * m + 114, 31)
    return date(j, monat, tag + 1) - timedelta(days=2)


def halber_tag(t):
    """Verkürzte US-Handelstage (Schluss 13:00 New York): Tag nach Thanksgiving, Heiligabend, Tag vor dem Unabhängigkeitstag."""
    return ist_us_tag(t) and ((t.month == 11 and t.weekday() == 4 and 23 <= t.day <= 29) or (t.month, t.day) == (12, 24)
                              or ((t.month, t.day) == (7, 3) and t.weekday() < 4))


def ist_us_tag(t):
    return t.weekday() < 5 and t not in us_feiertage(t.year)


def letzter_us_tag(jetzt):
    """Letzter US-Handelstag, dessen Schluss (16:00 New York) mindestens 10 Minuten her ist."""
    ny = jetzt.astimezone(NY)
    t = ny.date() if (ny.hour, ny.minute) >= (16, 10) else ny.date() - timedelta(days=1)
    while not ist_us_tag(t):
        t -= timedelta(days=1)
    return t


def cfd_offen(t):
    """Werden Index- und Gold-CFDs an diesem Kalendertag um 07:00 Uhr deutscher Zeit gehandelt?
    Fallen Weihnachten oder Neujahr auf ein Wochenende, ist auch der Ersatztag zu (z. B. Montag, 26.12.2022)."""
    zu = {date(t.year, 12, 25), date(t.year, 1, 1), karfreitag(t.year)}
    ersatz = {x for x in us_feiertage(t.year) if x.month == 1 and x.day <= 2 or x.month == 12}
    return t.weekday() < 5 and t not in zu | ersatz


def cfd_schluss(t):
    """Stunde (deutsche Zeit), ab der CFDs an diesem Tag nicht mehr handelbar sind: freitags 23 Uhr, Heiligabend und Silvester 19 Uhr."""
    return 19 if (t.month, t.day) in ((12, 24), (12, 31)) else 23 if t.weekday() == 4 else 24


def um_sieben(t):
    return datetime(t.year, t.month, t.day, 7, 0, tzinfo=BERLIN).astimezone(UTC)


def handelbar_ab(krypto, jetzt):
    """Ab wann kann Tobias handeln? Nachts erst 07:00 Uhr, CFDs nur an Handelstagen. Sonst sofort."""
    b = jetzt.astimezone(BERLIN)
    t, hm = b.date(), (b.hour, b.minute)
    if (6, 50) <= hm < (22, 30) and (krypto or (cfd_offen(t) and b.hour < cfd_schluss(t))):
        return jetzt.astimezone(UTC)
    if hm >= (6, 50):                      # heute geht nichts mehr, ab morgen suchen
        t += timedelta(days=1)
    while not (krypto or cfd_offen(t)):
        t += timedelta(days=1)
    return um_sieben(t)


# ---------- Laden ----------

def _versuche(fns, was, mindestens=60, pausen=(5, 10, 0)):
    fehler = []
    for pause in pausen:
        for fn in fns:
            try:
                d = fn()
                if d is not None and len(d) >= mindestens:
                    return d
                fehler.append(f"{fn.__name__}: zu wenig Daten")
            except Exception as ex:
                fehler.append(f"{fn.__name__}: {type(ex).__name__} {str(ex)[:80]}")
        time.sleep(pause)
    raise DatenFehler(f"Keine Kursdaten für {was}: " + " | ".join(fehler[-4:]))


def yahoo_direkt(sym, spanne, takt):
    """spanne: z. B. "3y" oder ein Startjahr wie "1999" (Yahoo liefert bei "max" sonst still Monatskerzen)."""
    zeitraum = {"period1": int(datetime(int(spanne), 1, 1, tzinfo=UTC).timestamp()), "period2": int(time.time())} if spanne.isdigit() else {"range": spanne}
    for host in ("query1", "query2"):
        r = requests.get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}", headers=UA, timeout=30,
                         params={"interval": takt, "events": "div,split", **zeitraum})
        if r.status_code == 200:
            break
    r.raise_for_status()
    x = r.json()["chart"]["result"][0]
    q = x["indicators"]["quote"][0]
    ac = (x["indicators"].get("adjclose") or [{}])[0].get("adjclose") or q["close"]
    d = pd.DataFrame({"o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"], "ac": ac},
                     index=pd.to_datetime(x["timestamp"], unit="s", utc=True))
    if takt == "1d" and pd.Series(d.index).diff().median() > pd.Timedelta(days=2):
        raise DatenFehler(f"{sym}: Yahoo liefert keine Tageskerzen")
    return d.dropna()


def yahoo_paket(sym, spanne, takt):
    import yfinance as yf
    d = yf.Ticker(sym).history(period=spanne, interval=takt, auto_adjust=False)
    d = d.rename(columns={"Open": "o", "High": "h", "Low": "l", "Close": "c", "Adj Close": "ac"})
    if "ac" not in d:
        d["ac"] = d["c"]
    d.index = d.index.tz_convert("UTC")
    return d[["o", "h", "l", "c", "ac"]].dropna()


def yahoo(sym, spanne, takt, mindestens=60):
    def direkt():
        return yahoo_direkt(sym, spanne, takt)

    def paket():
        return yahoo_paket(sym, spanne, takt)
    d = _versuche([direkt, paket], f"{sym} {takt}", mindestens)
    return d[~d.index.duplicated(keep="last")].sort_index()


def lade_us(sym, jetzt):
    """Fertige US-Tageskerzen (Index = New Yorker Börsentag)."""
    d = yahoo(sym, "3y", "1d")
    d.index = pd.DatetimeIndex(d.index.tz_convert(NY).date)
    d = d[~d.index.duplicated(keep="last")]
    return d[d.index <= pd.Timestamp(letzter_us_tag(jetzt))]


def lade_krypto(coin, jetzt):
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

    def yahoo_tage():
        d = yahoo_direkt(f"{coin}-USD", "3y", "1d")
        d.index = d.index.tz_localize(None).normalize()
        return d[["o", "h", "l", "c"]]
    heute = pd.Timestamp(jetzt.astimezone(UTC).date())
    d = _versuche([binance, kraken, yahoo_tage], coin)
    d = d[~d.index.duplicated(keep="last")]
    d = d[d.index < heute]
    # zweite Quelle: Schlusskurs muss passen (damit ist auch jeder große Tagessprung bestätigt)
    for quelle in (kraken, yahoo_tage):
        try:
            z = quelle()
            z = z[z.index < heute]
            if d.index[-1] in z.index:
                ab = abs(z.c[d.index[-1]] / d.c.iloc[-1] - 1)
                if ab > .02:
                    raise DatenFehler(f"{coin}: zwei Quellen weichen {ab * 100:.1f} % ab")
                break
        except DatenFehler:
            raise
        except Exception:
            continue
    return d


# ---------- Prüfen ----------

def pruefe_kerzen(d, name, erwartet, mindestens=260, sprung=.08, krypto=False, vergleich=None):
    """Wirft DatenFehler oder NochNichtDa. Lehre aus dem Test: zu kurze Historie, Lücken und Ausreißer verfälschen Regeln still.
    vergleich: Funktion, die eine zweite Schlusskursreihe lädt. Ein großer Tagessprung zählt nur als Fehler, wenn sie ihn nicht bestätigt
    (Gold fiel am 30.01.2026 wirklich um 10 %, so ein Tag darf den Verkauf nicht blockieren)."""
    if len(d) < mindestens:
        raise DatenFehler(f"{name}: nur {len(d)} Kerzen, nötig sind {mindestens} (200-Tage-Linie braucht Vorlauf)")
    letzter = d.index[-1].date()
    if letzter < erwartet:
        raise NochNichtDa(f"{name}: letzte Kerze {letzter:%d.%m.}, erwartet {erwartet:%d.%m.}")
    if letzter > erwartet:
        raise DatenFehler(f"{name}: Kerze {letzter:%d.%m.} ist noch nicht abgeschlossen")
    x = d.iloc[-mindestens:]
    if not np.isfinite(x[["o", "h", "l", "c"]].values).all() or (x[["o", "h", "l", "c"]].values <= 0).any():
        raise DatenFehler(f"{name}: leere oder negative Kurse")
    if (x.h < x[["o", "c"]].max(axis=1) * .998).any() or (x.l > x[["o", "c"]].min(axis=1) * 1.002).any():
        raise DatenFehler(f"{name}: Hoch/Tief passt nicht zu Eröffnung/Schluss")
    tage = [t.date() for t in pd.date_range(d.index[-60], d.index[-1])]
    fehlt = [t for t in tage if (krypto or ist_us_tag(t)) and pd.Timestamp(t) not in d.index]
    if len(fehlt) > 1:
        raise DatenFehler(f"{name}: {len(fehlt)} Kerzen fehlen, z. B. {fehlt[0]:%d.%m.}")
    s = x.c.iloc[-1] / x.c.iloc[-2] - 1
    if abs(s) > sprung:
        v = vergleich() if vergleich else d.c[:0]
        v = v[v.index <= d.index[-1]]
        zweit = v.iloc[-1] / v.iloc[-2] - 1 if len(v) > 1 and v.index[-1] == d.index[-1] else None
        if zweit is None or zweit * s <= 0 or not .4 < zweit / s < 2.5:
            raise DatenFehler(f"{name}: Tagessprung {s * 100:+.0f} % wird von der zweiten Quelle nicht bestätigt")
    return d


def lage(h, l, c):
    """Wo liegt der Schluss in der Tagesspanne? 0 = am Tief, 1 = am Hoch."""
    return (c - l) / max(h - l, 1e-9)


def pruefe_ibs(etf, index, future, tag, name):
    """Schlusskurslage der ETF-Kerze gegen Index und Future. Fehler nur, wenn alle verfügbaren Vergleiche klar widersprechen.
    Im Test lagen ETF und CFD an 98 % der Tage auf derselben Seite."""
    e, andere = etf.iloc[-1], []
    a = lage(e.h, e.l, e.c)
    try:
        i = yahoo(index, "1mo", "1d", 5)
        i = i[np.asarray(i.index.tz_convert(NY).date) == tag].iloc[-1]
        andere.append(lage(i.h, i.l, i.c))
    except Exception:
        pass
    try:
        f = yahoo(future, "5d", "5m", 30)
        t = f.index.tz_convert(NY)
        m = np.asarray(t.hour * 60 + t.minute)
        g = f[(np.asarray(t.date) == tag) & (m >= 570) & (m < 960)]
        if len(g) >= 35:
            andere.append(lage(g.h.max(), g.l.min(), g.c.iloc[-1]))
    except Exception:
        pass
    if andere and min(abs(a - b) for b in andere) > .30:
        raise DatenFehler(f"{name}: Schlusskurslage {a:.2f} passt nicht zu Index und Future ({', '.join(f'{b:.2f}' for b in andere)})")
    return a, andere


# ---------- Kurs zu einer Uhrzeit ----------

DUKA = {"us100": ("USATECHIDXUSD", 1e3), "us500": ("USA500IDXUSD", 1e3), "gold": ("XAUUSD", 1e3), "btc": ("BTCUSD", 10), "eth": ("ETHUSD", 10)}
FUTURE = {"us100": ("NQ=F", "^NDX"), "us500": ("ES=F", "^GSPC"), "gold": ("GC=F", None)}


DUKA_AUSFAELLE = []         # antwortet Dukascopy zweimal nicht, wird die Quelle für diesen Lauf übersprungen (der nächste versucht es wieder)


@lru_cache(64)
def _duka_stunde(sym, teiler, stunde):
    u = f"https://datafeed.dukascopy.com/datafeed/{sym}/{stunde.year}/{stunde.month - 1:02d}/{stunde.day:02d}/{stunde.hour:02d}h_ticks.bi5"
    if len(DUKA_AUSFAELLE) >= 2:
        raise DatenFehler("übersprungen, keine Antwort in diesem Lauf")
    for n in range(2):
        try:
            r = requests.get(u, headers=UA, timeout=25)
            if r.status_code == 404 or (r.status_code == 200 and not r.content):
                return None
            if r.status_code == 200:
                x = np.frombuffer(lzma.decompress(r.content), dtype=np.dtype([("ms", ">u4"), ("a", ">u4"), ("b", ">u4"), ("va", ">f4"), ("vb", ">f4")]))
                return x["ms"].astype(float), (x["a"].astype(float) + x["b"]) / 2 / teiler
        except Exception:
            pass
        time.sleep(4)
    DUKA_AUSFAELLE.append(u)
    raise DatenFehler(f"Dukascopy {sym}: keine Antwort")


def kurs_cfd(key, t, toleranz=90):
    """Mittelkurs des CFD bzw. Kassa-Goldes ab Zeitpunkt t (Dukascopy). Echter CFD-Kurs, aber manchmal langsam."""
    sym, teiler = DUKA[key]
    for h in range(min(toleranz, 720) // 60 + 1):
        std = (t + timedelta(hours=h)).replace(minute=0, second=0, microsecond=0)
        x = _duka_stunde(sym, teiler, std)
        if x is not None:
            ms, p = x
            i = np.searchsorted(ms, max(0, (t - std).total_seconds() * 1000))
            if i < len(ms):
                z = std + timedelta(milliseconds=float(ms[i]))
                if z - t <= timedelta(minutes=toleranz):
                    return float(p[i]), z
    return None


@lru_cache(16)
def _takt(sym, spanne, takt):
    return yahoo(sym, spanne, takt, 30)


def _future(key, t, toleranz=90):
    """(Kurs, Zeit) des Futures ab Zeitpunkt t aus 5-Minuten-Kerzen."""
    d = _takt(FUTURE[key][0], "1mo", "5m")
    i = d.index.searchsorted(pd.Timestamp(t))
    if i < len(d) and d.index[i] - pd.Timestamp(t) <= pd.Timedelta(minutes=toleranz):
        return float(d.o.iloc[i]), d.index[i].to_pydatetime()
    return None


GOLD_BASIS = {}      # Verhältnis Kassa/Future, wird von der Signal-Zentrale im Zustand gemerkt


def messe_gold_basis():
    """Kassa-Gold (Swissquote, ersatzweise gold-api.com) geteilt durch Future, nur wenn beide gerade gehandelt werden."""
    kassa = None
    try:
        r = requests.get("https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/XAU/USD", headers=UA, timeout=20)
        x = r.json()[0]
        if time.time() - x["ts"] / 1000 < 600:
            kassa = (x["spreadProfilePrices"][0]["bid"] + x["spreadProfilePrices"][0]["ask"]) / 2
    except Exception:
        pass
    if kassa is None:
        try:
            x = requests.get("https://api.gold-api.com/price/XAU", headers=UA, timeout=20).json()
            kassa = float(x["price"])
        except Exception:
            return None
    try:
        d = yahoo("GC=F", "1d", "1m", 1)
    except DatenFehler:                      # sonntags liefert Yahoo keine Minutenkurse: kein Fehler, alter Wert gilt weiter
        return None
    if (pd.Timestamp.now(tz="UTC") - d.index[-1]) > pd.Timedelta(minutes=20):
        return None
    q = kassa / float(d.c.iloc[-1])
    if .97 < q < 1.03:
        GOLD_BASIS["wert"] = q
        return q
    return None


def kassa_faktor(key, t):
    """Womit der Futurekurs malgenommen wird, damit der Kurs des CFD (Kassa) herauskommt."""
    if key == "gold":
        if "wert" not in GOLD_BASIS:
            raise DatenFehler("Gold: Verhältnis Kassa zu Future unbekannt")
        return GOLD_BASIS["wert"]
    tag = letzter_us_tag(t)
    k = _takt(FUTURE[key][1], "3mo", "1d")
    k = k.set_axis(pd.DatetimeIndex(k.index.tz_convert(NY).date))
    f = _takt(FUTURE[key][0], "1mo", "5m")
    schluss = pd.Timestamp(datetime(tag.year, tag.month, tag.day, 16, 0, tzinfo=NY))
    f = f[(f.index <= schluss) & (f.index > schluss - pd.Timedelta(hours=8))]
    if pd.Timestamp(tag) not in k.index or f.empty:
        raise DatenFehler(f"{key}: kein Schlusskurs vom {tag:%d.%m.}")
    return float(k.c[pd.Timestamp(tag)]) / float(f.o.iloc[-1])


def kurs_future(key, t, toleranz=90):
    """Kassakurs ab Zeitpunkt t, abgeleitet aus dem Future (Yahoo)."""
    x = _future(key, t, toleranz)
    return (x[0] * kassa_faktor(key, t), x[1]) if x else None


def kurs_krypto(key, t, boerse="binance"):
    coin = key.upper()
    if boerse == "binance":
        r = requests.get("https://data-api.binance.vision/api/v3/klines", timeout=30,
                         params={"symbol": f"{coin}USDT", "interval": "1m", "startTime": int(t.timestamp() * 1000), "limit": 1})
        r.raise_for_status()
        x = r.json()
        return (float(x[0][1]), datetime.fromtimestamp(x[0][0] / 1000, UTC)) if x else None
    d = _takt(f"{coin}-USD", "1mo", "5m")
    i = d.index.searchsorted(pd.Timestamp(t))
    return (float(d.o.iloc[i]), d.index[i].to_pydatetime()) if i < len(d) else None


def kurs_um(key, t, toleranz=90, quelle=None):
    """Erster handelbarer Kurs ab t. Rückgabe (Kurs, Zeit, Quelle) oder None. quelle: nur diese eine Quelle fragen."""
    if key in ("btc", "eth"):
        wege = [("Binance", lambda: kurs_krypto(key, t)), ("Yahoo", lambda: kurs_krypto(key, t, "yahoo"))]
    else:
        wege = [("Dukascopy", lambda: kurs_cfd(key, t, toleranz)), ("Yahoo-Future", lambda: kurs_future(key, t, toleranz))]
    for name, fn in wege:
        if quelle and name != quelle:
            continue
        try:
            x = fn()
            if x and x[0] > 0:
                return x[0], x[1], name
        except Exception as ex:
            print(f"  Kurs {key} um {t:%d.%m. %H:%M} UTC, {name}: {str(ex)[:80]}")
    return None


def zweite_quelle(erste):
    return {"Binance": "Yahoo", "Yahoo": "Binance", "Dukascopy": "Yahoo-Future", "Yahoo-Future": "Dukascopy"}[erste]


def stundenkerzen(key, von, bis):
    """Kerzen rund um die Uhr zwischen zwei Zeitpunkten: Krypto Binance, sonst Future (nur für Verhältnisse)."""
    if key in ("btc", "eth"):
        x, start = [], int(von.timestamp() * 1000)
        while start < bis.timestamp() * 1000:
            r = requests.get("https://data-api.binance.vision/api/v3/klines", timeout=30,
                             params={"symbol": f"{key.upper()}USDT", "interval": "1h", "startTime": start, "limit": 1000})
            r.raise_for_status()
            z = r.json()
            if not z:
                break
            x += z
            start = z[-1][0] + 3600_000
        d = pd.DataFrame([[float(v) for v in z[1:5]] for z in x], columns=list("ohlc"), index=pd.to_datetime([z[0] for z in x], unit="ms", utc=True))
    else:
        d = _takt(FUTURE[key][0], "6mo", "1h")
    return d[(d.index >= pd.Timestamp(von)) & (d.index < pd.Timestamp(bis))]


def stop_treffer(key, von, bis, einstieg, stop, kerzen=None, rutsch=5e-4):
    """Wurde der Notstop zwischen von und bis erreicht? Rückgabe (Ausführungskurs, Zeit) oder None.
    Bei Kurslücken gilt der schlechtere Eröffnungskurs, dazu 0,05 % schlechtere Ausführung."""
    d = stundenkerzen(key, von, bis) if kerzen is None else kerzen
    if d.empty:
        return None
    f = 1.0 if key in ("btc", "eth") else einstieg / float(d.o.iloc[0])
    t = d.index[d.l * f <= stop]
    return (min(stop, float(d.o[t[0]]) * f) * (1 - rutsch), t[0].to_pydatetime()) if len(t) else None


# ---------- Minutenkurse für den Nasdaq-Tagestrend ----------

def lade_intraday(spanne, takt, sym="QQQ"):
    """Kerzen mit den Spalten tag (New Yorker Börsentag) und m (Minuten seit 09:30 New York)."""
    d = yahoo(sym, spanne, takt)
    t = d.index.tz_convert(NY)
    return d.assign(tag=pd.DatetimeIndex(t.date), m=np.asarray(t.hour * 60 + t.minute) - 570)


def marken(d, jetzt):
    """Tage x 14 Kurse an den 30-Minuten-Marken (nur vollständige Handelstage, halbe Tage fehlen wie im Test)."""
    letzter, zeilen, tage = letzter_us_tag(jetzt), [], []
    for tag, g in d[(d.m >= 0) & (d.m < 390)].groupby("tag"):
        g = g.set_index("m")
        if len(g) < 74 or tag.date() > letzter or not ist_us_tag(tag.date()):
            continue
        zeilen.append([g.o.get(s, np.nan) for s in range(0, 390, 30)] + [g.c.iloc[-1]])
        tage.append(tag)
    p = pd.DataFrame(zeilen, index=pd.DatetimeIndex(tage))
    p = p[p.notna().all(axis=1)]
    if len(p) < 20:
        raise DatenFehler(f"nur {len(p)} vollständige Tage mit 5-Minuten-Kursen")
    return p
