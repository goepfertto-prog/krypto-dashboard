"""Läuft in der Cloud vor jedem Signal-Lauf. Schlägt ein Test fehl, wird nichts berechnet und nichts verschickt.
Jeder Test mit „lehre“ im Namen steht für einen Fehler, der bei der Prüfung am 25.12.2026 gefunden wurde und nicht wiederkommen soll."""
import json
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

import kurse as k
import signal_zentrale as z
import trading_journal as tj

UTC = timezone.utc


def kerzen(schluss, ab="2024-01-01"):
    c = np.asarray(schluss, float)
    return pd.DataFrame({"o": c, "h": c * 1.01, "l": c * .99, "c": c, "ac": c}, index=pd.date_range(ab, periods=len(c)))


def zufall(n=600, saat=1):
    r = np.random.default_rng(saat)
    c = 100 * np.exp(np.cumsum(r.normal(0, .02, n)))
    o = c * np.exp(r.normal(0, .005, n))
    return pd.DataFrame({"o": o, "h": np.maximum(o, c) * (1 + r.random(n) * .01), "l": np.minimum(o, c) * (1 - r.random(n) * .01), "c": c},
                        index=pd.date_range("2023-01-01", periods=n))


# ---------- Regeln ----------

def test_ruecksetzer_rein_und_raus():
    #                 mitte  unten  mitte  oben  oben
    pos, ibs = z.pos_ruecksetzer([1] * 5, [10] * 5, [0] * 5, [5, 1, 5, 9, 9])
    assert list(pos) == [0, 1, 1, 0, 0]
    assert ibs[1] == pytest.approx(.1)


def test_krypto_braucht_trend_und_200_tage_linie():
    auf = kerzen(np.linspace(100, 300, 400)).c
    ab = kerzen(np.linspace(300, 100, 400)).c
    assert z.pos_krypto(auf, auf)[-1] == 1
    assert z.pos_krypto(ab, ab)[-1] == 0
    assert z.pos_krypto(auf, ab)[-1] == 0          # Coin steigt, Bitcoin unter 200-Tage-Linie


def test_goldminen():
    g = kerzen([100] * 80).ac
    m = kerzen(list(np.linspace(20, 30, 80))).ac
    assert z.pos_goldminen(g, m).iloc[-1] == 1
    assert z.pos_goldminen(g, m[::-1].set_axis(m.index)).iloc[-1] == 0


def test_lehre_kein_blick_in_die_zukunft():
    """Das Signal eines Tages darf sich nicht ändern, wenn spätere Kerzen dazukommen."""
    a, b = zufall(saat=1), zufall(saat=2)
    voll = (z.pos_ruecksetzer(a.o, a.h, a.l, a.c)[0], z.pos_krypto(a.c, b.c), z.pos_goldminen(a.c, b.c).values)
    for n in (260, 333, 480, 599):
        x, y = a.iloc[:n], b.iloc[:n]
        assert z.pos_ruecksetzer(x.o, x.h, x.l, x.c)[0][-1] == voll[0][n - 1]
        assert z.pos_krypto(x.c, y.c)[-1] == voll[1][n - 1]
        assert z.pos_goldminen(x.c, y.c).iloc[-1] == voll[2][n - 1]


def test_lehre_vorlauf_der_200_tage_linie():
    auf = kerzen(np.linspace(100, 300, 400)).c
    assert z.pos_krypto(auf, auf)[198] == 0 and z.pos_krypto(auf, auf)[199] == 1


# ---------- Nasdaq-Tagestrend ----------

def trendtag():
    o = 100 + np.linspace(0, 3, 391)
    return np.full(14, .002), 100.0, o, o + .01, o - .01


def test_lehre_order_kommt_erst_nach_dem_signal():
    """Der alte Test kaufte zum Kurs des Signals selbst. Richtig: 2 Minuten später, zum Kurs dieser Minute."""
    weg, vor, o, h, l = trendtag()
    me, ma, r, e, x, grund = z.tagestrend_tag(weg, vor, o, h, l)[0]
    assert (me, ma, r, grund) == (32, 390, 1, "Börsenschluss") and e == o[32] and x == o[390]


