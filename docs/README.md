# 🚀 Super Trader Engine

**Live Market Scanner + Trading Signal Generator mit Telegram Alerts**

Automatische Erkennung von profitablen Trading-Patterns in Echtzeit. Basiert auf 7 bewährten technischen Patterns mit Backtesting-Validierung.

---

## 🎯 Features

### 📊 Pattern Recognition
- **Double Top/Bottom** - Reversal-Signale bei Widerstands-/Unterstützungsniveaus
- **Head & Shoulders** - Klassische Trend-Reversal Pattern
- **Support/Resistance Breaks** - Momentum-Ausbrüche
- **Triangle Formations** - Fortsetzungs-Patterns
- **Trend Continuation** - Höhere Highs & Lows (Uptrend) / Tiefere Highs & Lows (Downtrend)
- **RSI Divergence** - Bullish/Bearish Divergenzen
- **MACD Crossover** - Trend-Wechsel Signale

### 📈 Smart Signal Generation
- **Entry Price** - Aktuelle Marktpreis-Basis
- **Stop Loss** - Risk-Management basierend auf ATR
- **3 Target Levels** - Profit-Ziele (1:1, 1:2.5, 1:4 R:R)
- **Risk/Reward Ratio** - Automatisch berechnet
- **Confidence Score** - Basierend auf historischem Backtesting

### 📱 Telegram Integration
- **Push-Alerts** - Sofortige Benachrichtigung neuer Signals
- **Detaillierte Signal-Info**:
  ```
  📈 LONG 🟢
  
  BTC/USDT | 1h
  Pattern: DOUBLE_BOTTOM
  
  Entry: 42500.00
  Stop Loss: 41800.00
  Target 1: 42900.00
  Target 2: 43400.00
  Target 3: 44200.00
  
  Risk: 700 | Reward: 1700
  R:R Ratio: 2.43
  Confidence: 78.5%
  ```

### 🔄 Automated Backtesting
- **Win Rate Berechnung** für jeden Pattern-Typ
- **Confidence Score Optimierung** durch historische Performance
- **Profit Factor Analysis**
- **1 Jahr historische Daten**

---

## 🛠️ Installation

### 1. Python Dependencies installieren
```bash
pip install -r requirements.txt
```

### 2. Telegram Bot erstellen (falls noch nicht geschehen)

a) Öffne Telegram und suche **BotFather**
b) Schreib `/newbot`
c) Folge den Anweisungen (Bot-Name + Username)
d) BotFather gibt dir einen **Token**

e) Starte deinen Bot und schreib eine Nachricht
f) Öffne diese URL im Browser (Token einsetzen):
```
https://api.telegram.org/bot<TOKEN>/getUpdates
```
g) Suche nach `"chat":{"id":` → Das ist deine **Chat-ID**

### 3. Environment konfigurieren

Bearbeite `.env`:
```env
TELEGRAM_BOT_TOKEN=dein_bot_token_hier
TELEGRAM_CHAT_ID=deine_chat_id_hier
SCAN_INTERVAL=900          # Scan alle 15 Minuten (in Sekunden)
MIN_CONFIDENCE=0.65        # Minimum Confidence für Signals (65%)
BACKTEST_DAYS=365          # Backtesting mit 1 Jahr Daten
```

---

## 🚀 Verwendung

### Live-Modus starten (kontinuierliches Scanning)
```bash
python cli.py start
```
Das System scannt kontinuierlich alle 15 Minuten alle Märkte und sendet Alerts zu Telegram.

### Einzelnen Scan ausführen
```bash
python cli.py scan
```

### Spezifisches Trading-Pair analysieren
```bash
python cli.py analyze --symbol BTC/USDT --timeframe 1h --candles 200
```

### Backtesting ausführen
```bash
python cli.py backtest --days 30
```

### System testen
```bash
python cli.py test
```
Testet:
- ✅ Binance API Verbindung
- ✅ Markt-Datenfetch
- ✅ Pattern Recognition
- ✅ Telegram Connection

### Konfiguration anzeigen
```bash
python cli.py config
```

### Systeminformation
```bash
python cli.py info
```

---

## 📊 Analysierte Märkte

**Top 30 Crypto Pairs (nach Volume):**
- BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, ADA/USDT
- SOL/USDT, DOGE/USDT, AVAX/USDT, LINK/USDT, MATIC/USDT
- ARB/USDT, OP/USDT, LTC/USDT, BCH/USDT, ETC/USDT
- NEAR/USDT, UNI/USDT, APE/USDT, PEPE/USDT, SHIB/USDT
- BLUR/USDT, SEI/USDT, SUI/USDT, APT/USDT, FTT/USDT
- RENDER/USDT, ICP/USDT, ATOM/USDT, CRO/USDT, THETA/USDT

**Timeframes:**
- 15-Minuten Charts
- 1-Stunden Charts

---

## 🧠 Wie es funktioniert

### 1. Market Scanning
```
↓ Fetche Binance Live-Daten (15m + 1h)
↓ 30 Top Crypto Pairs
↓ 500 Kerzen pro Timeframe
```

### 2. Pattern Recognition
```
↓ Analysiere 7 verschiedene Patterns
↓ Berechne technische Indikatoren (RSI, MACD, Bollinger, ATR)
↓ Erkenne Muster
```

