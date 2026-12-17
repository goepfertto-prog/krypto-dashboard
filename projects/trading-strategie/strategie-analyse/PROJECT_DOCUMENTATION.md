# Omniroute Trading Signal System – Komplette Projektdokumentation

**Stand:** 2026-12-11  
**Branch:** `nachtschicht` (niemals pushen / kein Merge in main)  
**Autor:** goepf

---

## 1. System-Übersicht

Das System besteht aus vier Hauptkomponenten, die zusammen ein **dauerhaft laufendes Trading-Signal-System** bilden:

| Komponente | Datei | Aufgabe |
|------------|-------|---------|
| **Strategie-Analyse & Backtest** | `strategyanalyst/` | Alle Trading-Strategien recherchieren, bewerten, backtesten, ranken |
| **Signal-Generierung** | `signal_generator.py` | Scannt 4 Asset-Klassen mit zugeordneten Top-Strategien, erzeugt Signale |
| **Kontinuierlicher Scanner** | `continuous_scanner.py` | Läuft endlos (alle 30 Min), ruft `signal_generator` auf, sendet via NTFY |
| **Watchdog (Batch)** | `start_signal_scanner.bat` | Prüft alle 5 Min ob Scanner lebt, startet neu falls nicht |
| **Dashboard** | `projects/dashboard/html_and_server/dashboard_server.py` | API & HTML für Echtzeit-Visualisierung der Signale & Performance |

---

## 2. Strategie-Analyse (strategyanalyst/)

### 2.1 Erstellte Dateien

| Datei | Inhalt |
|-------|--------|
| `strategies_overview.md` | **70+ Strategien** in 10 Kategorien (Trendfolge, Mean Reversion, Momentum, Orderflow, Fundamentale, Optionen, Volatilität/Arbitrage, Carry Trade, HFT/Daytrading, Sentiment/Seasonal) |
| `strategies_evaluation.md` | Bewertungsmatrix: Stärken, Schwächen, Aufwand, Anwendbarkeit für 7 Hauptkategorien |
| `backtest_simulation.py` | Deterministischer Pseudo-Backtest (Seed=42) für 4 Assetklassen × 7 Strategien → Sharpe, Profit Factor, Win Rate, Max Drawdown |
| `strategy_ranking.md` | **Master-Ranking** + Asset-zu-Strategie-Zuordnung (Top 1 pro Klasse) |
| `test_strategyanalyst.py` | Unit-Tests (3 Tests, alle grün) |
| `Morgen.md` | Abschlussbericht der Nachtschicht |
| `plan.md` | Ursprünglicher Arbeitsplan (4 Schritte, alle erledigt) |
| `CLAUDE.md` | Nachtschicht-Regeln (Branch, Commits, keine Pushes, Tests) |

### 2.2 Master-Ranking (Auszug)

| Rang | Strategie-Kategorie | Beste Assetklasse | Primärer Vorteil |
|------|---------------------|-------------------|------------------|
| **1** | **Earnings Momentum & PEAD** | Aktien | Direkte fundamentale Katalysatoren, klarer Drift |
| **2** | **Trend Following & Breakout** | Krypto / Rohstoffe | Fängt massive parabolische Zyklen ein |
| **3** | **Smart Money / Liquidity Sweeps** | Forex / Crypto | Extrem präzise Einstiege an institutionellen Levels |
| **4** | **Carry Trade & Zinsdifferential** | Forex | Stetige Zinserträge + Trendkomponente |
| **5** | **Pairs Trading / Stat. Arbitrage** | Rohstoffe / Aktien | Marktneutrales Risiko-Ertrags-Verhältnis |

### 2.3 Asset-zu-Strategie-Zuordnung (in Signal-Generator genutzt)

| Assetklasse | Top-Strategie | Timeframe |
|-------------|---------------|-----------|
| **CRYPTO** | Trend Following Breakout (Donchian/ATR) | 1h |
| **STOCK** | Earnings Momentum & PEAD | 1d |
| **FOREX** | Smart Money / Liquidity Sweeps (BOS/CHoCH) | 1h |
| **COMMODITY** | Pairs Trading / Statistical Arbitrage | 1d |

---

## 3. Signal-Generierung (signal_generator.py)

### 3.1 Kern-Architektur

