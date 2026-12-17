# Dashboard-Server Dokumentation

## Übersicht
HTTP-Server (`dashboard_server.py`) auf Port **8765** serviert das Aktien- und Krypto-Dashboard sowie API-Endpunkte für Depot-Daten, Live-Kurse und Signal-Performance.

## URLs

| Route | Beschreibung |
|---|---|
| `http://localhost:8765/` | Unified Dashboard (Krypto) — `unified_dashboard.html` |
| `http://localhost:8765/aktien_dashboard.html` | **Aktien-Dashboard** (Depot-Übersicht, Empfehlungen, Weltmarkt, Player, Value, KPI, Live) |
| `http://localhost:8765/api/aktien` | **Vollständige Depot-Daten** (Positions, KPI, Top, Broker, Sector, Advice, Value, World, Players, Fundamentals, News, Ratings) |
| `http://localhost:8765/api/live` | **Live-Kurse** (Yahoo-Cache, alle 60 s aktualisiert vom Dashboard) |
| `http://localhost:8765/api/refresh` | `GET`: synchrone Wochen-Aktualisierung; `POST`: asynchrone Wochen-Aktualisierung |
| `http://localhost:8765/api/performance` | Signal-Performance (aus `signal_log.jsonl`) |
| `http://localhost:8765/api/signals` | Aktuelle Signale |

## Datenquelle
Depot-Daten liegen in `projects/depot-daten/daten/*.json`:
- `positions.json` → Positionen für Dashboard (Depot, Name, Sektor, Region, Stück, `value_eur`, `weight`, `chg_week`, `gain_pct`)
- `kpi.json` → Kennzahlen (Gesamtwert, Wochenänderung, Halbleiter-Anteil, Top-5-Anteil, größte Position)
- `advice.json` → Empfehlungen je Position (Kaufen/Halten/Verkaufen/Teilverkauf, Konsens, Upside, Plan)
- `value.json`, `value_excluded.json` → Unterbewertete Aktien
- `players*.json`, `manual.json` → Große Player (13F, Insider, Politiker, Übernahmen)
- `top.json`, `brokers.json`, `sectors.json` → Top-Werte, Depot-Aufteilung, Sektoren
- `world.json`, `sector_top5.json`, `gics_map.json` → MSCI ACWI Vergleich, Top-5 je Sektor

## Server starten
```cmd
cd C:\Users\goepf\Desktop\Omniroute-Test\projects\dashboard\html_and_server
python -X utf8 -I dashboard_server.py
```
Oder: Doppelklick auf `OmniRoute starten.bat` im Projekt-Root.

## Aktien-Dashboard Features
- **8 Tabs**: Übersicht/Top · Portfolio · Empfehlungen · Weltmarkt/Megatrends · Große Player · Unterbewertete Aktien · Kennzahlen · Live
- **Auto-Update**: `/api/live` alle 60 s, Voll-Reload `/api/aktien` alle 15 min
- **Manueller Refresh**: Button „🔄 Depot-Daten neu laden“ → `POST /api/refresh` (triggert `skripte/update.py` + `export.py`)

## Wöchentlicher Depot-Update (Montags 08:00 via Task Scheduler)
```cmd
cd C:\Users\goepf\Desktop\Omniroute-Test\projects\depot-daten
python -X utf8 -I skripte\update.py daten\holdings.json trader-skill daten\data_neu.json daten\data.json
python -X utf8 -I skripte\export.py daten\data_neu.json daten_neu
```
Voraussetzung: einmalig `git clone --depth 1 https://github.com/Jakeschincariol/trader-skill.git` im `depot-daten`-Ordner.

## NTFY-Benachrichtigungen
Kanal: `omniroute-signals-7bbb5583` (in `~/.claude/settings.json` konfiguriert)
- Signale vom Continuous Scanner (`continuous_scanner.py`, alle 30 min)
- Abonnement: https://ntfy.sh/omniroute-signals-7bbb5583

## Continuous Scanner starten
```cmd
cd C:\Users\goepf\Desktop\Omniroute-Test
python -X utf8 -I continuous_scanner.py
```
Läuft dauerhaft, scannt CRYPTO/STOCK/FOREX/COMMODITY alle 30 Min, sendet Top-Signale via NTFY.

## Troubleshooting
- **404 auf `/aktien_dashboard.html`**: Route fehlt in `dashboard_server.py` (wurde in Commit `62e6d05` gefixt)
- **Keine NTFY-Nachrichten**: Prüfen ob `continuous_scanner.py` läuft (Taskmanager → python.exe) und ob `signal_log.jsonl` neue Einträge hat
- **Depot-Daten veraltet**: `POST /api/refresh` oder manuell `skripte/update.py` + `export.py` ausführen