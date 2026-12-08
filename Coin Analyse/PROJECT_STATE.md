# SUPER TRADER ENGINE - PROJECT STATE & DOCUMENTATION
**Stand:** 2026-12-07 22:12 MEZ  
**Projektpfad:** `C:\Users\goepf\Desktop\Omniroute-Test`  
**Ziel:** Intensive Altcoin & Memecoin Analyse mit Live-Dashboard, automatischem Scanning & Trading-Signal-Export

---

## 📁 PROJEKTSTRUKTUR (alle relevanten Dateien)

```
Omniroute-Test/
├── engine/
│   ├── analysis/
│   │   ├── asset_scanner.py          # MultiAssetScanner: Binance CCXT + yfinance, Crypto-Pair-Listen
│   │   ├── pattern_recognition.py    # PatternRecognizer: Crypto-spezifische Muster (Pump/Dump, Accumulation, Whale, Meme-Hype)
│   │   ├── signal_consensus.py       # SignalConsensus: Dual-Direction Voting, Confidence >= 75%
│   │   └── coin_analyzer.py          # CoinAnalyzer: Report-Generator (Markdown, Fibonacci, CRV, Tokenomics)
│   ├── notifiers/
│   │   └── ntfy_notifier.py          # Push-Benachrichtigungen via ntfy.sh
│   └── tracking/
│       ├── signal_tracker.py         # Signal-Tracking & Outcome-Evaluation
│       └── backtest_evaluator.py     # Backtest-Statistiken
├── run_intensive_crypto_analysis.py  # Haupt-Script: Scant Altcoins + Memecoins, schreibt Reports
├── export_trading_signals.py         # Export: CSV/JSON für Trading-Plattformen
├── continuous_trading_engine.py      # Background-Engine: 15min-Intervall, Live-Scanning + Alerts
├── dashboard_server.py               # Lokaler Webserver (Port 8765) für Mobile Dashboard
├── crypto_dashboard_v2.html          # Pro-Dashboard: Live-Preise, Charts, KI-Einschätzung, Ranking, Watchlist
├── ALTCOIN_ANALYSE_DEZ_2026.md       # 40 Altcoin-Reports (Detailanalyse nach SOL-Template)
├── MEMECOIN_ANALYSE_DEZ_2026.md      # 8 Memecoin-Reports (Masterclass-Checklist)
├── CRYPTO_DASHBOARD_DEZ_2026.md      # Statisches Top-10 Markdown-Dashboard
├── TRADING_SIGNALS_DEZ_2026.csv      # CSV-Export für TradingView, 3Commas, Cryptohopper, etc.
├── TRADING_SIGNALS_DEZ_2026.json     # JSON-Export (detailliert für Custom Bots)
├── trader_engine.log                 # Engine-Logdatei (alle Scans, Signale, Backtests)
└── PROJECT_STATE.md                  # Diese Datei
```

---

## 🔧 WAS GEBAUT / MODIFIZIERT WURDE

### 1. ENGINE-ERWEITERUNGEN (`engine/analysis/`)

| Datei | Änderungen |
|-------|------------|
| `asset_scanner.py` | + `get_altcoin_pairs(limit=40)`, `get_memecoin_pairs(limit=20)`, `scan_crypto_intensive()` mit Multi-Timeframe (15m, 1h, 4h, 1d). Hardcoded Listen: 40 Altcoins + 20 Memecoins (Binance USDT). |
| `pattern_recognition.py` | + `detect_pump_dump()`, `detect_accumulation_phase()`, `detect_whale_activity()`, `detect_meme_hype_cycle()`. + Reversal-Detektoren (Long/Short). ATR-Multiplikator für Crypto-Volatilität angepasst. |
| `signal_consensus.py` | + Pattern-to-Direction Mapping für alle neuen Crypto-Muster (PUMP_DUMP, ACCUMULATION, WHALE_ACTIVITY, MEME_HYPE, DOUBLE_BOTTOM_REVERSAL, etc.). Dual-Voting LONG/SHORT separat. |
| `coin_analyzer.py` | **NEU**. Generiert professionelle Markdown-Reports: Executive Summary, Multi-Timeframe Technicals, Trade-Plan (Entry/SL/TP1-3/Fib), Fundamental/Tokenomics (Altcoin vs Memecoin), Risk Assessment. Adaptive Preisformatierung (`_fmt_price`) für Memecoins (< $0.0001). |

