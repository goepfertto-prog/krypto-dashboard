# Projekt: Trading-Strategie (Bestandsaufnahme Dez 2026)

Ziel: eine Strategie mit nachweislich positivem Erwartungswert und verlässlichen Einstiegssignalen.
Ehrlich vorweg: "maximal profitabel" und "sichere Signale" gibt es nicht. Machbar ist: nur handeln, was ein sauberer Backtest belegt.

## 1. Was existiert (Dateien)

| Bereich | Wo | Funktion | Im Einsatz? |
|---|---|---|---|
| Signal-Generator | `signal_generator.py` (Root) | 4 Strategien (Breakout, Earnings-Momentum, BOS/SMC, Pairs), schreibt `signal_log.jsonl`, sendet NTFY | Zuletzt 16.12. 20:49, aktuell KEIN Python-Prozess aktiv |
| Dauer-Scanner | `continuous_scanner.py` (Root) | ruft Generator alle 30 Min auf | gestoppt (letzter Lauf 16.12.) |
| Engine (Paket) | `engine/` und Kopie `projects/engine/core_engine/` | Scanner, Muster, Konsens-Voting, Tracker, Backtest-Evaluator, Telegram/NTFY | Teilweise; Doppelkopie |
| Alte Engine | `legacy/`, `projects/engine/legacy/` | Vorgänger (super_trader_engine, backtest_engine) | Nein, veraltet |
| Krypto-Analyse | `Coin Analyse/` | 40 Altcoin-/8 Memecoin-Reports, Signal-Export CSV/JSON | Einmalig, Stand 7.12. |
| Strategie-Analyse | `strategyanalyst/` | Ranking + echter Backtest (`backtest_real.py`, `backtest_results.json`) | Ja, einzige belastbare Messung |
| Dashboards | `projects/dashboard/html_and_server/` | Aktien-, Krypto-, Forex-, Ausgaben-Dashboard, Server Port 8765 | Server derzeit aus |
| Depot-Daten | `projects/depot-daten/` | Holdings, 13F-Konsens, Politiker/Insider-Trades, KGV/Kursziele | Daten ja, Handelslogik nein |
| Trader-Skills | `projects/depot-daten/trader-skill/` | Alerts, Analyst, Broker-Ticket, Budget, Copycat, News, Pelosi, Rebalance, Risk, Screener, Tax | Quellcode + Tests; als Skills teils in ~/.claude/skills installiert |
| BUFFETTFUND | `buffettfund/`, `projects/buffettfund/` | 7 "Investor"-Agenten + DCF + Paper-Ledger | Nur Demo (1 Snapshot) |

## 2. Plugins / Skills (Claude)
- Installiert unter `~/.claude/skills`: trader-alerts, -analyst, -broker, -budget, -entry, -exit, -news, -pelosi, -risk, -scanner, -timemachine.
- Plugin `trader-skill-deutsch` (deutsche Fassung + Filter, Ausgleich, Kopie, Steuer).
- Weitere Finanz-Plugins (equity-research, financial-analysis, bigdata, investment-banking …): Recherche, kein Signalgeber.
- MCP "TEXT TO QUANT": Backtests in Klartext inkl. Overfit-Check – bisher ungenutzt, bester Kandidat für saubere Validierung.
- Skill `bos-setup-scanner` ist gelistet, Ordner fehlt lokal.

## 3. Belegte Messwerte (`strategyanalyst/backtest_results.json`, 11.12.)
| Strategie | Trades | Trefferquote | Profit-Faktor | Erwartung (R) |
|---|---|---|---|---|
| Aktien Earnings (alt) | 89 | 58 % | 1,42 | +0,185 (einzig solide) |
| Pairs Gold/Silber, WTI/Brent (z-Score) | 42 | 26 % | 1,72 | +0,107 |
| Krypto Breakout + Engulfing | 66 | 70 % | 1,01 | ~0 |
| Krypto Breakout (alt) | 232 | 67 % | 0,86 | negativ |
| Forex BOS/SMC | 251–308 | 35–37 % | 0,79–0,90 | negativ |
| Earnings "neu" (PEAD-Trend) | 60 | 43 % | 0,87 | negativ |

