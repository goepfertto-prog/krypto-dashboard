# Super Trader Engine - Projekt-Anleitung

## 📋 Überblick

**Super Trader Engine** ist ein automatisiertes Trading-Signal-System, das kontinuierlich 52 Assets über mehrere Zeitfenster und Assetklassen scannt, Pattern-basierte Signale generiert und diese via NTFY.sh auf dein Smartphone schickt.

---

## 📂 Projekt-Struktur

```
Super_Trader_Engine/
├── cli.py                       # Haupteinstiegspunkt - Live Engine
├── engine_service.py            # Service-Wrapper mit Auto-Restart
├── asset_scanner.py             # Multi-Asset Daten-Fetcher
├── pattern_recognition.py       # Pattern-Detection (25+ Patterns)
├── signal_consensus.py          # Voting-System & Signal-Generierung
├── universal_data_fetcher.py    # Data-Fetcher (Crypto, Stock, Forex, Commodity)
├── ntfy_notifier.py             # NTFY.sh Benachrichtigungen
├── telegram_notifier.py         # Telegram-Integration (optional)
├── requirements.txt             # Python-Dependencies
├── config.env                   # Konfigurationsvorlage
├── start_engine.bat             # Windows Launcher
└── README.md                    # Basis-Dokumentation
```

---

## 🚀 Quick Start

### 1. Installation

```bash
# Dependencies installieren
pip install -r requirements.txt

# Oder einzeln:
pip install ccxt yfinance requests pandas pandas-ta numpy
```

### 2. Engine starten (mit NTFY)

```bash
# Auto-generierter NTFY-Channel
python cli.py start

# Oder mit spezifischem Channel
python cli.py start --ntfy-channel "mein-trader-channel"

# Oder mit Telegram statt NTFY
python cli.py start --telegram-token "BOT_TOKEN" --telegram-chat "CHAT_ID"
```

### 3. Auf Smartphone abonnieren

Die Engine zeigt die NTFY-URL:
```
https://ntfy.sh/trader-signals-XXXXXXXX
```

Öffne diese URL auf deinem Smartphone → "Subscribe"

---

## ⚙️ Konfiguration

### CLI-Argumente

```bash
python cli.py <command> [options]

Commands:
  start      - Starte kontinuierliche Engine
  test       - Teste Notifier-Verbindung
  once       - Führe einen einzelnen Scan durch

Options:
  --interval INT              Scan-Intervall in Sekunden (default: 900 = 15 min)
  --confidence FLOAT          Min. Confidence 0.0-1.0 (default: 0.75)
  --ntfy-channel STRING       NTFY.sh Channel (auto-gen wenn nicht angegeben)
  --telegram-token STRING     Telegram Bot Token
  --telegram-chat STRING      Telegram Chat/Channel ID
```

### Beispiele

```bash
# 5-Minuten Scans, 80% Confidence
python cli.py start --interval 300 --confidence 0.80

# Test-Modus: Nur ein Scan
python cli.py once

# Mit Auto-Restart Service
python engine_service.py --mode restart --max-restarts 999
```

---

## 🔄 Engine-Architektur

### 1. Asset Scanner (`asset_scanner.py`)

**Scannt 52 Assets:**
- **Crypto:** 30 Pairs (BTC, ETH, BNB, XRP, ADA, SOL, DOGE, AVAX, LINK, MATIC, ARB, OP, LTC, BCH, ETC, NEAR, UNI, APE, PEPE, SHIB, BLUR, SEI, SUI, APT, FTT, RENDER, ICP, ATOM, CRO, THETA)
  - Timeframes: 15 Minuten + 1 Stunde
- **Stocks:** 15 Top US Stocks (AAPL, GOOGL, NVDA, TSLA, META, JNJ, WMT, JPM, MA, DIS, PYPL, INTC, QCOM, ADBE, CRM)
  - Timeframe: Daily (1d)
- **Forex:** 5 Major Pairs (EUR/USD, GBP/USD, USD/JPY, USD/CHF, AUD/USD)
  - Timeframe: Daily (1d)
- **Commodities:** 2 (Gold XAUUSD, Silver XAGUSD)
  - Timeframe: Daily (1d)

### 2. Pattern Recognition (`pattern_recognition.py`)

**25+ Pattern-Erkennungsmethoden:**

**Traditionelle Patterns (1+ Vote zum Einschalten):**
- RSI Oversold/Overbought
- MACD Crossovers
- Moving Average Crossovers
- Bollinger Band Breaks
- Stochastic Signals
- Trend Continuation

**Reversal Patterns (2+ Votes notwendig wenn allein):**
- Double Top/Bottom
- Head & Shoulders
- Support/Resistance Breaks
- RSI Divergence
- MACD Bearish Divergence
- Uptrend/Downtrend Continuation
- Aggressive Long Reversal (RSI < 25)

**Market Regime Detection:**
- UPTREND: EMA(5) > EMA(20) > EMA(50)
- DOWNTREND: EMA(5) < EMA(20) < EMA(50)
- RANGING: Dazwischen

### 3. Signal Consensus (`signal_consensus.py`)

**Independent Dual-Direction Voting:**

Für jeden Asset/Timeframe:
1. Score alle LONG-Patterns unabhängig
2. Score alle SHORT-Patterns unabhängig
3. Return die Richtung mit mehr Votes
4. **Kein Konflikt:** Beide können gleichzeitig existieren auf verschiedenen Assets

