# Projekt: Aufräumen Projektordner (Stand 17.12.2026 – UMGESETZT)

Umgesetzt mit `umsetzen.py`, Protokoll: `_archiv/2026-12-17/AUFRAEUM_LOG.txt`. Zusätzlich archiviert:
Doppel-Zip in `projects/krypto-analyse/` und alter Ordner `logs/` (Engine-Sperrdateien).
Pfade angepasst: Backtest-Skripte und Test nutzen jetzt `projects/trading-strategie/strategie-analyse/`. 26 Tests grün.

Grundsatz: Nichts wird endgültig gelöscht. Alles Überflüssige wandert nach `_archiv/2026-12-17/`
(lokal, nicht auf GitHub). Auf GitHub verschwindet es nur aus dem aktuellen Stand, die Git-Historie bleibt.

## Bleibt unverändert (wird aktiv benutzt)
| Was | Warum |
|---|---|
| `index.html`, `forex.html`, `crypto_dashboard_v2.html` (Hauptordner) | Live-Seite auf GitHub Pages |
| `signal_generator.py`, `test_signal_generator.py` | Cloud-Scanner (Workflow) |
| `projects/engine/core_engine/` | Engine, die der Scanner nutzt |
| `projects/trading-strategie/`, `strategyanalyst/backtest_real.py` | Backtests + Paper-Auswertung |
| `.github/workflows/trading-signale.yml` | Cloud-Lauf |
| `projects/dashboard/`, `projects/depot-daten/`, `projects/Shopping App/`, `projects/Mein Gehirn/`, `projects/gta6_analysis/`, `projects/buffettfund/` | eigene Projekte |
| `CLAUDE.md`, `.claude/`, `.env`, `.gitignore`, `LICENSE.md`, `OmniRoute starten.bat` | Einstellungen / OmniRoute-Start |

## A) Ins Archiv: Wegwerf-Dateien (ca. 30 Dateien, Hauptordner)
`analyze_html.py, bisect_js.py, check_*.py/js (9), debug_*.py/js (4), explore_data.py, fix_world_chart.py,
get_ip.py, reextract_js.py, search_html.py, test_patterns.py, extreme_backtest.py, verify_dashboard.js,
api_response.json (670 KB), rendered_dom.html, rendered_dom2.html, edge_err.txt, refresh_check.json,
signal_log.jsonl (leer), TRADING_SIGNALS_DEZ_2026.json (4 MB, Kopie), dashboard_server.py (Kopie, das echte liegt in projects/dashboard),
alle *.log im Hauptordner (ca. 2 MB), node_modules/ (18 MB, nur für verify_dashboard.js)`

## B) Ins Archiv: Test-/Debug-Skripte Dashboard (ca. 30 Dateien)
`projects/dashboard/html_and_server/`: `debug_*.py (8), test_*.py außerhalb tests/ (19), final_validation.py, a_check.json`
(der echte Test `tests/test_dashboard.py` bleibt)

## C) Ins Archiv: doppelte / alte Ordner
| Ordner | Grund |
|---|---|
| `engine/` | ältere Kopie von `projects/engine/core_engine/` |
| `legacy/` und `projects/engine/legacy/` | alte Engine, nicht mehr benutzt |
| `buffettfund/` | ältere Kopie von `projects/buffettfund/` |
| `shared/` (21 MB) | Kopien von Docs, Skripten, Daten |
| `scripts/` | Startskripte der alten Engine |
| `unrelated/` | fremde Seite (❤️), hat mit dem Projekt nichts zu tun |
| `docs/` | alte Doku der alten Engine (Stand 02.–07.12.) |
| `continuous_scanner.py`, `start_signal_scanner.bat`, `register_task.ps1`, `PROJECT_STATE.md`, `MORGEN.md`, `Dashboard_Links.txt` | lokaler Scanner/alte Notizen, ersetzt durch Cloud |
| `projects/trading-strategy/` | veraltete Notiz (Doppel zu `trading-strategie`) |
| `projects/engine/core_engine/signal_log.backup_20261217.jsonl` | Sicherung von heute, nicht mehr nötig |

## D) Thematisch zusammenlegen
| Von | Nach |
|---|---|
| `Coin Analyse/` (Analysen, Checklisten .docx, Zip) | `projects/krypto-analyse/` (ohne Doppel-Zip, ohne alte Skripte) |
| `strategyanalyst/` | `projects/trading-strategie/strategie-analyse/` (Pfad in 2 Backtest-Skripten anpassen) |
| `register_aktien_update_task.ps1` | `projects/depot-daten/` |
| `config.env`, `requirements.txt` | Archiv (nur noch von altem Workflow benutzt) |

## E) Kaputter Workflow
`.github/workflows/crypto-dashboard.yml` schlägt seit Tagen alle 4 Stunden fehl (`No module named 'engine'`)
und exportiert nur alte Signale -> entfernen.

## Nachher im Hauptordner
`.github/ .claude/ projects/ _archiv/ index.html forex.html crypto_dashboard_v2.html signal_generator.py
test_signal_generator.py CLAUDE.md LICENSE.md OmniRoute starten.bat .env .gitignore`

## Ablauf bei Freigabe
1. Archiv anlegen, `_archiv/` in `.gitignore`.
2. A–D verschieben, Pfade anpassen, alle Tests laufen lassen.
3. Cloud-Scanner einmal manuell starten (muss grün sein), GitHub-Pages-Seite prüfen.
4. Auf GitHub `master` übertragen (nur Löschungen/Verschiebungen, geprüft).