## 4. Gefundene Probleme
1. Im Live-Log haben 44 von 72 Signalen einen NEGATIVEN Stop (z. B. Entry 1850, Stop -3621) → Pairs-Stop-Logik fehlerhaft.
2. Signal-Log: 192 offene Pairs-SHORTs, 96 offene BOS-LONGs, nie ausgewertet; Doppelte Einträge.
3. Live-Auswertung bisher: 14 Verluste / 8 Gewinne (alle SHORT) = 36 % Trefferquote, zu wenig Daten.
4. "Confidence" (0,65–0,78) ist ein fester Wert pro Strategie, keine gemessene Wahrscheinlichkeit.
5. Forex-BOS (Rang 3 im Ranking) hat im Backtest negativen Erwartungswert.
6. Mehrfach-Kopien von Engine/Logs → unklar, welche gilt.

## 5. Empfohlene nächste Schritte
1. Nur 2 Strategien weiterverfolgen: Aktien-Earnings (alt) und Rohstoff-Pairs. Forex-BOS und Krypto-Breakout pausieren.
2. Negativen-Stop-Bug fixen, Signal nur senden wenn Stop > 0 und R:R plausibel.
3. Walk-forward-Backtest (Trainings-/Testzeitraum getrennt) über mind. 5 Jahre, mit Kosten; bestehen nur bei Profit-Faktor > 1,3 und > 100 Trades.
4. Danach 3 Monate Paper-Trading mit dem Signal-Log, erst dann echtes Geld, kleines Risiko (max. 1 % pro Trade).
5. Eine Engine-Kopie behalten, Rest archivieren.

## 6. Ergebnis Schritt 1 (17.12.2026)
- Stop-Bug behoben in `signal_generator.py` (Pairs: Stop/Target jetzt aus Spread berechnet, negativer Stop -> kein Signal; unsinniger SMA-Fallback abgeschaltet). Test ergänzt.
- 10-Jahres-Test mit getrenntem Testzeitraum (`backtest_walkforward.py`, Ergebnis `backtest_walkforward.json`):

| Strategie | Zeitraum | Trades | Trefferquote | Profit-Faktor | Erwartung (R) |
|---|---|---|---|---|---|
| Aktien Earnings (12 Aktien) | Einstellung | 615 | 59 % | 1,52 | +0,21 |
| | ungesehener Test | 389 | 56 % | 1,61 | +0,25 |
| Rohstoff-Pairs | Einstellung | 107 | 42 % | 2,11 | +0,22 |
| | ungesehener Test | 76 | 66 % | 6,61 | +0,59 |

- Aktien-Earnings hält im Testzeitraum stand (stabil, >300 Trades) -> Kandidat Nr. 1.
- Pairs: Testwert 6,6 ist zu gut, um ihn zu glauben (nur 76 Trades, R-Berechnung über kleine Spread-Streuung). Erst mit Geld-Rechnung prüfen.
- Hinweis: Auswahl der 12 Aktien erfolgte aus heutiger Sicht (Überlebens-Verzerrung).

## 7. Ergebnis Schritt 2 (17.12.2026): breitere Aktienliste + Prozent-Rechnung
- Aktien jetzt 45 statt 12 (inkl. schwacher Werte wie INTC, PFE, BA, T; WBA nicht mehr abrufbar).
- Aktien-Earnings: ungesehener Test 1260 Trades, Trefferquote 57,5 %, Profit-Faktor 1,93, im Schnitt +1,5 % pro Trade nach Kosten, schlechtester Trade -20 %. Stabil und sogar besser als im Einstellungs-Zeitraum.
- Pairs: im Schnitt +4,6 % pro Trade (Test), aber nur 76 Trades. Verdacht: Roll-Sprünge der Dauer-Futures (=F) täuschen Spread-Ausreißer vor, zudem keine Finanzierungs-/Leihkosten. Nicht handelbar, bis mit echten ETFs (GLD/SLV, USO/BNO) nachgeprüft.
- Weiter bestehende Verzerrung: nur Firmen, die heute noch existieren. Nächster Schritt: Paper-Trading.

