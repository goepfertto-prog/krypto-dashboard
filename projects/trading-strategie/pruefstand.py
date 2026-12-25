"""Prüfstand: Pflicht-Prüfung für jede neue Strategie, bevor daraus Signale werden. Jede Prüfung steht für einen Fehler vom 25.12.2026.

    from pruefstand import pruefe, zeige
    zeige(pruefe(regel, kerzen, preise, kosten=.02, halten=8, versuche=50))

regel(kerzen)  -> Position je Kerze am Schluss (1 gekauft, 0 nichts, -1 leerverkauft), darf nur bis zu dieser Kerze schauen
kerzen         -> Tabelle o, h, l, c mit Datum
preise         -> Reihe mit demselben Datum: der echte Kurs, zu dem man NACH diesem Schluss handeln kann (z. B. 07:00 Uhr am nächsten Handelstag)
kosten         -> Kauf + Verkauf in %, halten -> Haltekosten in % pro Jahr, versuche -> wie viele Varianten insgesamt ausprobiert wurden
Selbsttest mit den aktiven Regeln: python pruefstand.py
"""
import numpy as np
import pandas as pd

ANTEIL_ZUKUNFT = 1 / 3      # von 752 Regeln, nach der ersten Hälfte ausgewählt, blieb in der zweiten Hälfte 33 bis 39 % des Vorteils


def sharpe(r, jahr):
    s = r.std()
    return float(r.mean() / s * jahr ** .5) if s > 0 else 0.0


def ertraege(pos, preise, kosten, halten):
    """Tagesertrag je Kerze in der gehandelten Ausführung. Fehlt ein Preis, läuft die Position weiter (nie den Tag weglassen)."""
    p = preise.ffill().bfill().values.astype(float)
    r = np.r_[p[1:] / p[:-1] - 1, 0]
    tage = np.r_[np.diff(preise.index.values) / np.timedelta64(1, "D"), 1]
    wechsel = np.abs(np.diff(np.r_[0, pos]))
    return pos * r - np.abs(pos) * halten / 100 * tage / 365 - wechsel * kosten / 200


def trades(pos, preise, kosten, halten):
    """Nettoergebnis je Trade in %."""
    p, t, T, i = preise.ffill().bfill().values.astype(float), preise.index, [], None
    for n, x in enumerate(np.r_[pos, 0]):
        if i is not None and x != pos[i]:
            j = min(n, len(p) - 1)
            T.append((pos[i] * (p[j] / p[i] - 1)) * 100 - kosten - halten * (t[j] - t[i]).days / 365)
            i = None
        if i is None and n < len(pos) and x:
            i = n
    return np.array(T)


