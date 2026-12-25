import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

import signal_zentrale as z


def kerzen(schluss, ab="2024-01-01"):
    c = np.asarray(schluss, float)
    return pd.DataFrame({"o": c, "h": c * 1.01, "l": c * .99, "c": c, "ac": c}, index=pd.date_range(ab, periods=len(c)))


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
    assert z.pos_krypto(auf, auf)[150] == 0        # vor Tag 200 nie investiert


def test_goldminen():
    g = kerzen([100] * 80).ac
    m = kerzen(list(np.linspace(20, 30, 80))).ac
    assert z.pos_goldminen(g, m).iloc[-1] == 1
    assert z.pos_goldminen(g, m[::-1].set_axis(m.index)).iloc[-1] == 0


def test_tagestrend_nichts_ueber_nacht():
    P = np.full((16, 14), 100.0)
    P[:15] += np.linspace(0, .2, 14)               # ruhige Tage: Zone bis 0,2 %
    P[15] = 100 + np.linspace(0, 3, 14)            # Trendtag
    T = z.tagestrend(P, kosten=0)
    d, rein, raus, richtung, ein, aus, g = [t for t in T if t[0] == 15][0]
    assert richtung == 1 and raus == 13 and g > 0


def test_kauf_verkauf_und_notstop():
    jetzt = datetime(2026, 1, 5, 2, 0, tzinfo=timezone.utc)
    zst, rows, m = {}, [], z.MAERKTE["btc"]
    nie = lambda ab: float("inf")
    assert z.schritt("btc", m, 1, "2026-01-04", 100.0, nie, zst, rows, jetzt)[0].startswith("KAUFEN")
    assert rows[0]["stop_loss"] == 80.0 and rows[0]["outcome"] == "pending"
    assert z.schritt("btc", m, 1, "2026-01-05", 105.0, nie, zst, rows, jetzt) is None   # kein zweites Signal
    assert z.schritt("btc", m, 0, "2026-01-06", 110.0, nie, zst, rows, jetzt)[0].startswith("VERKAUFEN")
    assert rows[0]["outcome"] == "win" and rows[0]["ret_pct"] == pytest.approx(10 - m["kosten"], abs=.01)
    # Notstop: danach Sperre, bis die Regel einmal auf 0 war
    z.schritt("btc", m, 1, "2026-01-07", 100.0, nie, zst, rows, jetzt)
    assert "Notstop" in z.schritt("btc", m, 1, "2026-01-08", 85.0, lambda ab: 79.0, zst, rows, jetzt)[1]
    assert rows[1]["exit"] == 80.0 and rows[1]["outcome"] == "loss"
    assert z.schritt("btc", m, 1, "2026-01-09", 90.0, nie, zst, rows, jetzt) is None
    z.schritt("btc", m, 0, "2026-01-10", 90.0, nie, zst, rows, jetzt)
    assert z.schritt("btc", m, 1, "2026-01-11", 95.0, nie, zst, rows, jetzt)[0].startswith("KAUFEN")


def test_nachts_erst_um_sieben():
    assert z.zustellung(datetime(2026, 1, 5, 12, 0, tzinfo=timezone.utc)) is None
    for stunde, tag in ((1, 5), (22, 6)):          # 02:00 und 23:00 deutscher Zeit
        w = datetime.fromtimestamp(z.zustellung(datetime(2026, 1, 5, stunde, 0, tzinfo=timezone.utc)), z.BERLIN)
        assert (w.day, w.hour, w.minute) == (tag, 7, 0)


def test_sendefehler_wird_nachgeholt(tmp_path, monkeypatch):
    auf = kerzen(np.linspace(100, 300, 400), "2024-12-01")
    monkeypatch.setattr(z, "LOG", tmp_path / "log.jsonl")
    monkeypatch.setattr(z, "ZUSTAND", tmp_path / "z.json")
    monkeypatch.setattr(z, "lade_krypto", lambda c, j=None: auf)
    monkeypatch.setattr(z, "lade_us", lambda s, j=None: auf)
    monkeypatch.setattr(z, "lade_qqq_marken", lambda j=None: pd.DataFrame(np.full((20, 14), 100.0), index=auf.index[-20:]))
    jetzt = datetime(2026, 1, 5, 12, 0, tzinfo=timezone.utc)
    gesendet = []

    def kaputt(*a, **k):
        raise RuntimeError("ntfy weg")
    monkeypatch.setattr(z, "sende", kaputt)
    assert z.lauf(jetzt) == 1
    monkeypatch.setattr(z, "sende", lambda t, x, j, **k: gesendet.append(t))
    assert z.lauf(jetzt) == 0
    assert sum(t.startswith("KAUFEN") for t in gesendet) == 2 and gesendet[0].startswith("Neue Signal-Regeln")
    assert z.lauf(jetzt) == 0 and len(gesendet) == 3    # dritter Lauf sendet nichts mehr
    assert len([json.loads(x) for x in z.LOG.read_text().splitlines()]) == 2