### 3. Backtesting
```
↓ Vergleiche mit 1 Jahr historischen Daten
↓ Berechne Win-Rate für jeden Pattern-Typ
↓ Optimiere Confidence-Scores
```

### 4. Signal Generation
```
↓ Entry = Aktuelle Marktpreis
↓ Stop Loss = ATR-basiert + Support/Resistance
↓ Targets = Risk/Reward Ratio (2.5:1)
↓ Confidence = Backtest-optimiert
```

### 5. Telegram Alert
```
↓ Sende detaillierte Signal-Info
↓ Entry/Stop/Targets
↓ Risk/Reward Metrics
↓ Confidence Level
```

---

## ⚙️ Konfiguration

### Scan Intervall ändern
In `.env`:
```env
SCAN_INTERVAL=600  # 10 Minuten statt 15
```

### Minimum Confidence erhöhen
In `.env`:
```env
MIN_CONFIDENCE=0.75  # Nur Signals mit >75% Confidence
```

### Mehr Pairs hinzufügen
In `market_scanner.py`, Methode `get_crypto_pairs()`:
```python
pairs = [
    'BTC/USDT', 'ETH/USDT', 
    'DEIN/NEUES/PAIR',  # Hier hinzufügen
    ...
]
```

---

## 📈 Signal Interpretation

### Entry Price
Der aktuelle Marktpreis, wo der Trade eingehen soll.

### Stop Loss
Preis, wo der Trade gestoppt wird, wenn die Vorhersage falsch ist.

### Targets
3 verschiedene Gewinn-Level:
- **Target 1**: Erste Gewinn-Mitnahme (1:1 Risk:Reward)
- **Target 2**: Zweite Gewinn-Mitnahme (1:2.5 R:R)
- **Target 3**: Volle Position-Schließung (1:4 R:R)

### Risk/Reward Ratio
Verhältnis zwischen potenziellem Verlust und Gewinn.
- **Minimum**: 1:2.5 (gutes Risiko-Management)
- **Besser**: 1:3+

### Confidence
Prozentuale Wahrscheinlichkeit basierend auf historischen Backtests.
- **🟢 >75%**: Sehr zuverlässiges Signal
- **🟡 70-75%**: Zuverlässiges Signal
- **🟠 65-70%**: Akzeptables Signal

---

## 📋 Logs

Alle Aktionen werden geloggt:
```
trader.log  - Datei-Log (persistent)
Console     - Live-Output
```

Beispiel Log-Output:
```
2026-12-01 21:00:55 - INFO - 🚀 Initializing Super Trader Engine...
2026-12-01 21:00:56 - INFO - ✓ Telegram Bot connected: @omniroute_trader_bot
2026-12-01 21:00:58 - INFO - 📊 Running initial backtesting...
2026-12-01 21:01:05 - INFO - ✓ Backtesting complete: 7 patterns analyzed
2026-12-01 21:01:05 - INFO - ✅ Super Trader Engine ready!
```

---

## 🔧 Troubleshooting

### "Telegram connection failed"
- Bot-Token korrekt in `.env`?
- Chat-ID korrekt in `.env`?
- Internet-Verbindung OK?

### "Could not fetch data"
- Binance API down?
- Rate-Limit erreicht? (System hat Auto-Retry)
- Trading-Pair existiert nicht?

### "No patterns detected"
- Zu kurze Datenhistorie? (Braucht mind. 50 Kerzen)
- Patterns zu selten auf diesem Pair?
- Confidence-Level zu hoch?

### "No signals generated"
- Confidence-Score unter MIN_CONFIDENCE?
- Backtest-Performance des Patterns zu schlecht?
- Risk/Reward Ratio nicht erfüllt?

---

## 📞 Support

Logs checken:
```bash
tail -f trader.log
```

System testen:
```bash
python cli.py test
```

Spezifisches Pair analysieren:
```bash
python cli.py analyze --symbol BTC/USDT --timeframe 1h
```

---

## ⚠️ Disclaimer

**Dies ist ein Trading-Tool, keine Finanzberatung.**

- Use at your own risk
- Backtesting != Garantierte Zukunfts-Performance
- Immer Risk-Management nutzen
- Niemals mehr risiken als du verlieren kannst
- Paper Trading vor Live-Trading empfohlen

---

## 📌 Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   CLI Interface                         │
│                   (cli.py)                              │
└────────────────────┬────────────────────────────────────┘
                     │
        ┌────────────┼────────────┐
        ↓            ↓            ↓
┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│   Scanner    │ │  Recognizer  │ │  Generator   │
│  (Binance)   │ │  (Patterns)  │ │  (Signals)   │
└──────────────┘ └──────────────┘ └──────────────┘
        ↓            ↓            ↓
        └────────────┼────────────┘
                     ↓
            ┌─────────────────────┐
            │  Backtest Engine    │
            │ (Confidence Score)  │
            └────────────────────┘
                     ↓
            ┌─────────────────────┐
            │  Telegram Bot       │
            │  (Push Alerts)      │
            └────────────────────┘
```

---

**Made with 🚀 for traders who want to focus on strategy, not data.**