def pruefe(regel, kerzen, preise, kosten, halten=0, versuche=1, zufall=2000, vorlauf=260, saat=7):
    abstand = pd.Series(kerzen.index).diff().median()
    if abstand > pd.Timedelta(days=2):
        raise ValueError(f"Das sind keine Tageskerzen (Abstand {abstand})")
    preise = preise.reindex(kerzen.index)
    voll = np.asarray(regel(kerzen), float)
    rng, n = np.random.default_rng(saat), len(kerzen)
    ab = min(vorlauf, n // 3)
    pos, pr = voll[ab:], preise.iloc[ab:]
    jahre = (pr.index[-1] - pr.index[0]).days / 365.25
    jahr = len(pr) / jahre
    r = ertraege(pos, pr, kosten, halten)
    T, s = trades(pos, pr, kosten, halten), sharpe(r, jahr)
    kurve = np.cumprod(1 + r)
    e = {"Trades": len(T), "Treffer %": round(100 * (T > 0).mean(), 1) if len(T) else None, "Schnitt je Trade %": round(T.mean(), 3) if len(T) else None,
         "pro Jahr %": round((kurve[-1] ** (1 / jahre) - 1) * 100, 1), "Sharpe": round(s, 2),
         "tiefster Rückgang %": round((kurve / np.maximum.accumulate(kurve) - 1).min() * 100, 1)}
    P = []

    def test(name, ok, wert):
        P.append((name, bool(ok), wert))
    # 1 Zukunft: gleiches Signal, wenn spätere Kerzen fehlen
    schnitte = rng.integers(ab, n, 40)
    falsch = sum(np.asarray(regel(kerzen.iloc[:q + 1]), float)[-1] != voll[q] for q in schnitte)
    test("Kein Blick in die Zukunft", falsch == 0, f"{falsch} von 40 Stichproben anders")
    # 2 Vorlauf: gleiches Signal mit nur 3 Jahren Historie (so rechnet das Live-Skript)
    q = max(0, n - 750)
    kurz = np.asarray(regel(kerzen.iloc[q:]), float)
    gleich = (kurz[vorlauf:] == voll[q + vorlauf:]).mean() if n - q > vorlauf else 1
    test("Reicht der Vorlauf?", gleich == 1, f"{gleich * 100:.1f} % gleiche Signale")
    # 3 Fehlende Ausführungskurse
    fehlt = pr.isna().mean()
    test("Ausführungskurse vorhanden", fehlt < .02, f"{fehlt * 100:.1f} % fehlen")
    # 4 Zufall: dieselben Haltezeiten, zufällig verschoben, dieselbe Ausführung und dieselben Kosten
    z = np.array([sharpe(ertraege(np.roll(pos, v), pr, kosten, halten), jahr) for v in rng.integers(20, len(pos) - 20, zufall)])
    p = (1 + (z >= s).sum()) / (1 + zufall)
    test("Besser als Zufall (p < 0,01)", p < .01, f"p = {p:.4f}, Zufall im Schnitt {z.mean():.2f}")
    # 5 Glückshürde bei vielen Versuchen
    huerde = (2 * np.log(max(versuche, 1))) ** .5 / jahre ** .5 + z.mean()
    test(f"Über der Glückshürde bei {versuche} Versuchen", s > huerde, f"Sharpe {s:.2f} gegen {huerde:.2f}")
    # 6 Beide Zeithälften
    h = len(r) // 2
    a, b = sharpe(r[:h], jahr), sharpe(r[h:], jahr)
    test("Beide Zeithälften im Plus", min(a, b) > 0, f"{a:.2f} und {b:.2f}")
    # 7 Doppelte Kosten, 8 ein Tag später
    d = sharpe(ertraege(pos, pr, 2 * kosten, halten), jahr)
    test("Hält doppelte Kosten aus", d > .5 * s > 0, f"Sharpe {d:.2f}")
    v = sharpe(ertraege(np.r_[0, pos[:-1]], pr, kosten, halten), jahr)
    test("Hält einen Tag Verspätung aus", v > .4 * s > 0, f"Sharpe {v:.2f}")
    # 9 Hängt alles an wenigen Trades?
    ohne = np.sort(T)[:-5].sum() if len(T) > 5 else -1
    test("Auch ohne die fünf besten Trades im Plus", ohne > 0, f"Summe {ohne:+.0f} %")
    e["Erwartung pro Jahr %"] = round(e["pro Jahr %"] * ANTEIL_ZUKUNFT, 1)
    harte = [x for x in P if not x[1] and not x[0].startswith(("Über der Glück", "Auch ohne", "Besser als"))]
    e["Urteil"] = ("DURCHGEFALLEN: " + ", ".join(x[0] for x in harte) if harte else "BESTANDEN" if all(x[1] for x in P) else
                   "SCHWACH, nur klein und auf Papier: " + ", ".join(x[0] for x in P if not x[1]))
    return e, P


def zeige(ergebnis, name=""):
    e, P = ergebnis
    print(f"\n=== {name}\n" + ", ".join(f"{k}: {v}" for k, v in e.items() if k != "Urteil"))
    for n, ok, w in P:
        print(f"  {'ok  ' if ok else 'NEIN'} {n}: {w}")
    print("  ->", e["Urteil"])


def _selbsttest():
    import kurse as k
    import signal_zentrale as z

    def tage(sym):
        d = k.yahoo_direkt(sym, "1999", "1d")
        return d.set_axis(pd.DatetimeIndex(d.index.tz_convert(k.NY if "-" not in sym else k.UTC).date)).iloc[:-1]

    def morgen(d):                            # hier: Eröffnung des nächsten Tages
        return d.o.shift(-1)
    for sym in ("QQQ", "SPY"):
        d = tage(sym)["2000":]
        zeige(pruefe(lambda x: z.pos_ruecksetzer(x.o, x.h, x.l, x.c)[0], d, morgen(d), .012, 8, versuche=982), f"Index-Rücksetzer {sym} seit 2000")
    g, m = tage("GLD"), tage("GDX")
    g = g[g.index >= m.index[0]]
    zeige(pruefe(lambda x: z.pos_goldminen(g.ac.reindex(x.index), m.ac.reindex(x.index)).reindex(x.index).fillna(0).values, g, morgen(g), .02, 8, versuche=982), "Gold-Minen seit 2006")
    b = tage("BTC-USD")
    zeige(pruefe(lambda x: z.pos_krypto(x.c, x.c), b, morgen(b), .56, 0, versuche=982), "Krypto-Trend Bitcoin seit 2014")


if __name__ == "__main__":
    _selbsttest()