def test_tagestrend_notstop_und_nichts_ueber_nacht():
    weg, vor, o, h, l = trendtag()
    l = l.copy()
    l[50] = o[32] * .99                            # kurzer Absturz unter den Notstop von 0,8 %
    T = z.tagestrend_tag(weg, vor, o, h, l)
    assert T[0][5] == "Notstop" and T[0][1] == 50 and T[0][4] == pytest.approx(o[32] * .992 * (1 - 2e-4))
    assert all(ma <= 390 for _, ma, *_ in T)


def test_minuten_luecke_nimmt_nie_den_besseren_frueheren_kurs():
    g = pd.DataFrame({"m": [0, 1, 2, 5], "o": [1., 2, 3, 6], "h": [1., 2, 3, 6], "l": [1., 2, 3, 6], "c": [1.5, 2.5, 3.5, 6.5]})
    o, h, l = z.minuten_reihe(g)
    assert o[3] == o[4] == 6 and o[390] == 6.5


# ---------- Uhrzeiten und Feiertage ----------

def berlin(s):
    return datetime.fromisoformat(s).replace(tzinfo=k.BERLIN)


@pytest.mark.parametrize("signal, cfd, krypto", [
    ("2026-12-29 04:00", "2026-12-29 07:00", "2026-12-29 07:00"),      # normale Nacht
    ("2026-12-28 22:15", "2026-12-28 22:15", "2026-12-28 22:15"),      # kurz nach US-Schluss: sofort
    ("2026-12-25 03:49", "2026-12-28 07:00", "2026-12-25 07:00"),      # erster Weihnachtstag, danach Wochenende
    ("2026-12-24 22:15", "2026-12-28 07:00", "2026-12-24 22:15"),      # Heiligabend schließt früher
    ("2027-01-01 02:00", "2027-01-04 07:00", "2027-01-01 07:00"),      # Neujahr
    ("2027-03-26 02:00", "2027-03-29 07:00", "2027-03-26 07:00"),      # Karfreitag
    ("2026-07-10 23:30", "2026-07-13 07:00", "2026-07-11 07:00"),      # Freitagnacht
    ("2022-12-24 02:00", "2022-12-27 07:00", "2022-12-24 07:00"),      # Weihnachten am Sonntag: Montag ist auch zu
    ("2027-12-24 02:00", "2027-12-27 07:00", "2027-12-24 07:00"),      # Weihnachten am Samstag: Freitag ist auch zu
    ("2022-12-31 02:00", "2023-01-03 07:00", "2022-12-31 07:00"),      # Neujahr am Sonntag
])
def test_lehre_nachricht_erst_wenn_man_handeln_kann(signal, cfd, krypto):
    assert k.handelbar_ab(False, berlin(signal)) == berlin(cfd)
    assert k.handelbar_ab(True, berlin(signal)) == berlin(krypto)


def test_us_kalender():
    for t in ("2026-11-26", "2026-12-25", "2027-01-01", "2027-03-26", "2027-07-05", "2027-12-24"):
        assert not k.ist_us_tag(date.fromisoformat(t))
    assert k.ist_us_tag(date(2026, 12, 24)) and k.halber_tag(date(2026, 12, 24)) and k.halber_tag(date(2026, 11, 27))
    assert k.letzter_us_tag(datetime(2026, 12, 28, 20, 0, tzinfo=UTC)) == date(2026, 12, 24)     # Montag vor Börsenschluss


# ---------- Datenprüfung ----------

def boerse(n=300, ende="2026-12-24"):
    tage = [t for t in pd.date_range(end=ende, periods=2 * n) if k.ist_us_tag(t.date())][-n:]
    return kerzen(np.linspace(100, 120, n)).set_axis(pd.DatetimeIndex(tage))


def test_lehre_schlechte_daten_geben_kein_signal():
    d, soll = boerse(), date(2026, 12, 24)
    assert k.pruefe_kerzen(d, "ok", soll) is d
    for kaputt in (d.iloc[-200:], d.drop(d.index[[-5, -9]]), d.assign(h=d.c * .9), d.assign(c=np.r_[d.c.values[:-1], np.nan])):
        with pytest.raises(k.DatenFehler):
            k.pruefe_kerzen(kaputt, "kaputt", soll)
    with pytest.raises(k.NochNichtDa):              # Kerze fehlt noch: warten, kein Fehler
        k.pruefe_kerzen(d.iloc[:-1], "alt", soll)
    with pytest.raises(k.DatenFehler):              # Kerze von heute ist noch nicht fertig
        k.pruefe_kerzen(d, "zu neu", date(2026, 12, 23))