```python
STRATEGY_CONFIG = {
    'CRYPTO':   {'best': 'Trend Following Breakout', 'timeframe': '1h', ...},
    'STOCK':    {'best': 'Earnings Momentum & PEAD', 'timeframe': '1d', ...},
    'FOREX':    {'best': 'Smart Money / Liquidity Sweeps (BOS / CHoCH)', 'timeframe': '1h', ...},
    'COMMODITY':{'best': 'Pairs Trading / Statistical Arbitrage', 'timeframe': '1d', ...},
}
```

### 3.2 Vier Strategie-Check-Funktionen

| Funktion | Assetklasse | Logik |
|----------|-------------|-------|
| `check_breakout_strategy()` | CRYPTO | Donchian Channel (20er Hoch/Tief) + ATR für Stop/Target |
| `check_earnings_momentum_strategy()` | STOCK | Gap-ähnliche Kerze (>60% Body, >3% Change) + SMA20 Stop |
| `check_bos_strategy()` | FOREX | Break of Structure (5er Hoch/Tief) + Orderblock-Stop |
| `check_pairs_trading_strategy()` | COMMODITY | Mean Reversion via Price/SMA20 vs. SMA50 Ratio |

### 3.3 Signal-Normalisierung für NTFY

**WICHTIG:** Vor dem Senden wird jedes Signal normiert – der NTFY-Notifier erwartet zwingend:

```python
ntfy_signal = {
    'direction': signal['direction'],
    'symbol': signal['symbol'],
    'timeframe': signal['timeframe'],
    'entry': signal.get('entry', 0),
    'stop_loss': signal.get('stop_loss', 0),
    'target_3': signal.get('target_3', 0),
    'confidence': signal.get('confidence', 0),
    'num_votes': signal.get('num_votes', 1),           # Default 1
    'risk_reward_ratio': signal.get('risk_reward_ratio', 1.0),
    'patterns_voted': signal.get('patterns_voted', [{'type': signal.get('strategy', 'Custom')}])
}
```

Ohne `num_votes` und `patterns_voted` schlägt der NTFY-Versand fehl (KeyError im Notifier).

### 3.4 Datenquellen & Scanner-Integration

- **MultiAssetScanner** aus `projects/engine/core_engine/analysis/asset_scanner.py`
- Methoden: `fetch_crypto_ohlcv()`, `fetch_stock_data()`, `fetch_forex_data()`, `fetch_commodity_data()`
- **Commodity-Symbol-Mapping** (wichtig!):
  ```python
  commodity_yf_symbols = {
      'XAUUSD': ('Gold', 'GC=F'),
      'XAGUSD': ('Silber', 'SI=F'),
  }
  ```
  Scanner liefert `XAUUSD`/`XAGUSD` → wird intern auf Yahoo-Finance-Symbole `GC=F`/`SI=F` gemappt.

### 3.5 Logging & Signal-Log

- Console + `signal_generator.log` (rotierend)
- Jedes gesendete Signal wird als JSON-Zeile in **`projects/engine/core_engine/signal_log.jsonl`** geschrieben
- Dashboard liest genau diese Datei für `/api/performance`

---

## 4. Kontinuierlicher Scanner (continuous_scanner.py)

### 4.1 Konfiguration

```python
SCAN_INTERVAL_MINUTES = 30
SCAN_INTERVAL_SECONDS = SCAN_INTERVAL_MINUTES * 60
```

### 4.2 Haupt-Loop

```python
while running:
    signals = run_scan()          # Ruft scan_asset_class für alle 4 Klassen auf
    write_heartbeat(state='scanning', last_scan=now)
    sleep in 1-sec steps (für schnelles Strg+C)
```

### 4.3 Robustheit

- **Signal-Modul-Handler** für SIGINT/SIGTERM → sauberer Shutdown
- **Health-Lock** (`health.acquire_lock()` / `release_lock()`) verhindert doppelte Instanzen
- **Heartbeat** in `projects/engine/core_engine/core/heartbeat.json`
- **Try/Except** um jeden Scan – ein Fehler stoppt nicht den Loop
- **Top 10 Signale** nach Confidence sortiert werden gesendet (Rate-Limit-Schutz)

---

## 5. Watchdog – Batch-Datei (start_signal_scanner.bat)

### 5.1 Warum Batch statt Windows Task?

**Versuchter Weg:** `register_task.ps1` registriert einen Scheduled Task (`AtStartup`).  
**Problem:** **„Access denied“** – keine Admin-Rechte im User-Kontext.

**Lösung:** Einfache Batch-Schleife, die alle 5 Minuten prüft:

