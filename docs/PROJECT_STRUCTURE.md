# 📁 Project Structure - Super Trader Engine v1.0

**Vollständiger Überblick über alle Projekt-Dateien und deren Zweck**

---

## 🎯 Kern-Dateien (Aktiv)

### 🔴 **Kritisch - Engine**

| Datei | Größe | Zweck |
|-------|-------|--------|
| `cli.py` | 11 KB | **Haupteinstiegspunkt** - Kommandozeilen-Interface |
| `asset_scanner.py` | 13 KB | Multi-Asset Daten-Fetcher (Crypto, Stocks, Forex, Commodities) |
| `pattern_recognition.py` | 27 KB | 25+ Pattern-Detection-Methoden (RSI, MACD, Double Top, etc.) |
| `signal_consensus.py` | 15 KB | Voting-basierte Signal-Generierung mit Risk-Management |

### 🟡 **Wichtig - Support**

| Datei | Größe | Zweck |
|-------|-------|--------|
| `universal_data_fetcher.py` | 8 KB | Wrapper für yfinance & externe Datenquellen |
| `ntfy_notifier.py` | 5 KB | NTFY.sh Push-Benachrichtigungen (UTF-8 optimiert) |
| `telegram_notifier.py` | 5 KB | Telegram Bot Integration |
| `engine_service.py` | 5 KB | Service-Wrapper mit Auto-Restart Capability |

---

## 📚 Dokumentation (Lesen!)

| Datei | Zweck | Zielgruppe |
|-------|--------|-----------|
| `README.md` | 📖 Projekt-Überblick & Features | Alle |
| `INSTALL.md` | 🚀 Installation in 10 Minuten | Anfänger |
| `PROJECT_GUIDE.md` | 🔧 Technische Dokumentation | Entwickler |
| `DEPLOYMENT.md` | ☁️ Production Deployment (5 Optionen) | DevOps |
| `CONTRIBUTING.md` | 🤝 Contribution Guide & Code-Standards | Entwickler |
| `PROJECT_STRUCTURE.md` | 📁 Diese Datei | Alle |
| `SYSTEM_STATUS.md` | 📊 Status-Report & Test-Ergebnisse | Alle |
| `PROJEKTAUDIT.md` | ✅ Audit-Report & Vollständigkeit | Projekt-Manager |

---

## ⚙️ Konfiguration

| Datei | Zweck |
|-------|--------|
| `config.env` | Template für Umgebungsvariablen |
| `.env` | ⚠️ Lokale Credentials (Git-ignoriert) |
| `requirements.txt` | Python Dependencies |
| `.gitignore` | Git-Konfiguration für saubere Repos |

---

## 📦 Legacy (Deprecated)

**Verzeichnis:** `_legacy/`

Diese Dateien sind veraltet und werden **NICHT mehr verwendet**:

| Datei | Ersetzt durch | Status |
|-------|---------------|--------|
| `market_scanner.py` | `asset_scanner.py` | ❌ Veraltet |
| `signal_generator.py` | `signal_consensus.py` | ❌ Veraltet |
| `alpha_vantage_client.py` | `universal_data_fetcher.py` | ❌ Veraltet |
| `backtest_engine.py` | `pattern_recognition.py` | ❌ Veraltet |
| `super_trader_engine.py` | `cli.py` | ❌ Veraltet |
| `telegram_bot.py` | `telegram_notifier.py` | ❌ Veraltet |

**Siehe:** `_legacy/README.md` für Migration Guide

---

## 🚀 Launch-Dateien

| Datei | Plattform | Zweck |
|-------|----------|--------|
| `start_engine.bat` | Windows | Batch-Launcher |

---

## 📊 Logs (Auto-generiert)

Diese Dateien werden von der Engine automatisch erstellt:

```
trader_engine.log          # Haupte Log-Datei
engine_service.log         # Service-Wrapper Log
multi_asset_scan.log       # Scan-Ergebnisse
```

**Git-ignoriert:** Werden nicht ins Repository committed

---

## ❌ Nicht Relevant (Git-ignoriert)

| Datei | Grund |
|-------|-------|
| `FitnessApp.swift` | iOS App - Unrelated |
| `Info.plist` | iOS Config - Unrelated |
| `XCODE_SETUP_DEUTSCH.md` | iOS Setup - Unrelated |
| `AKTIENANALYSE_S&P500_26_NOV_2026.md` | Analyse-Dokument - Unrelated |

---

## 📋 Quick Start

### Installation
```bash
pip install -r requirements.txt
python cli.py test
python cli.py once
```

### Start
```bash
# Einfach
python cli.py start

# Mit Optionen
python cli.py start --confidence 0.80 --interval 300

# Mit Auto-Restart
python engine_service.py --mode restart
```

### Monitoring
```bash
tail -f trader_engine.log
```

---

## 🎯 Dateiübersicht nach Funktion

### 📥 Daten-Input
- `asset_scanner.py` - Markdaten fetchen
- `universal_data_fetcher.py` - Alternative Quellen

### 🔍 Analyse
- `pattern_recognition.py` - Pattern Detection (25+)
- `signal_consensus.py` - Signal-Voting & Scoring

### 📤 Output/Notifications
- `ntfy_notifier.py` - NTFY.sh Alerts
- `telegram_notifier.py` - Telegram Alerts

### 🎮 Control/Interface
- `cli.py` - Command-Line Interface
- `engine_service.py` - Service Management

---

## 📏 Dateigrößen Übersicht

```
27 KB  pattern_recognition.py    (Größte - komplexe Logik)
15 KB  signal_consensus.py
13 KB  asset_scanner.py
11 KB  cli.py
10 KB  super_trader_engine.py    (Legacy)
 8 KB  universal_data_fetcher.py
 7 KB  alpha_vantage_client.py   (Legacy)
 5 KB  ntfy_notifier.py
 5 KB  telegram_notifier.py
 5 KB  engine_service.py
 6 KB  signal_generator.py       (Legacy)
 4 KB  config.env
 4 KB  telegram_bot.py           (Legacy)
 3 KB  market_scanner.py         (Legacy)
```

**Total: ~140 KB Production Code** (ohne Legacy)

---

## ✅ Vollständigkeits-Checkliste

```
[✓] Kern-Engine funktioniert
[✓] Dokumentation vollständig
[✓] Installation simpel
[✓] Deployment dokumentiert
[✓] Contributing Guide vorhanden
[✓] Lizenz definiert
[✓] .gitignore konfiguriert
[✓] Legacy-Dateien organisiert
[✓] Logs funktionieren
[✓] Error-Handling implementiert

[ ] Unit Tests (optional)
[ ] CI/CD Pipeline (optional)
[ ] Docker Support (optional)
[ ] API Dokumentation (optional)
```

---

## 🔗 Navigation

**Ich bin neu hier, wo fange ich an?**
→ [INSTALL.md](INSTALL.md)

**Ich will deployen**
→ [DEPLOYMENT.md](DEPLOYMENT.md)

**Ich will Code beitragen**
→ [CONTRIBUTING.md](CONTRIBUTING.md)

**Ich will alles verstehen**
→ [PROJECT_GUIDE.md](PROJECT_GUIDE.md)

**Wie ist der Status?**
→ [SYSTEM_STATUS.md](SYSTEM_STATUS.md)

**Ist das Projekt vollständig?**
→ [PROJEKTAUDIT.md](PROJEKTAUDIT.md)

---

**Letzte Aktualisierung:** 2. Dezember 2026  
**Version:** v1.0  
**Status:** ✅ Production-Ready