def test_lehre_echter_absturz_blockiert_den_verkauf_nicht():
    """Gold fiel am 30.01.2026 um 10 %. Ein Sprung zählt nur als Fehler, wenn die zweite Quelle ihn nicht zeigt."""
    d, soll = boerse(), date(2026, 12, 24)
    c = d.c.copy()
    c.iloc[-1] *= .88
    d = d.assign(o=c, h=c * 1.01, l=c * .99, c=c)
    assert k.pruefe_kerzen(d, "bestätigt", soll, vergleich=lambda: c * 30) is d
    for zweite in (None, lambda: boerse().c):
        with pytest.raises(k.DatenFehler):
            k.pruefe_kerzen(d, "nicht bestätigt", soll, vergleich=zweite)


# ---------- Buchung ----------

@pytest.fixture
def markt(monkeypatch):
    """Künstlicher Markt: Kurs je Zeitpunkt und Stundenkerzen lassen sich setzen."""
    m = {"kurs": 100.0, "kerzen": pd.DataFrame(columns=list("ohlc"))}
    monkeypatch.setattr(k, "kurs_um", lambda key, t, toleranz=90, quelle=None: (m["kurs"], t, "Test"))
    monkeypatch.setattr(k, "stundenkerzen", lambda key, von, bis: m["kerzen"])
    return m


def test_lehre_einstieg_ist_der_echte_kurs_um_sieben(markt):
    """Früher stand der Schlusskurs im Journal. Den bekommt um 07:00 Uhr niemand mehr."""
    zst, rows, m = {}, [], z.MAERKTE["us100"]
    nacht = berlin("2026-12-29 02:00")
    titel, text, ab = z.schritt("us100", m, 1, "2026-12-28", 100.0, zst, rows, nacht)
    assert titel.startswith("KAUFEN") and ab == berlin("2026-12-29 07:00") and rows[0]["entry"] is None
    markt["kurs"] = 101.0
    z.buche(rows, nacht + timedelta(hours=1))
    assert rows[0]["entry"] is None                 # vor 07:00 Uhr wird nichts gebucht
    z.buche(rows, berlin("2026-12-29 22:20"))
    assert rows[0]["entry"] == 101.0 and rows[0]["stop_loss"] is None
    assert z.schritt("us100", m, 1, "2026-12-28", 100.0, zst, rows, nacht) is None               # dieselbe Kerze zählt einmal
    assert z.schritt("us100", m, 0, "2026-12-29", 103.0, zst, rows, berlin("2026-12-30 02:00"))[0].startswith("VERKAUFEN")
    assert rows[0]["outcome"] == "pending"
    markt["kurs"] = 102.0
    z.buche(rows, berlin("2026-12-30 22:20"))
    r = rows[0]
    assert (r["exit"], r["outcome"], r["grund"], r["tage"]) == (102.0, "win", "Regel dreht", 1.0)
    # Lehre: Haltekosten gehören dazu
    assert r["ret_pct"] == pytest.approx((102 / 101 - 1) * 100 - m["kosten"] - 8 / 365, abs=.006)


def test_lehre_nach_notstop_keine_sperre(markt):
    """Die alte Sperre nach dem Notstop hat im Test die beste Phase von Ethereum verpasst."""
    zst, rows, m = {}, [], z.MAERKTE["btc"]
    z.schritt("btc", m, 1, "2026-12-27", 100.0, zst, rows, berlin("2026-12-28 03:00"))
    markt["kerzen"] = pd.DataFrame({"o": [100., 90, 72], "h": [101., 91, 73], "l": [99., 71, 60], "c": [90., 72, 65]},
                                   index=pd.date_range("2026-12-28 06:00", periods=3, freq="h", tz="UTC"))
    post = z.buche(rows, berlin("2026-12-29 02:00"))
    assert rows[0]["stop_loss"] == 70.0 and rows[0]["grund"] == "Notstop" and rows[0]["exit"] == pytest.approx(70 * .9995, abs=.01)
    assert post[0][0].startswith("NOTSTOP")
    assert z.schritt("btc", m, 1, "2026-12-28", 72.0, zst, rows, berlin("2026-12-29 02:00"))[0].startswith("KAUFEN")
    assert len(rows) == 2