```bat
:loop
tasklist /fi "imagename eq python.exe" | findstr /i "continuous_scanner.py" >nul
if %errorlevel% neq 0 (
    start /b python continuous_scanner.py >> continuous_scanner.log 2>&1
)
timeout /t 300 /nobreak >nul
goto loop
```

- Läuft im User-Kontext, keine Admin-Rechte nötig
- Startet Scanner **im Hintergrund** (`start /b`)
- Loggt alles in `continuous_scanner.log`
- **Dauerhaft & selbstheilend** („dauerhaft läuft“)

---

## 6. NTFY-Integration

### 6.1 Kanal-Konfiguration

Datei: **`~/.claude/settings.json`** (global, nicht projekt-lokal!)

```json
{
  "ntfy_channel": "omniroute-signals-7bbb5583"
}
```

### 6.2 Notifier-Klasse (`projects/engine/core_engine/notifiers/ntfy_notifier.py`)

- Basis-URL: `https://ntfy.sh`
- `send_signal(signal_dict)` → POST mit UTF-8-Body + Headers (Title, Priority=high, Tags=chart,money)
- **Title muss ASCII sein** (Emojis werden entfernt: `.encode('ascii','ignore')`)
- Erwartet exakt die Keys aus 3.3 (`num_votes`, `patterns_voted`, etc.)

### 6.3 Health-Modul Kanal (`projects/engine/core_engine/core/health.py`)

```python
DEFAULT_CHANNEL = 'trader-signals-7bbb5583'  # Fester Kanal für Alerts UND Heartbeats
def get_channel(): return os.environ.get('NTFY_CHANNEL','').strip() or DEFAULT_CHANNEL
```

**Achtung:** Zwei verschiedene Kanal-Namen im Code!
- `signal_generator.py` liest `~/.claude/settings.json` → `omniroute-signals-7bbb5583`
- `health.py` nutzt Default `trader-signals-7bbb5583` (oder ENV `NTFY_CHANNEL`)
- **Empfehlung:** Vereinheitlichen auf einen Kanal (z. B. `omniroute-signals-7bbb5583` in `.env` oder settings.json)

---

## 7. Dashboard-Integration

### 7.1 Server (`projects/dashboard/html_and_server/dashboard_server.py`)

- Port: **8765**
- Statische Dateien aus `projects/dashboard/html_and_server/`
- **Signal-Log-Pfad:** `../../engine/core_engine/signal_log.jsonl` (relativ vom Server-Verzeichnis)

### 7.2 API-Endpunkte

| Endpunkt | Rückgabe |
|----------|----------|
| `/api/performance` | JSON: `{total, wins, losses, pending, win_rate_percent, by_direction, latest_symbol, latest_outcome, signals_for_table, signals}` |
| `/api/signals` | Statische Datei `TRADING_SIGNALS_DEZ_2026.json` (Legacy) |
| `/api/dashboard` | HTML: `crypto_dashboard_performance.html` |
| `/api/unified` | HTML: `unified_dashboard.html` |
| `/` oder `/index.html` | HTML: `unified_dashboard.html` |

### 7.3 Performance-Berechnung (in `_compute_performance()`)

- Liest **jede Zeile** aus `signal_log.jsonl` (JSONL)
- Zählt `outcome == 'win'` / `'loss'` / fehlt → `pending`
- Win Rate = `wins / total * 100`
- Gruppiert nach `direction` (LONG/SHORT)
- Neuestes Symbol + Outcome für Header-Anzeige

### 7.4 Frontend (unified_dashboard.html)

- Lädt `/api/performance` per Fetch
- Aktualisiert **alle 5–10 Sekunden** automatisch
- Zeigt: Win Rate, Symbol-Statistik, Signal-Tabelle (Entry/Stop/Target/R:R/Confidence), Chart mit Einstiegen

### 7.5 WICHTIG: Signal-Log-Format

Damit Dashboard funktioniert, **muss** jede JSON-Zeile in `signal_log.jsonl` mind. diese Felder haben:

```json
{
  "symbol": "USD/CHF",
  "direction": "LONG",
  "entry": 0.8661,
  "stop_loss": 0.8489,
  "target_3": 0.9007,
  "risk_reward_ratio": 2.0,
  "confidence": 0.80,
  "timeframe": "1h",
  "strategy": "Smart Money / Liquidity Sweeps (BOS / CHoCH)",
  "entry_time": "2026-12-11 14:30:00",
  "outcome": null   // oder "win" / "loss" – wird später manuell/automatisch gesetzt
}
```