## 8. Ergebnis Schritt 3 (17.12.2026): einfache Trend-Strategie je Wunsch-Klasse
Regel (einmal festgelegt, nichts optimiert): Ausbruch über 55-Tage-Hoch/-Tief, nur in Richtung 200-Tage-Linie, Stop 2xATR, Ziel 4xATR, tägliche Kerzen, 10 Jahre (`backtest_trend.py`, `backtest_trend.json`).

| Klasse | Zeitraum | Trades | Trefferquote | Profit-Faktor | Ø pro Trade |
|---|---|---|---|---|---|
| Währungspaare (7) | Test | 107 | 30 % | 0,60 | -0,46 % |
| Gold | Test | 23 | 52 % | 1,99 | +1,24 % |
| Silber | Test | 28 | 46 % | 2,28 | +1,96 % |
| Krypto (7) | Einstellung / Test | 290 / 198 | 45 % / 46 % | 1,52 / 1,49 | +2,5 % / +1,6 % |

- Krypto: stabil in beiden Zeiträumen -> brauchbarer Kandidat (Verzerrung: nur heute noch existierende Coins, starke Bullenmärkte im Zeitraum).
- Gold/Silber: positiv, aber nur 23/28 Testtrades -> zu wenig für ein Urteil.
- Währungspaare: auch diese Trend-Regel verliert im Test -> weiter keine Strategie.

## 9. Scanner umgebaut (17.12.2026)
`signal_generator.py` scannt jetzt nur noch belegte Regeln:
- Aktien: Earnings-Momentum (unverändert)
- Krypto: Trend 55/200 auf Tageskerzen (statt 1h-Breakout)
- Gold (XAUUSD) und Silber (XAGUSD): Trend 55/200 einzeln
- Pairs Gold/Silber und WTI/Brent: je Paar nur noch EIN Signal (vorher pro Symbol wiederholt -> 192 doppelte Einträge)
- Abgeschaltet: Forex-BOS, Krypto-1h-Breakout, Muster-Consensus-Fallback, Rohstoff-SMA-Fallback, künstliche +5 % Konfidenz.
Paper-Trading-Log = `projects/engine/core_engine/signal_log.jsonl` (jedes gesendete Signal, Ergebnis via backtest_evaluator).
Probelauf ohne Senden: Daten laden korrekt (Krypto 300, Rohstoffe 504 Tageskerzen); aktuell 0 Signale, da kein Ausbruch vorliegt.

## 10. Tägliche Paper-Auswertung (17.12.2026)
- `paper_auswertung.py`: prüft offene Signale ab Neustart (17.12. 09:31) gegen Tageskerzen -> win / loss / timeout (60 Tage). Statistik je Strategie in `paper_stats.json`.
- Windows-Aufgabe "Trading Paper-Auswertung", täglich 22:30, startet `paper_auswertung.bat` (Protokoll: `paper_auswertung.log`).
- Ältere Einträge (altes System, u. a. negative Stops) werden nicht gezählt. Sicherung des Logs: `projects/engine/core_engine/signal_log.backup_20261217.jsonl`.

## 11. Cloud-Lauf über GitHub Actions (vorbereitet 17.12.2026, noch nicht aktiv)
- Workflow `.github/workflows/trading-signale.yml`: täglich 08:00 und 22:30 MEZ Scan + Paper-Auswertung, speichert Signal-Log und `paper_stats.json` zurück ins Repo. Manuell startbar ("Run workflow").
- NTFY-Kanal kommt aus dem GitHub-Secret `NTFY_CHANNEL` (Umgebungsvariable hat Vorrang vor ~/.claude/settings.json).
- Krypto: Binance sperrt US-Server -> automatischer Wechsel auf Yahoo-Tageskerzen. Yahoo-Kürzel per Preisabgleich geprüft; ARB, UNI, PEPE, SUI, APT, GRT, GMX auf Yahoo-IDs umgestellt; MATIC, MKR, LIDO ohne passenden Yahoo-Kurs -> werden in der Cloud ausgelassen.
- Abhängigkeiten: `requirements-cloud.txt`.
- Aktivierung: Secret anlegen, Branch `nachtschicht` in `master` übernehmen und pushen (Zeitpläne laufen nur auf master).

