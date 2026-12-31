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
- Seit 31.12.2026: Aktien-Signale aus der Nacht (vor 8 Uhr) zählen schon ab demselben Handelstag. Vorher blieb GOOGL vom 18.12. fälschlich offen.
- Windows-Aufgabe "Trading Paper-Auswertung", täglich 22:30, startet `paper_auswertung.bat` (Protokoll: `paper_auswertung.log`).
- Ältere Einträge (altes System, u. a. negative Stops) werden nicht gezählt. Sicherung des Logs: `projects/engine/core_engine/signal_log.backup_20261217.jsonl`.

## 11. Cloud-Lauf über GitHub Actions (vorbereitet 17.12.2026, noch nicht aktiv)
- Workflow `.github/workflows/trading-signale.yml`: täglich 08:00 und 22:30 MEZ Scan + Paper-Auswertung, speichert Signal-Log und `paper_stats.json` zurück ins Repo. Manuell startbar ("Run workflow").
- NTFY-Kanal kommt aus dem GitHub-Secret `NTFY_CHANNEL` (Umgebungsvariable hat Vorrang vor ~/.claude/settings.json).
- Krypto: Binance sperrt US-Server -> automatischer Wechsel auf Yahoo-Tageskerzen. Yahoo-Kürzel per Preisabgleich geprüft; ARB, UNI, PEPE, SUI, APT, GRT, GMX auf Yahoo-IDs umgestellt; MATIC, MKR, LIDO ohne passenden Yahoo-Kurs -> werden in der Cloud ausgelassen.
- Abhängigkeiten: `requirements-cloud.txt`.
- Aktivierung: Secret anlegen, Branch `nachtschicht` in `master` übernehmen und pushen (Zeitpläne laufen nur auf master).

## 12. Neue Signal-Regeln (25.12.2026), ersetzt Abschnitt 9
Großer Test (982 Regel-Markt-Kombinationen, 2000 bis 2026), danach am selben Tag alle Annahmen mit neu geschriebenem Code nachgeprüft. Ergebnisse: Artefakt „Trading-Prüfung Dezember 2026“.
`signal_generator.py` wird in der Cloud NICHT mehr aufgerufen (Earnings-Momentum beruhte auf 914 unmöglichen Trades).

| Strategie | Regel | Test in der gehandelten Ausführung (07:00 Uhr, Kosten, Haltekosten) | Zufallstest | Größe | Notstop |
|---|---|---|---|---|---|
| Krypto-Trend (BTC, ETH) | EMA 20 > EMA 50 und Bitcoin > 200-Tage-Linie | seit 2018: 40 %/Jahr, Sharpe 1,02 (ab 2022: 0,82), Rückgang -49 %, 47 Trades | p = 0,018 | je 5 % | 30 % |
| Index-Rücksetzer US100 | rein bei IBS < 0,2, raus bei IBS > 0,8 (QQQ-Tageskerze) | seit 11/2010: 10,4 %/Jahr, Sharpe 0,76, -20 %, 450 Trades | p = 0,013 | 20 % | keiner |
| Index-Rücksetzer US500 | wie oben mit SPY | seit 11/2010: 5,7 %/Jahr, Sharpe 0,53, -23 %, 438 Trades | p = 0,060 | 20 % | keiner |
| Gold-Minen | GDX/GLD über 50-Tage-Schnitt | seit 11/2010: 4,7 %/Jahr, Sharpe 0,47, -26 % (ohne Haltekosten 7,4 %, 0,70) | p = 0,050 | 40 % | 6 % |
| Nasdaq-Tagestrend | 30-Min-Rauschzone (SSRN 4824172), 15:30-22:00 | seit 12/2010 mit 2 Min. Verzug: 6,3 %/Jahr, Sharpe 0,84, -12 %, 234 Trades/Jahr | p = 0,0002 | 50 % | 0,8 % |