def test_stop_bei_kursluecke_zum_schlechteren_kurs():
    d = pd.DataFrame({"o": [200., 180], "h": [201., 181], "l": [199., 179], "c": [200., 180]}, index=pd.date_range("2026-12-28", periods=2, freq="h", tz="UTC"))
    kurs, _ = k.stop_treffer("gold", None, None, 100.0, 94.0, kerzen=d)      # Future 200 entspricht Einstieg 100
    assert kurs == pytest.approx(90 * .9995)


# ---------- Ganzer Lauf ----------

@pytest.fixture
def welt(tmp_path, monkeypatch, markt):
    auf = kerzen(np.linspace(100, 300, 400)).set_axis(pd.date_range(end="2026-12-28", periods=400))
    monkeypatch.setattr(z, "LOG", tmp_path / "log.jsonl")
    monkeypatch.setattr(z, "ZUSTAND", tmp_path / "z.json")
    monkeypatch.setattr(tj, "DATEI", tmp_path / "journal.xlsx")
    monkeypatch.setattr(k, "lade_krypto", lambda c, j: auf)
    monkeypatch.setattr(k, "lade_us", lambda s, j: boerse(400, "2026-12-28") if s != "GDX" else boerse(400, "2026-12-28") * 1.0)
    monkeypatch.setattr(k, "pruefe_ibs", lambda *a: None)
    monkeypatch.setattr(k, "messe_gold_basis", lambda: .997)
    monkeypatch.setattr(k, "lade_intraday", lambda *a: (_ for _ in ()).throw(k.NochNichtDa("Test")))
    gesendet = []
    monkeypatch.setattr(z, "bei_ntfy", lambda: [])
    monkeypatch.setattr(z.time, "sleep", lambda s: None)
    monkeypatch.setattr(z, "sende", lambda titel, text, ab, jetzt, **kw: gesendet.append((titel, ab)))
    return gesendet


def test_sendefehler_wird_nachgeholt_und_nichts_doppelt(welt, monkeypatch):
    jetzt, gut = berlin("2026-12-29 03:00"), z.sende

    def kaputt(*a, **kw):
        raise RuntimeError("ntfy weg")
    monkeypatch.setattr(z, "sende", kaputt)
    assert z.lauf(jetzt) == 1
    monkeypatch.setattr(z, "sende", gut)
    assert z.lauf(jetzt) == 0
    assert sorted(t for t, _ in welt) == ["KAUFEN: Bitcoin", "KAUFEN: Ethereum"] and all(ab == berlin("2026-12-29 07:00") for _, ab in welt)
    assert z.lauf(jetzt) == 0 and len(welt) == 2 and len(z.lese_log()) == 2     # dritter Lauf: nichts Neues


def test_lehre_mehr_als_drei_tage_voraus_bleibt_in_der_warteschlange(welt):
    z.ZUSTAND.write_text(json.dumps({"gestartet": "2026-12-25", "post": [{"titel": "KAUFEN: Gold", "text": "x", "ab": "2027-01-04T06:00:00+00:00"}]}))
    z.lauf(berlin("2026-12-29 03:00"))
    assert "KAUFEN: Gold" not in [t for t, _ in welt] and json.loads(z.ZUSTAND.read_text())["post"][0]["titel"] == "KAUFEN: Gold"
    z.lauf(berlin("2027-01-02 03:00"))
    assert ("KAUFEN: Gold", berlin("2027-01-04 07:00")) in welt


def test_warnung_wenn_offene_position_nicht_geprueft_werden_kann(welt, monkeypatch):
    z.lauf(berlin("2026-12-29 03:00"))

    def weg(*a):
        raise k.DatenFehler("keine Kurse")
    monkeypatch.setattr(k, "lade_krypto", weg)
    assert z.lauf(berlin("2026-12-30 08:00")) == 1
    assert z.lauf(berlin("2026-12-30 09:00")) == 1
    assert [t for t, _ in welt].count("NICHT GEPRÜFT: Bitcoin") == 1