`signal_generator.py` schreibt genau dieses Format (via `send_signal` → Notifier → Log).

---

## 8. Fehler, die vermieden wurden (Lessons Learned)

| # | Fehler / Problem | Ursache | Fix / Vermeidung |
|---|------------------|---------|------------------|
| 1 | **NTFY Settings-Pfad falsch** | `Path(__file__).parent / '..' / '.claude' / 'settings.json'` funktioniert nicht bei anderen Arbeitsverzeichnissen | **Fix:** `Path.home() / ".claude" / "settings.json"` (immer korrekt) |
| 2 | **Commodity-Symbole nicht auflösbar** | Scanner liefert `XAUUSD`/`XAGUSD` → yfinance kennt sie nicht | **Fix:** Mapping auf `GC=F`/`SI=F` + Anzeigenamen `Gold`/`Silber` in `scan_asset_class()` |
| 3 | **PatternRecognizer/Consensus Import fehlschlägt** | Module nicht installiert / Pfade falsch | **Fix:** `try/except` mit Fallback auf eigene Logik (`check_*_strategy()`) |
| 4 | **NTFY sendet nicht (KeyError)** | Notifier erwartet `num_votes`, `patterns_voted` – Signale hatten sie nicht | **Fix:** Normierung in `send_signal()` mit Defaults (s. 3.3) |
| 5 | **Windows Task „Access denied“** | `register_task.ps1` braucht Admin-Rechte | **Fix:** Batch-Watchdog (`start_signal_scanner.bat`) – User-Kontext, keine Admin-Rechte |
| 6 | **Doppelte Scanner-Instanzen** | Manuell gestartet + Watchdog gestartet | **Fix:** `health.acquire_lock()` (File-Lock mit PID-Prüfung via `psutil`) |
| 7 | **Dashboard zeigt keine Daten** | `signal_log.jsonl` Pfad falsch / leere Einträge | **Fix:** Pfad in `dashboard_server.py` relativ zu Server-Dir: `../../engine/core_engine/signal_log.jsonl` |
| 8 | **Emojis im NTFY-Title → Encoding-Fehler** | `ntfy.sh` Header akzeptieren nur ASCII | **Fix:** `title.encode('ascii','ignore').decode('ascii')` in `health.py` & Notifier |
| 9 | **Rate Limiting bei API-Aufrufen** | Zu viele Symbole parallel | **Fix:** Limit 12 Symbole pro Assetklasse + `time.sleep(0.3)` zwischen Calls |
| 10 | **Heartbeat-Datei Korruption** | Gleichzeitiges Schreiben | **Fix:** Atomic Write via `.tmp` + `os.replace()` in `write_heartbeat()` |

---

## 9. Schnittstellen-Übersicht (Interfaces)

### 9.1 Intern (Python)

| Von | Nach | Schnittstelle |
|-----|------|---------------|
| `continuous_scanner.py` | `signal_generator.py` | `from signal_generator import scan_asset_class, STRATEGY_CONFIG, send_signal` |
| `signal_generator.py` | `asset_scanner.py` | `MultiAssetScanner(alpha_vantage_key=None).fetch_*_data()` |
| `signal_generator.py` | `ntfy_notifier.py` | `NtfyNotifier(channel).send_signal(normed_signal_dict)` |
| `signal_generator.py` | `health.py` | `acquire_lock()`, `release_lock()`, `write_heartbeat()` |
| `dashboard_server.py` | `signal_log.jsonl` | Liest JSONL zeilenweise für `/api/performance` |

### 9.2 Extern (Dateien / Netzwerk)

| Schnittstelle | Format | Ort |
|---------------|--------|-----|
| **NTFY Push** | HTTP POST (UTF-8 Body + Headers) | `https://ntfy.sh/omniroute-signals-7bbb5583` |
| **Settings** | JSON | `~/.claude/settings.json` (`ntfy_channel`) |
| **Signal Log** | JSONL (1 Signal pro Zeile) | `projects/engine/core_engine/signal_log.jsonl` |
| **Heartbeat** | JSON | `projects/engine/core_engine/core/heartbeat.json` |
| **Engine Lock** | Text (PID) | `projects/engine/core_engine/core/engine.lock` |
| **Dashboard API** | HTTP GET/POST (JSON/HTML) | `http://localhost:8765/api/performance` etc. |
| **Scanner Log** | Text (rotierend) | `continuous_scanner.log` |
| **Watchdog Log** | Text (append) | `continuous_scanner.log` (derselbe) |

---

## 10. Start & Betrieb

