# Depot-Daten (Export aus dem Depot-Dashboard)

Stand der Daten: **07.12.2026** (Wochen-Update). Stückzahlen laut Auszügen vom 20.10./09.11.2026 und Tobias' Angaben vom 10.11.2026.
Online-Dashboard: https://claude.ai/artifact/3ke7H9BgMFXhoGi5CnHQvo (dort wird jeden Montag aktualisiert – dieser Ordner ist eine Kopie, er aktualisiert sich nicht von selbst).

Sprache für Antworten: Deutsch, „du“, wenig Fachbegriffe. Keine Anlageberatung, keine Orders. Zahlen nie erfinden – nur aus diesen Dateien oder einer genannten Quelle.

## Ordner

| Pfad | Inhalt |
|---|---|
| `daten/holdings.json` | **Grundlage**: `positions` = 151 Positionen in 9 Depots (`broker` = Depot, `name`, `qty` = Stück, `cost_eur` = Kaufwert, `value_eur_20oct` = Ausgangswert, `yahoo` = Ticker, `base_date` = Datum des Ausgangswerts, wenn nicht 20.10.2026) |
| `daten/data.json` | Gesamtstand nach Kursupdate (Positionen mit Wert, Kurs, Wochenveränderung, News, Kennzahlen) – Eingabe für die nächste Woche |
| `daten/positions.json` | Positionen fürs Dashboard (Depot, Name, Sektor, Region, Stück, `value_eur`, `weight` = Anteil 0–1, `chg_week`, `gain_pct`) |
| `daten/kpi.json` | Kennzahlen oben im Dashboard (Gesamtwert, Veränderung zur Vorwoche, Halbleiter-Anteil, Top-5-Anteil, größte Position) |
| `daten/top.json`, `brokers.json`, `sectors.json` | Größte Werte, Werte je Depot, Sektoraufteilung |
| `daten/advice.json` | Empfehlung je Position (Kaufen/Halten/Verkaufen/Teilverkauf, Analystenkonsens, Potenzial `upside` 0–1, `plan`, `plan_eur`, `new` = geplanter Neukauf) |
| `daten/value.json`, `value_excluded.json` | Rubrik „Unterbewertete Aktien“ (Kandidaten mit KGV/Potenzial) und ausgeschlossene Treffer mit Grund |
| `daten/players*.json`, `manual.json` | Rubrik „Große Player“: Star-Investoren (13F), Politiker, Insider, Übernahmen |
| `daten/fundamentals.json`, `news.json`, `ratings.json` | Quartalszahlen (SEC), News der Woche, Bewertungsverteilung |
| `daten/world.json`, `sector_top5.json`, `gics_map.json` | Feste Vergleichswerte: Weltmarkt (MSCI ACWI) je Sektor, Top-5 je Sektor, Sektor-Zuordnung je Position |
| `csv/` | Die wichtigsten Tabellen als CSV (Trennzeichen `;`, UTF-8) – lassen sich direkt in Excel öffnen |
| `skripte/` | Skripte für das Wochen-Update (siehe unten) |

Prozentfelder sind Anteile (0,108 = 10,8 %). Werte in Euro, US-Kurse/Kursziele in US-$.

## Umschicht-Plan (Stand 21.11.2026, gilt bis Tobias etwas anderes sagt)
- NVIDIA: Teilverkauf auf ca. 6 % des Depots (aktuell 10,8 %); müsste NVIDIA veröffentlichte Zahlen korrigieren → ganz verkaufen.
- Verkaufen: Amundi MSCI World IT, VanEck Gaming, Mini-ETFs, Adobe, PayPal, T. Rowe Price, Nike, BVB, Deutsche Konsum REIT, ChowChow, Wirecard, XRP, Kleinstpositionen < 100 € (außer Bitcoin, PE-Fonds, Gold, Silber, Kupfer).
- Kaufen: Xtrackers MSCI World Health Care (IE00BM67HK77), JPMorgan, Alphabet (nach der Zinsentscheidung).
- Halbleiter nie „Kaufen“, solange IT > 40 % (aktuell 47,4 %; Weltmarkt 33 %).

## Kurse selbst aktualisieren (Windows)
Voraussetzung: Python 3 und Git. Im Ordner `depot-daten` einmalig:
```
git clone --depth 1 https://github.com/Jakeschincariol/trader-skill.git
```
Dann (rechnet Werte = Ausgangswert × Kursveränderung seit `base_date`, Kurse von Yahoo, Zahlen von der SEC):
```
python -X utf8 -I skripte\update.py daten\holdings.json trader-skill daten\data_neu.json daten\data.json
python -X utf8 -I skripte\export.py daten\data_neu.json daten_neu
```
`-X utf8` ist unter Windows nötig, sonst scheitern Umlaute. Die Skripte rufen nur Yahoo Finance, SEC, House Clerk ab und schreiben nur lokale Dateien.
Große-Player-Skripte (`skripte/players/`): `sum13f.py`, `cons13f.py` (13F), `sumptr.py` (Kongress), `form4.py` (Insider), `build_players.py` – Ablauf wie im Wochen-Update (13F-Dateien zuerst mit `trader-skill/trader-copycat/edgar13f.py diff <CIK> --combine --json` holen).
`skripte/value_rules.json` = Filterregeln der Rubrik „Unterbewertete Aktien“ (für `trader-skill/trader-screener/screen.py`).

Hinweis: Das Online-Dashboard bekommt Änderungen aus diesem Ordner **nicht** automatisch. Nach Käufen/Verkäufen neue Depot-Auszüge an Claude im Chat schicken.