@pytest.mark.parametrize("liegt_dort, antwort, sendungen", [
    (False, "ok", 1),                    # normal
    (True, "ok", 0),                     # Zustand konnte nach dem letzten Lauf nicht gespeichert werden: Nachricht liegt schon dort
    (False, "antwort_fehlt", 1),         # ntfy hat sie angenommen, nur die Antwort kam nicht an
    (False, "weg", 4),                   # wirklich keine Verbindung: vier Versuche, dann Fehler
])
def test_lehre_keine_nachricht_kommt_doppelt(monkeypatch, liegt_dort, antwort, sendungen):
    kanal, n = [{"event": "message", "title": "KAUFEN: Gold", "message": "Text"}] if liegt_dort else [], []

    class Antwort:
        status_code, raise_for_status = 200, lambda self: None
        text = property(lambda self: "\n".join(json.dumps(x) for x in kanal))

    def post(url, data, timeout):
        n.append(1)
        if antwort != "weg":
            p = json.loads(data)
            kanal.append({"event": "message", "title": p["title"], "message": p["message"]})
        if antwort != "ok":
            raise z.requests.Timeout("weg")
        return Antwort()
    monkeypatch.setenv("NTFY_CHANNEL", "test")
    monkeypatch.setattr(z.time, "sleep", lambda s: None)
    monkeypatch.setattr(z.requests, "get", lambda *a, **kw: Antwort())
    monkeypatch.setattr(z.requests, "post", post)
    jetzt = berlin("2026-12-29 03:00")
    if antwort == "weg":
        with pytest.raises(RuntimeError):
            z.sende("KAUFEN: Gold", "Text", jetzt, jetzt)
    else:
        z.sende("KAUFEN: Gold", "Text", jetzt, jetzt)
    assert len(n) == sendungen


# ---------- Journal-Datei ----------

def test_jedes_signal_steht_genau_einmal_im_journal(welt, markt):
    openpyxl = pytest.importorskip("openpyxl")
    z.lauf(berlin("2026-12-29 03:00"))
    tj.main(berlin("2026-12-29 03:05"))
    ws = openpyxl.load_workbook(tj.DATEI, data_only=True)["Signale"]
    zeilen = [[c.value for c in r] for r in ws.iter_rows(min_row=6)]
    assert sorted(r[3] for r in zeilen) == ["Bitcoin", "Ethereum"] and {r[5] for r in zeilen} == {"wartet auf Einstieg"} and {r[6] for r in zeilen} == {"offen"}


def test_gold_verhaeltnis_ohne_minutenkurse_ist_kein_fehler(monkeypatch):
    class Antwort:
        def json(self):
            return {"price": 3600.0}

    def leer(*a):
        raise k.DatenFehler("Sonntag")
    monkeypatch.setattr(k.requests, "get", lambda *a, **kw: Antwort())
    monkeypatch.setattr(k, "yahoo", leer)
    assert k.messe_gold_basis() is None


def test_wochenbericht_kommt_sonntags_und_nicht_nachts():
    n = z.wochenbericht({"gestartet": "2026-12-25"}, [], {}, berlin("2026-12-27 04:17"))
    assert n[2] == berlin("2026-12-27 07:00") and "Offen: nichts" in n[1]
    assert z.wochenbericht({"gestartet": "2026-12-25"}, [], {}, berlin("2026-12-28 04:17")) is None


def test_nachpruefung_findet_falsche_kurse(markt):
    def zeile():
        return {"zentrale": "us100", "timestamp": "2026-12-29 02:00:00", "symbol": "US100", "direction": "LONG", "entry": 100.0, "exit": 102.0, "grund": "Regel dreht",
                "entry_zeit": "2026-12-29T06:00:00+00:00", "exit_zeit": "2026-12-30T06:00:00+00:00", "entry_quelle": "Dukascopy", "exit_quelle": "Dukascopy",
                "ret_pct": 1.97, "abzug_pct": .03, "outcome": "win"}
    gut, falsch = zeile(), {**zeile(), "exit": 104.0, "ret_pct": 3.97}
    k.kurs_um = lambda key, t, toleranz=90, quelle=None: (100.05 if t.day == 29 else 102.0, t, quelle)
    tj.pruefe_nach([gut, falsch], berlin("2026-12-31 03:00"))
    assert gut["pruefung"]["text"] == "bestätigt" and falsch["pruefung"]["text"] == "Abweichung"