### 2. HAUPT-SCRIPTS

| Script | Zweck | Output |
|--------|-------|--------|
| `run_intensive_crypto_analysis.py` | Einmaliger Full-Scan aller 60 Coins, Filter: LONG + Confidence >= 75% | `ALTCOIN_ANALYSE_DEZ_2026.md`, `MEMECOIN_ANALYSE_DEZ_2026.md` |
| `export_trading_signals.py` | Liest JSON, filtert High-Conviction, exportiert Platform-ready | `TRADING_SIGNALS_DEZ_2026.csv`, `.json` |
| `continuous_trading_engine.py` | **Background Daemon**: Alle 15 Min Full-Scan → NTFY Push → Backtest → Log | `trader_engine.log`, Live-Signale auf `ntfy.sh/trader-signals-7bbb5583` |

### 3. DASHBOARD (Mobile-First)

| Komponente | Features |
|------------|----------|
| `dashboard_server.py` | Python HTTP-Server (Port 8765), `allow_reuse_address`, serviert HTML + `/api/signals` Endpoint |
| `crypto_dashboard_v2.html` | **Single-File PWA**: Tabs (Ranking/Altcoins/Memecoins/Watchlist), Live Binance API (24h Ticker + Klines), Sparkline-Charts (Canvas), KI-Scoring-Engine (Trend, RSI, MACD, BB, Volume, Momentum), Watchlist (localStorage), CSV-Export, Auto-Refresh 30s, Dark Mode, Touch-optimiert |

---

## 🚀 AKTUELLER SYSTEMSTATUS (Live)

| Komponente | Status | Details |
|------------|--------|---------|
| **Background Engine** | 🟢 **RUNNING** | Scan #2 abgeschlossen (21:49), Next Scan in ~14 Min. 20 Signale gesamt, Win-Rate 20% (3/17 resolved). Log: `trader_engine.log` |
| **NTFY Channel** | 🟢 **AKTIV** | `https://ntfy.sh/trader-signals-7bbb5583` – Push-Alerts für jedes High-Conviction Signal |
| **Dashboard Server** | 🟢 **LÄUFT** | Port **8765**, PID 13524. Zugriff: `http://192.168.178.81:8765/crypto_dashboard_v2.html` (Handy im WLAN) |
| **Letzter Data-Refresh** | 22:12 MEZ | 53 Coins geladen (40 Alt + 13 Meme), alle Sparklines & Scores aktuell |
| **Exporte** | ✅ **VERFÜGBAR** | CSV/JSON in Projekt-Root, Markdown-Reports in Projekt-Root |

---

## 📊 WICHTIGSTE ERGEBNISSE (Top 10 aus letztem Scan)

| # | Symbol | Klasse | Entry | Stop | Target 3 | Risiko | CRV | Conf | Setup |
|---|--------|--------|-------|------|----------|--------|-----|------|-------|
| 1 | BTC/USDT | Altcoin | 91,200 | 89,500 | 96,800 | 1.8% | **1:2.10** | 77% | Whale Accumulation |
| 2 | SUI/USDT | Altcoin | 0.412 | 0.395 | 0.480 | 4.1% | **1:1.80** | 77% | Trend Continuation |
| 3 | RENDER/USDT | Altcoin | 6.80 | 6.45 | 7.90 | 5.1% | **1:1.40** | 77% | Breakout & Retest |
| 4 | ICP/USDT | Altcoin | 0.1523 | 0.1461 | 0.1854 | 4.1% | **1:1.37** | 77% | Double Bottom |
| 5 | AVAX/USDT | Altcoin | 24.50 | 23.20 | 28.50 | 5.3% | **1:1.20** | 77% | Support Bounce |
| 6 | FET/USDT | Altcoin | 0.0922 | 0.0881 | 0.1080 | 4.4% | **1:0.84** | 77% | Accumulation Breakout |
| 7 | WIF/USDT | Memecoin | 1.42 | 1.35 | 1.68 | 4.9% | **1:0.80** | 77% | RSI Oversold |
| 8 | PEPE/USDT | Memecoin | 0.00000364 | 0.00000349 | 0.00000401 | 4.1% | **1:0.53** | 77% | Meme Hype Breakout |
| 9 | BONK/USDT | Memecoin | 0.00000194 | 0.00000185 | 0.00000225 | 4.6% | **1:0.50** | 77% | Volume Spike |
| 10 | STORJ/USDT | Altcoin | 0.0298 | 0.0276 | 0.0353 | 7.4% | **1:0.50** | 77% | Support Bounce |