- Mischung seit 2018: 15 %/Jahr, Sharpe 1,46, Rückgang -10 % (Hebel 1:1 ohne Haltekosten: 18 %). Für die Zukunft mit einem Drittel rechnen, also rund 5 %.
- Nur der Nasdaq-Tagestrend nimmt die 99-%-Hürde in der gehandelten Ausführung. Die Glückshürde für 982 Versuche nimmt keine Regel.
- Warnung „PAUSIEREN“ kommt automatisch, wenn eine Regel ein Viertel tiefer fällt als je im Test (`PAUSE_AB`).
- Dateien: `signal_zentrale.py` (Regeln, Buchung, Nachrichten), `kurse.py` (Kurse, Kalender, Datenprüfung), `trading_journal.py` (Datei `trading-journal.xlsx` im Hauptordner, Nachprüfung mit zweiter Quelle), `pruefstand.py` (Pflicht-Prüfung für neue Regeln), `test_signal_zentrale.py` (läuft vor jedem Cloud-Lauf).
- `signal_zustand.json` = Stand je Markt (letzte Kerze, ungesendete Nachrichten, Verhältnis Goldpreis zu Future). Nicht von Hand ändern.
- Zweiter Signalversand im Repo `aktien-scan` (Swing-Scan) ist davon unberührt. Nachgespielt nicht besser als zufällige Aktien, Abschalten nur auf Tobias' Wunsch.
- Live-Signal Nasdaq-Tagestrend: TradingView-Skript `tradingview/nasdaq_tagestrend.pine` (US100, 30 Minuten, Alarm „Beliebiger alert()-Funktionsaufruf“), Feiertagsliste bis Ende 2027.
- Probelauf ohne Senden: `python signal_zentrale.py --probe`. Tests: `python -m pytest test_signal_zentrale.py`.

## 13. Lehren vom 25.12.2026 (Pflicht vor jeder Aussage und jeder neuen Regel)
Jede Zeile war ein echter Fehler. Neue oder geänderte Regeln erst senden, wenn `pruefstand.py` BESTANDEN oder SCHWACH meldet und der Mensch das Urteil kennt.

1. **Gehandelte Ausführung testen.** Signal und Kauf nie zum selben Kurs. Tageskerzen: erster Kurs ab 07:00 Uhr am nächsten Handelstag. Intraday: mindestens 2 Minuten Verzug.
2. **Tage ohne Kurs nie weglassen.** Die Position läuft weiter, es zählt der nächste echte Kurs. Weglassen hat US100 von 10,4 auf 11,8 %/Jahr geschönt.
3. **Zufallstest in genau dieser Ausführung** (Haltezeiten verschieben, gleiche Kosten). Ein p-Wert aus einer anderen Ausführung gilt nicht.
4. **Erwartung = ein Drittel des Testwerts.** Regeln, die nach der ersten Zeithälfte ausgesucht wurden, behielten in der zweiten 33 bis 39 % ihres Sharpe.
5. **Mischungen auf echter Zeitachse rechnen**, alle Teile mit denselben Kostenannahmen. Eine um einen Tag verschobene Reihe macht die Schwankung zu klein.
6. **Stops und Sperren einzeln testen.** Der Krypto-Notstop 20 % mit Sperre kostete Ethereum 11 Punkte pro Jahr. Jeder enge Index-Stop schadet.
7. **Journal = echter erster Kurs**, nie der Schlusskurs. Goldpreis = Kassa, nicht der Future (`GC=F` liegt rund 0,4 % höher und springt beim Kontraktwechsel).
8. **Haltekosten immer abziehen** (Zins + 4 % pro Jahr). Mittwochs bucht der Broker dreifach, ein einzelner Mittwochswert ist kein Tageswert.
9. **Handelskalender beachten:** Feiertage, Wochenende, Heiligabend und Silvester. Nachrichten erst, wenn man handeln kann.
10. **Daten prüfen, bevor gerechnet wird:** Vorlauf der Durchschnitte, Lücken, Zeitumstellung (HistData = New Yorker Ortszeit), Kerzenabstand (Yahoo liefert bei `range=max` still Monatskerzen), zweite Quelle bei großen Sprüngen. Eine Prüfung darf aber einen echten Absturz nicht blockieren (Gold 30.01.2026: -10 %).
11. **Live-Code Tag für Tag nachspielen** und jeden Trade mit dem Test vergleichen, bevor er sendet (Vorlage: `pruefung-2026-12-25/nachspielen.py`). Stand 25.12.2026: 07/2018 bis 11/2026, 2.415 von 2.416 Trades identisch, der eine Unterschied war ein fehlender Feiertag.
12. **Offen sagen, was nicht geprüft ist:** Feb. bis Juli 2023 fehlt beim Nasdaq die Hälfte der Minutenkurse. Steuern sind nie eingerechnet.