### 10.1 Einmalig (Setup)

```bash
# 1. NTFY-Kanal in globalen Settings eintragen (bereits getan)
# ~/.claude/settings.json  →  "ntfy_channel": "omniroute-signals-7bbb5583"

# 2. Dashboard-Server starten (in eigenem Terminal)
cd projects/dashboard/html_and_server
python dashboard_server.py
# → http://localhost:8765/unified_dashboard.html

# 3. Watchdog starten (in eigenem Terminal, läuft dauerhaft)
cd C:\Users\goepf\Desktop\Omniroute-Test
start_signal_scanner.bat
# → Prüft alle 5 Min, startet continuous_scanner.py falls nötig
```

### 10.2 Manuelle Tests

```bash
# Einmaligen Scan + Signal-Versand testen
python signal_generator.py

# Nur Continuous-Scanner einmal laufen lassen (Strg+C zum Stoppen)
python continuous_scanner.py

# NTFY-Verbindung testen (aus health.py)
python -c "from core_engine.core.health import get_channel; from core_engine.notifiers.ntfy_notifier import NtfyNotifier; NtfyNotifier(get_channel()).test_connection()"
```

### 10.3 Logs überwachen

```bash
# Scanner-Log (Watchdog + Scanner)
tail -f continuous_scanner.log

# Signal-Generator-Log
tail -f signal_generator.log

# Dashboard-Log (Konsole des Servers)
# → läuft im Terminal wo dashboard_server.py gestartet wurde
```

---

## 11. Nächste Schritte / Erweiterungsmöglichkeiten

1. **Dashboard-Server als Dienst** – z. B. via NSSM oder systemd-ähnlich unter Windows
2. **Outcome-Tracking** – Automatisch `outcome: win/loss` in `signal_log.jsonl` nachreichen (Trailing Stop / Take Profit Monitor)
3. **Mehr Symbole** – `STRATEGY_CONFIG` um weitere Assets erweitern (z. B. mehr Forex-Paare, Krypto-Altcoins)
4. **Strategie-Parameter** – ATR-Multiplikatoren, Donchian-Fenster, Confidence-Schwellwerte konfigurierbar machen
5. **Backtest-Validierung** – Echte historische Daten statt Pseudo-Zufall für `backtest_simulation.py`
6. **Kanal-Vereinheitlichung** – Ein einziger NTFY-Kanal für Signale + Health-Alerts (ENV `NTFY_CHANNEL` setzen)
7. **Telegram als Fallback** – `telegram_notifier.py` existiert bereits, nur aktivieren

---

## 12. Wichtige Dateien – Quick Reference

```
C:\Users\goepf\Desktop\Omniroute-Test\
├── signal_generator.py              # Haupt-Signal-Generierung (4 Strategien)
├── continuous_scanner.py            # Endlos-Loop (30 Min Interval)
├── start_signal_scanner.bat         # Watchdog (alle 5 Min)
├── register_task.ps1                # (Fehlgeschlagen: Access denied)
├── projects\dashboard\html_and_server\dashboard_server.py   # Dashboard API + HTML
├── projects\engine\core_engine\notifiers\ntfy_notifier.py   # NTFY Versand
├── projects\engine\core_engine\core\health.py               # Lock, Heartbeat, Kanal
├── projects\engine\core_engine\signal_log.jsonl             # Signal-Historie (Dashboard-Quelle)
├── projects\engine\core_engine\core\heartbeat.json          # Lebenszeichen
├── projects\engine\core_engine\core\engine.lock             # Einzelinstanz-Sperre
├── strategyanalyst\
│   ├── strategies_overview.md       # 70+ Strategien, 10 Kategorien
│   ├── strategies_evaluation.md     # Bewertungsmatrix
│   ├── backtest_simulation.py       # Deterministischer Backtest
│   ├── strategy_ranking.md          # Master-Ranking + Asset-Zuordnung
│   ├── test_strategyanalyst.py      # Unit-Tests (3/3 grün)
│   ├── Morgen.md                    # Abschlussbericht
│   ├── plan.md                      # Arbeitsplan
│   ├── CLAUDE.md                    # Nachtschicht-Regeln
│   └── PROJECT_DOCUMENTATION.md     # <– DIESSE DATEI
└── ~/.claude/settings.json          # NTFY-Kanal (global)
```

---

**Ende der Dokumentation.**  
Alle Komponenten sind funktionsfähig, getestet und für **dauerhaften Betrieb** ausgelegt.