**Voting-Logik:**
- Min Confidence: 0.75 (75%)
- Min Votes: 1 (traditionelle Pattern)
- Reversal Patterns: 2+ Votes wenn allein

**Risk Management (ATR-basiert):**
- Stop Loss: Entry ± (ATR × 1.5)
- Targets: 1:0.5, 1:1, 1:2.5 Risk:Reward

### 4. Notifier (`ntfy_notifier.py`, `telegram_notifier.py`)

**NTFY.sh (Standard):**
- Keine Registrierung
- Öffentlicher Channel
- Mobile Web + App Support
- Instant Push-Notifications

**Telegram (Optional):**
- Benötigt Bot Token + Chat ID
- Private Channel
- Formatierte HTML-Nachrichten

---

## 📊 Signal Output

Jeder Signal enthält:

```
📈 LONG | BTC/USDT | 1h @ 78%

Entry: 95234.50
Stop:  93891.25
Target: 98923.75

Confidence: 78.0%
Votes: 5
R:R Ratio: 1:2.50

Patterns: RSI_OVERSOLD, MACD_CROSSOVER
```

**Fields:**
- `direction`: LONG oder SHORT
- `symbol`: Asset (BTC/USDT, AAPL, EUR/USD, etc.)
- `timeframe`: 15m, 1h, oder 1d
- `entry`: Einstiegspreis
- `stop_loss`: Stop Loss Preis
- `target_1/2/3`: Take Profit Level
- `confidence`: Durchschnitts-Confidence (0.75-1.0)
- `num_votes`: Anzahl abstimmender Patterns
- `risk_reward_ratio`: Target/Stop Ratio
- `patterns_voted`: Liste der erkannten Patterns

---

## 🔧 Häufige Änderungen

### 1. Scan-Intervall ändern

```bash
# Jede 5 Minuten statt 15
python cli.py start --interval 300
```

### 2. Confidence-Threshold anheben

```bash
# Nur hochsichere Signals (80%)
python cli.py start --confidence 0.80
```

### 3. Neue Assets hinzufügen

**In `asset_scanner.py`:**
```python
CRYPTO_PAIRS = [
    # Bestehende...
    "NEW_COIN/USDT"  # Neue hinzufügen
]
```

### 4. Pattern-Confidence ändern

**In `pattern_recognition.py`:**
```python
def detect_rsi_oversold(self, df):
    # ...
    return {
        'type': 'RSI_OVERSOLD',
        'confidence': 0.75,  # Von 0.75 auf X ändern
        'is_reversal': False
    }
```

### 5. Neue Pattern hinzufügen

**In `pattern_recognition.py`:**
```python
def detect_meine_neue_pattern(self, df):
    # Deine Logic hier
    if condition:
        return {
            'type': 'MY_PATTERN',
            'confidence': 0.75,
            'is_reversal': False  # True wenn Reversal
        }
    return None
```

Dann in `find_all_patterns()` hinzufügen:
```python
patterns.extend(self.detect_meine_neue_pattern(df))
```

---

## 🚨 Fehlerbehandlung

### Engine stürzt ab
- Auto-Restart ist aktiv (engine_service.py)
- Logs in `trader_engine.log` checken
- Dependencies kontrollieren: `pip install -r requirements.txt`

### NTFY-Benachrichtigungen kommen nicht
```bash
# Test-Connection
python cli.py test

# Oder manuell:
curl -d "Test Message" https://ntfy.sh/trader-signals-XXXXXXXX
```

### Zu wenig/viele Signals
- Confidence erhöhen: `--confidence 0.80`
- Oder Voting-Logik in `signal_consensus.py` ändern

### Zu viele False Positives
- Reversal-Patterns mehr Confidence geben
- Min Votes erhöhen
- Trends-basierte Filter hinzufügen

---

## 📈 Performance-Tipps

1. **Weniger Assets = Schneller**
   - In `asset_scanner.py` CRYPTO_PAIRS reduzieren

2. **Höhere Confidence = Weniger Signals**
   - `--confidence 0.80` statt 0.75

3. **Längere Timeframes = Weniger Rauschen**
   - Crypto auf nur 1h (nicht 15m + 1h) setzen

4. **Spezifische Assetklassen**
   - Nur Crypto scannen, nicht Stocks/Forex/Commodities

---

## 🔐 Sicherheit

⚠️ **Wichtig:**
- `.env` Datei nicht committen (enthält Credentials)
- NTFY-Channel-Namen sind öffentlich → zufällig generiert
- Telegram Bot Token in .env, nicht in Code
- Yfinance/CCXT sind read-only (keine Ausführung von Trades)

---

## 📝 Logs

- `trader_engine.log`: Engine Output
- `engine_service.log`: Service Management Logs
- Console: Live Output (wenn Terminal offen)

---

## 🎯 Next Steps

1. **Live testen** - Engine beobachten für 2-3 Scans
2. **Signals prüfen** - Sind sie sinnvoll?
3. **Finetuning** - Confidence/Assets anpassen
4. **Monitoring** - Wie viele False Positives?
5. **Erweitern** - Neue Patterns/Assets/Features

---

## 📞 Support

Bei Fragen oder Problemen:
- Check `trader_engine.log`
- Teste mit `python cli.py once` (single scan)
- Verifying requirements: `pip list | grep -E "ccxt|yfinance|pandas|requests"`

---

**Version:** 1.0  
**Datum:** 2026-12-02  
**Status:** ✅ Live & Running
