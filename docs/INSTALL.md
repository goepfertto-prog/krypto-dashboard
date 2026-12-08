# Installation Guide - Super Trader Engine v1.0

**Zielgruppe:** Anfänger bis Fortgeschrittene  
**Dauer:** ~10 Minuten  
**Betriebssysteme:** Windows, macOS, Linux

---

## Schritt 1: Anforderungen überprüfen

### Notwendig:
- **Python 3.9+** (Prüfen: `python --version`)
- **pip** (wird mit Python installiert)
- **Internet-Verbindung** (für API-Zugriff)

### Optional:
- Git (für Versionskontrolle)
- IDE (VS Code, PyCharm, etc.)

---

## Schritt 2: Python Installation

### Windows:
```bash
# Von https://www.python.org/downloads/ herunterladen
# WICHTIG: "Add Python to PATH" während Installation ankreuzen
python --version
```

### macOS:
```bash
# Mit Homebrew
brew install python3
python3 --version
```

### Linux (Ubuntu/Debian):
```bash
sudo apt update
sudo apt install python3 python3-pip
python3 --version
```

---

## Schritt 3: Projekt Setup

### 3.1 Repository klonen oder Dateien kopieren

**Mit Git:**
```bash
git clone <repository-url>
cd Super_Trader_Engine
```

**Oder Dateien manuell:**
```
Super_Trader_Engine/
├── cli.py
├── asset_scanner.py
├── pattern_recognition.py
├── signal_consensus.py
├── universal_data_fetcher.py
├── ntfy_notifier.py
├── telegram_notifier.py
├── requirements.txt
├── config.env
└── README.md
```

### 3.2 Virtual Environment erstellen (empfohlen)

```bash
# Virtual Environment erstellen
python -m venv venv

# Aktivieren:
# Windows:
venv\Scripts\activate

# macOS/Linux:
source venv/bin/activate
```

### 3.3 Dependencies installieren

```bash
pip install -r requirements.txt
```

**Output sollte sein:**
```
Successfully installed ccxt pandas numpy scipy requests ...
```

---

## Schritt 4: Konfiguration

### 4.1 Entweder NTFY (empfohlen für Anfänger) oder Telegram

#### Option A: NTFY (Einfach, keine Registrierung)

```bash
# Starten Sie die Engine direkt - Channel wird auto-generiert:
python cli.py start

# Output zeigt die NTFY-URL:
# Subscribe at: https://ntfy.sh/trader-signals-XXXXXXXX
```

Öffnen Sie diese URL auf Ihrem Smartphone → "Subscribe" klicken → Fertig!

#### Option B: Telegram (Benötigt Bot-Setup)

**Telegram Bot erstellen:**
1. Öffnen Sie Telegram
2. Suchen Sie `@BotFather`
3. Schreiben Sie `/newbot`
4. Folgen Sie den Anweisungen
5. BotFather gibt Ihnen einen **Token** (z.B. `123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11`)

**Chat-ID finden:**
1. Schreiben Sie dem Bot eine Nachricht
2. Öffnen Sie: `https://api.telegram.org/bot<TOKEN>/getUpdates` (TOKEN ersetzen)
3. Suchen Sie nach `"chat":{"id":` → Das ist Ihre Chat-ID

**.env erstellen:**
```bash
# Kopieren Sie config.env
cp config.env .env

# Bearbeiten Sie .env:
TELEGRAM_TOKEN=123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11
TELEGRAM_CHAT_ID=987654321
SCAN_INTERVAL_SECONDS=900
MIN_CONFIDENCE=0.75
```

**Starten mit Telegram:**
```bash
python cli.py start --telegram-token "YOUR_TOKEN" --telegram-chat "YOUR_CHAT_ID"
```

---

## Schritt 5: Engine testen

### Test 1: Einzelnen Scan durchführen

```bash
python cli.py once
```

**Erwartet:**
- Market Data wird gefetcht
- 50+ Assets werden gescannt
- Signals werden generiert

### Test 2: Notifier testen

```bash
python cli.py test
```

**Erwartet:**
- Verbindung wird getestet
- Eine Test-Nachricht wird gesendet

---

## Schritt 6: Engine starten

### Einfach (NTFY, auto-channel):
```bash
python cli.py start
```

### Mit Optionen:
```bash
# 5-Minuten Scan-Intervall statt 15 Min
python cli.py start --interval 300

# Höhere Confidence (nur sehr sichere Signals)
python cli.py start --confidence 0.85

# Spezifischer NTFY-Channel
python cli.py start --ntfy-channel "mein-trader"

# Mit Telegram
python cli.py start --telegram-token "TOKEN" --telegram-chat "CHAT_ID"
```

### Mit Service-Wrapper (Auto-Restart):
```bash
python engine_service.py --mode restart --max-restarts 999
```

---

## Schritt 7: Monitoring

### Logs anschauen (Live):
```bash
# Windows:
type trader_engine.log

# macOS/Linux:
tail -f trader_engine.log
```

### Signals überprüfen:
Öffnen Sie Ihren NTFY-Channel oder Telegram → Sie sollten Signals sehen

---

## 🎯 Troubleshooting

### "ModuleNotFoundError: No module named 'ccxt'"
```bash
# Dependencies neu installieren
pip install -r requirements.txt
```

### "NTFY-Verbindung fehlgeschlagen"
```bash
# Test durchführen
python cli.py test

# Oder manuell testen:
curl -d "Test" https://ntfy.sh/trader-signals-test123
```

### "Zu wenig/viele Signals"
```bash
# Confidence erhöhen (weniger Signals):
python cli.py start --confidence 0.85

# Confidence senken (mehr Signals):
python cli.py start --confidence 0.70
```

### "Engine stürzt ab"
```bash
# Mit Auto-Restart:
python engine_service.py --mode restart

# Oder Logs checken:
cat trader_engine.log | tail -50
```

### "Internet-Fehler"
- Prüfen Sie Ihre Internet-Verbindung
- Binance API könnte down sein (prüfen Sie deren Status)
- Versuchen Sie später nochmal

---

## ✅ Installation erfolgreich wenn:

- [x] `pip list` zeigt alle requirements.txt Pakete
- [x] `python cli.py test` erfolgreich ist
- [x] `python cli.py once` Signals generiert
- [x] NTFY-Channel oder Telegram erhält Test-Nachricht
- [x] `python cli.py start` läuft ohne Fehler

---

## 📝 Nächste Schritte

1. **Engine beobachten** - Laufen Sie sie 1 Stunde
2. **Signals prüfen** - Sind sie sinnvoll?
3. **Finetuning** - Confidence/Intervall anpassen
4. **Erweitern** - Neue Assets/Patterns hinzufügen

---

## 🆘 Support

Probleme?

1. Schauen Sie in `trader_engine.log`
2. Prüfen Sie die [README.md](README.md) für weitere Infos
3. Siehe [PROJECT_GUIDE.md](PROJECT_GUIDE.md) für detaillierte Doku

---

**Viel Erfolg beim Trading!** 🚀