## 12. Neue Signal-Regeln (25.12.2026), ersetzt Abschnitt 9
Großer Test (982 Regel-Markt-Kombinationen, 2000 bis 2026, mit Kosten, Zufallsvergleich, beide Zeithälften). Ergebnis und Grafiken: Artefakt „Trading-Prüfung Dezember 2026“.
`signal_generator.py` wird in der Cloud NICHT mehr aufgerufen. Grund: Earnings-Momentum beruhte auf 914 unmöglichen Trades, Paare verlieren mit echten Kursen,
echte Quartalszahlen (34.505 Meldungen, SEC) bringen seit 2015 keinen Vorteil mehr. Zurück geht es, indem der Workflow wieder `python signal_generator.py` startet.

Aktiv ist `signal_zentrale.py`:

| Strategie | Regel | Test mit Kosten | Größe (Positionswert) | Notstop |
|---|---|---|---|---|
| Krypto-Trend (BTC, ETH) | EMA 20 > EMA 50 und Bitcoin > 200-Tage-Linie | 2018-11/2026: Sharpe 1,03 (ab 2022: 0,84), größter Rückgang -50 %; Bitcoin allein seit 04/2015: 1,35 | je 5 % | 20 % |
| Index-Rücksetzer (US100, US500) | rein bei IBS < 0,2, raus bei IBS > 0,8 (QQQ/SPY-Tageskerze) | 11/2010-2026 per CFD, Ausführung 07:00 Uhr: Sharpe 0,84 / 0,67; im Crash 2000/01 beim Nasdaq -50 % | je 20 % | keiner (jeder Stop verschlechterte den Test) |
| Gold-Minen | GDX/GLD über 50-Tage-Schnitt | 2006-2026: Sharpe 0,61, Rückgang -20 % statt -45 %; statistisch knapp (98,5 % der Zufallsreihen schlechter, Hürde 99 %), Haltekosten beim CFD beachten | 40 % | 6 % |
| Nasdaq-Tagestrend | 30-Min-Rauschzone (SSRN 4824172), nur 15:30-22:00 | 11/2010-11/2026: Sharpe 0,91, 235 Trades/Jahr | 50 % | 0,8 % |

- Die vier Strategien sind fast unkorreliert. Zusammen im Test Sharpe 1,66 und 17 % im Jahr seit 2018. Für die Zukunft höchstens mit der Hälfte rechnen (Auswahl im Nachhinein).
- Pausieren und neu prüfen, wenn eine Regel tiefer fällt als im Test: Krypto -50 %, Nasdaq-Tagestrend -10 %, Index und Gold -20 %.
- Zweiter Signalversand im Repo `aktien-scan` (Swing-Scan) ist davon unberührt. Nachgespielt war er nicht besser als zufällige Aktien, Abschalten nur auf Tobias' Wunsch.
- Live-Signal für den Nasdaq-Tagestrend: TradingView-Skript `tradingview/nasdaq_tagestrend.pine` (US100, 30 Minuten, Alarm „Beliebiger alert()-Funktionsaufruf“). Die Zentrale schreibt nachts nur das Papier-Ergebnis ins Journal.
- `signal_zustand.json` = aktueller Stand je Markt (Position, letzte Kerze, ungesendete Nachrichten). Nicht von Hand ändern.
- Abgleich am 25.12.2026: Live-Code und Backtest liefern auf allen alten Kerzen dieselben Positionen; Nachspielen 06/2024-11/2026 Tag für Tag ohne Abweichung.
- Tests: `python -m pytest test_signal_zentrale.py`. Probelauf ohne Senden: `python signal_zentrale.py --probe`.
- Feiertagsliste im TradingView-Skript reicht bis Ende 2027.