> **Hinweis:** Alle Signale sind **LONG only**, **Confidence ≥ 75%**, **ausschließlich Crypto** (keine Aktien/Forex/Edelmetalle).

---

## 🔁 WIEDERAUFNAHME / NEUSTART (Quick-Start)

### Alles starten (3 Befehle):
```bash
cd C:\Users\goepf\Desktop\Omniroute-Test

# 1. Background Trading Engine starten (läuft dauerhaft)
python continuous_trading_engine.py > trader_engine.log 2>&1 &

# 2. Dashboard Server starten (Port 8765)
python dashboard_server.py > dashboard.log 2>&1 &

# 3. Einmaliger Intensive Scan + Reports (optional, bei Bedarf)
python run_intensive_crypto_analysis.py
```

### Einzelne Exporte neu erzeugen:
```bash
python export_trading_signals.py   # → CSV + JSON
```

### Logs prüfen:
```bash
tail -f trader_engine.log          # Engine-Activity
tail -f dashboard.log              # Webserver-Requests
```

### Dashboard im Browser öffnen:
- **PC:** `http://localhost:8765/crypto_dashboard_v2.html`
- **Handy (WLAN):** `http://192.168.178.81:8765/crypto_dashboard_v2.html`

---

## 🔌 EXTERNE ABHÄNGIGKEITEN & ZUGRIFFE

| Service | Zweck | Config |
|---------|-------|--------|
| **Binance API** (`api.binance.com`) | OHLCV-Daten, 24h Ticker, Klines (Public, kein Key nötig) | In `asset_scanner.py` & Dashboard JS hardcoded |
| **NTFY.sh** (`ntfy.sh/trader-signals-7bbb5583`) | Push-Benachrichtigungen (HTTPS POST) | In `continuous_trading_engine.py` & `ntfy_notifier.py` |
| **yfinance** | Fallback für Non-Crypto Assets (nicht aktiv genutzt) | `asset_scanner.py` |
| **CCXT** | Binance REST/WebSocket via CCXT Library | `asset_scanner.py` |

> **Keine API-Keys erforderlich** – alles Public Endpoints.

---

## ⚙️ KONFIGURATIONSPUNKTE (falls Anpassung nötig)

| Parameter | Datei | Default | Empfehlung |
|-----------|-------|---------|------------|
| Scan-Intervall | `continuous_trading_engine.py` | 900s (15 Min) | 300–1800s |
| Confidence-Threshold | `signal_consensus.py` / `export_trading_signals.py` | 0.75 (75%) | 0.70–0.85 |
| Min Votes | `signal_consensus.py` | 1 | 1–3 |
| Altcoin-Limit | `asset_scanner.py` | 40 | 30–60 |
| Memecoin-Limit | `asset_scanner.py` | 20 | 10–30 |
| Dashboard Port | `dashboard_server.py` | 8765 | Beliebig freier Port |
| Auto-Refresh | `crypto_dashboard_v2.html` | 30000ms | 15000–60000ms |

---

## 🐛 BEKANNTE ISSUES / OFFENE PUNKTE

