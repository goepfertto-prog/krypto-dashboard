# Annahmen-Prüfung vom 25.12.2026

Neu geschriebener Code, unabhängig vom Signal-Skript. Ergebnisse stehen in `../CLAUDE.md` (Abschnitt 12 und 13) und im Artefakt „Trading-Prüfung Dezember 2026“.
Läuft nicht von selbst und wird von der Cloud nicht benutzt. Gedacht als Vorlage für die nächste Prüfung.

**Daten (nicht im Repo):** HistData-Minutenkurse `nsxusd`, `spxusd`, `xauusd` (Rohzeit = New Yorker Ortszeit, seit 2019 in den Wochen zwischen US- und EU-Zeitumstellung eine Stunde zu früh), Binance-Archiv 5 Minuten und Tage, Yahoo-Tageskerzen. Die Pfade stehen oben in `daten.py` und `echt.py`.

| Datei | Prüft |
|---|---|
| `m1.py`, `a1_zeit.py`, `a1b.py`, `daten.py` | Rohdaten laden, Uhrzeit und Zeitumstellung |
| `a2_quelle.py` | Minutenkurse gegen ETF-Tageskerzen |
| `regeln.py`, `echt.py` | Regeln und Handel um 07:00 Uhr mit echten Kursen, Haltekosten, Stops |
| `b1_*.py` | Einzelne Regeln: Uhrzeiten, Verzug, Kosten, Notstops |
| `b2_zukunft.py` | Schaut eine Regel in die Zukunft? |
| `c7_stops.py` | Notstop mit und ohne Sperre |
| `e1_*.py`, `e1b_misch.py` | Zufallstest in der gehandelten Ausführung |
| `e3_haelfte.py` | Wie viel vom Vorteil bleibt nach der Auswahl? |
| `e5_nachbarn.py`, `e7_krisen.py`, `f1_konto.py` | Andere Einstellungen, Krisen, Kontogröße |
| `misch.py`, `final3.py`, `kr_lauf.py` | Mischung und Endzahlen |
| `nachspielen.py` | Spielt das echte `signal_zentrale.py` Tag für Tag mit alten Kursen nach und vergleicht jeden Trade. **Nach jeder Änderung am Signal-Skript wiederholen.** |