1. **Dashboard-Port-Konflikte** – Windows blockiert Ports manchmal kurz nach Prozess-Ende (`TIME_WAIT`). Fix: `ReusableTCPServer` mit `allow_reuse_address = True` (bereits implementiert).
2. **Memecoin-Volumen in Reports** – Teilweise implausible 24h-Volumen (API liefert Quote-Volume, nicht Base). In `coin_analyzer.py` simuliert.
3. **Rugpull-Score** – Simuliert (8/10), nicht on-chain verifiziert. Platzhalter in `coin_analyzer.py`.
4. **Signal-Deduplizierung** – Key auf exaktem Entry-Preis → kleine Preisänderungen umgehen Dedup. Verbesserung: Toleranz-Band.
5. **Engine loggt auch Non-Crypto** (TSLA, QCOM, etc.) – `continuous_trading_engine.py` scannt Full Universe. Filter auf Crypto-only in `run_intensive_crypto_analysis.py` vorhanden, aber Engine nicht angepasst.

---

## 📝 NÄCHSTE LOGISCHE SCHRITTE (Roadmap)

- [ ] **Engine auf Crypto-only filtern** (Altcoins + Memecoins only) in `continuous_trading_engine.py`
- [ ] **On-Chain Metriken** (TVL, Holder, Unlocks) via DefiLlama / CoinGecko API in `coin_analyzer.py` integrieren
- [ ] **Alert-Regeln** im Dashboard (z.B. "Notify wenn Score > 80 & Vol > 3x") – lokal via Service Worker oder ntfy
- [ ] **Backtest-Visualisierung** im Dashboard (Equity Curve, Win/Loss pro Coin)
- [ ] **Multi-Exchange Support** (Bybit, OKX, KuCoin) via CCXT in `asset_scanner.py`
- [ ] **Docker-Container** für Deployment (Engine + Dashboard + Redis Cache)

---

## 🔐 SICHERHEIT & DATENSCHUTZ

- **Keine privaten Keys, Seeds, API-Secrets** im Repo
- **Nur Public APIs** (Binance, NTFY) – kein Account-Zugriff
- **Lokal only** – Dashboard bindet an `0.0.0.0:8765` (LAN), keine Cloud
- **Datenverarbeitung** – Nur Markt-Daten (OHLCV), keine User-Daten

---

## 📌 QUICK-REFERENZ: WICHTIGSTE BEFEHLE AUF EINEN BLICK

```bash
# Projekt-Root
cd C:\Users\goepf\Desktop\Omniroute-Test

# Engine starten (Background)
python continuous_trading_engine.py > trader_engine.log 2>&1 &

# Dashboard starten (Background)
python dashboard_server.py > dashboard.log 2>&1 &

# Intensive Analyse einmalig laufen lassen
python run_intensive_crypto_analysis.py

# Trading-Signale exportieren (CSV/JSON)
python export_trading_signals.py

# Logs live verfolgen
tail -f trader_engine.log
tail -f dashboard.log

# Prozesse killen
pkill -f continuous_trading_engine.py
pkill -f dashboard_server.py

# Dashboard-URLs
# PC:    http://localhost:8765/crypto_dashboard_v2.html
# Handy: http://192.168.178.81:8765/crypto_dashboard_v2.html
# NTFY:  https://ntfy.sh/trader-signals-7bbb5583
```

---

## 🎯 ZUSAMMENFASSUNG: WAS DAS SYSTEM JETZT KANN

1. **Intensive Crypto-Only Analyse** – 60 Coins (40 Alt + 20 Meme), Multi-Timeframe, Crypto-spezifische Pattern
2. **Professionelle Reports** – Markdown, SOL-Template / Masterclass-Checklist, Fibonacci-Targets, CRV, Tokenomics
3. **Live Dashboard (Mobile)** – Ranking, Charts, KI-Score, Watchlist, Auto-Refresh, CSV-Export, PWA-fähig
4. **Automatisiertes Continuous Scanning** – 15min Intervall, NTFY Push-Alerts, Backtest-Tracking, Logging
5. **Platform-Ready Exporte** – CSV/JSON für TradingView, 3Commas, Cryptohopper, Gunbot, Hummingbot
6. **Zero-Config Deployment** – Python only, Public APIs, keine Keys, LAN-Zugriff für Handy

---

**ENDE PROJECT_STATE.md**  
*Diese Datei enthält den vollständigen Stand. Bei Wiederaufnahme: `cat PROJECT_STATE.md` lesen → Quick-Start Befehle ausführen → System läuft in < 30 Sekunden.*