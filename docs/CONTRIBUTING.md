# Contributing Guide - Super Trader Engine

Dankeschön, dass Sie zum Super Trader Engine Projekt beitragen! 🙏

---

## 🤝 Wie können Sie beitragen?

### 1. Bug Reports
Haben Sie einen Bug gefunden?

- Öffnen Sie ein Issue mit Titel: `[BUG] Kurzbeschreibung`
- Beschreiben Sie die Schritte zum Reproduzieren
- Logs (`trader_engine.log`) hinzufügen

**Beispiel:**
```
[BUG] NTFY-Verbindung schlägt mit Timeout fehl

Schritte:
1. python cli.py start
2. Warte auf ersten Scan
3. Engine schlägt mit Timeout fehl

Logs:
ERROR: Failed to send NTFY: timeout
```

### 2. Feature Requests
Neue Idee?

- Öffnen Sie ein Issue mit Titel: `[FEATURE] Kurzbeschreibung`
- Beschreiben Sie den Nutzen
- Geben Sie Code-Beispiele wenn möglich

**Beispiel:**
```
[FEATURE] Support für Discord Benachrichtigungen

Nutzen: Discord ist beliebter als Telegram
Beispiel:
  python cli.py start --discord-token "TOKEN"
```

### 3. Code Improvements
Wollen Sie Code verbessern?

- Machen Sie einen Fork
- Erstellen Sie einen Feature Branch: `git checkout -b feature/meine-verbesserung`
- Committen Sie Ihre Änderungen
- Erstellen Sie einen Pull Request

---

## 🛠️ Entwicklungs-Setup

### 1. Repository klonen
```bash
git clone <repository-url>
cd Super_Trader_Engine
```

### 2. Virtual Environment
```bash
python -m venv venv
source venv/bin/activate  # macOS/Linux
# oder
venv\Scripts\activate  # Windows
```

### 3. Development Dependencies
```bash
pip install -r requirements.txt
pip install pytest pytest-cov black flake8  # Testing & Linting
```

### 4. Pre-Commit Hooks (optional)
```bash
pip install pre-commit
pre-commit install
```

---

## 📋 Code Style

### Python Style Guide (PEP 8)

```python
# ✅ GUT
def calculate_rsi(df, period=14):
    """Calculate RSI indicator."""
    delta = df['close'].diff()
    # ...
    return rsi

# ❌ SCHLECHT
def calc_rsi(df,period=14):
    """Calculate RSI"""
    d=df['close'].diff()
    # ...
    return rsi
```

### Linting
```bash
# Code überprüfen
flake8 cli.py asset_scanner.py

# Auto-formatieren
black cli.py asset_scanner.py
```

---

## 🧪 Tests hinzufügen

### Test-Struktur
```
tests/
├── __init__.py
├── test_asset_scanner.py
├── test_pattern_recognition.py
├── test_signal_consensus.py
└── test_notifiers.py
```

### Test-Beispiel
```python
# tests/test_pattern_recognition.py
import pytest
from pattern_recognition import PatternRecognizer

def test_detect_rsi_oversold():
    """Test RSI Oversold detection."""
    recognizer = PatternRecognizer()
    
    # Mock data
    df = create_mock_dataframe()
    
    # Test
    result = recognizer.detect_rsi_oversold(df)
    
    assert result is not None
    assert result['type'] == 'RSI_OVERSOLD'
    assert 0 <= result['confidence'] <= 1.0
```

### Tests ausführen
```bash
pytest tests/
pytest tests/ --cov=.  # Mit Coverage
```

---

## 📝 Git Workflow

### 1. Feature Branch erstellen
```bash
git checkout -b feature/neue-pattern
```

### 2. Code schreiben & Commits
```bash
git add pattern_recognition.py
git commit -m "Add Ichimoku Cloud pattern detection"
```

### Commit Message Format:
```
<type>: <subject>

<body>

<footer>
```

**Types:**
- `feat:` Neue Feature
- `fix:` Bug Fix
- `docs:` Dokumentation
- `style:` Code Style (keine Logik-Änderung)
- `refactor:` Code Umstrukturierung
- `perf:` Performance-Verbesserung
- `test:` Tests hinzufügen

**Beispiele:**
```
feat: Add Ichimoku Cloud pattern

- Implementiere Ichimoku Cloud Berechnung
- Confidence: 0.72
- Is Reversal: False

Closes #42
```

```
fix: Fix NTFY encoding issue with emojis

Fixes UTF-8 encoding problems in NTFY headers
```

### 3. Pull Request erstellen

**PR Title:**
```
[FEATURE] Add Ichimoku Cloud Pattern
```

**PR Description:**
```markdown
## Beschreibung
Fügt Ichimoku Cloud Pattern zur Pattern Recognition hinzu.

## Änderungen
- Neue Methode `detect_ichimoku_cloud()` in `pattern_recognition.py`
- Confidence Score: 0.72
- Ist Reversal Pattern: Nein

## Testing
- [ ] Manuell getestet mit BTC/USDT 1h
- [ ] Unit Tests hinzugefügt (`test_ichimoku_cloud()`)
- [ ] Keine Breaking Changes

## Checklist
- [x] Code folgt PEP 8 Style Guide
- [x] Tests geschrieben
- [x] Dokumentation aktualisiert
- [x] Keine Debug-Statements im Code
```

---

## 📚 Code Documentation

### Docstring Format
```python
def detect_ichimoku_cloud(self, df: pd.DataFrame) -> Dict:
    """
    Detect Ichimoku Cloud pattern.
    
    Args:
        df: DataFrame mit OHLCV Daten
        
    Returns:
        Dict mit 'type', 'confidence', 'is_reversal' wenn Pattern gefunden
        None wenn kein Pattern
        
    Example:
        >>> recognizer = PatternRecognizer()
        >>> result = recognizer.detect_ichimoku_cloud(df)
        >>> print(result['confidence'])
        0.78
    """
    pass
```

### Kommentare
```python
# ✅ GUT - Erklärt WARUM
# RSI unter 30 deutet auf Überverkauftheit hin, daher LONG Signal
if rsi < 30:
    return 'LONG'

# ❌ SCHLECHT - Erklärt WAS (ist bereits klar)
# Check if RSI is less than 30
if rsi < 30:
    return 'LONG'
```

---

## 🚀 Neue Feature hinzufügen

### Beispiel: Neues Pattern hinzufügen

#### 1. Code schreiben (`pattern_recognition.py`)
```python
def detect_ichimoku_cloud(self, df: pd.DataFrame) -> List[Dict]:
    """Detect Ichimoku Cloud pattern."""
    if len(df) < 52:  # Ichimoku braucht 52 Kerzen
        return []
    
    # Berechne Ichimoku-Komponenten
    high_9 = df['high'].rolling(9).max()
    low_9 = df['low'].rolling(9).min()
    tenkan = (high_9 + low_9) / 2
    
    # ... weitere Logik
    
    patterns = []
    if condition_bullish:
        patterns.append({
            'type': 'ICHIMOKU_BULLISH',
            'confidence': 0.75,
            'is_reversal': False
        })
    
    return patterns
```

#### 2. In `find_all_patterns()` registrieren
```python
def find_all_patterns(self, df: pd.DataFrame) -> List[Dict]:
    patterns = []
    
    # ... andere patterns ...
    
    # Neue Pattern hinzufügen
    patterns.extend(self.detect_ichimoku_cloud(df))
    
    return patterns
```

#### 3. Test schreiben (`tests/test_pattern_recognition.py`)
```python
def test_detect_ichimoku_cloud_bullish():
    """Test Ichimoku Cloud bullish signal."""
    recognizer = PatternRecognizer()
    df = create_bullish_ichimoku_data()
    
    result = recognizer.detect_ichimoku_cloud(df)
    
    assert len(result) > 0
    assert result[0]['type'] == 'ICHIMOKU_BULLISH'
    assert result[0]['confidence'] >= 0.70
```

#### 4. Test ausführen
```bash
pytest tests/test_pattern_recognition.py::test_detect_ichimoku_cloud_bullish
```

#### 5. PR erstellen!

---

## 🐛 Häufige Fehler vermeiden

### ❌ Vergessen: Fehlende Rückgabewerte
```python
# FALSCH
def detect_pattern(self, df):
    if condition:
        return {'type': 'MY_PATTERN', 'confidence': 0.75}
    # Keine Rückgabe wenn nicht erfüllt → Rückgabewert ist None statt []
```

### ✅ Richtig
```python
def detect_pattern(self, df):
    if condition:
        return [{'type': 'MY_PATTERN', 'confidence': 0.75}]
    return []  # Explizit leere Liste
```

### ❌ Vergessen: Edge Cases
```python
# FALSCH - Was wenn df.shape[0] < period?
def detect_pattern(self, df, period=20):
    sma = df['close'].rolling(period).mean()  # IndexError wenn zu wenig Daten
```

### ✅ Richtig
```python
def detect_pattern(self, df, period=20):
    if len(df) < period:
        return []
    sma = df['close'].rolling(period).mean()
```

---

## 📈 Performance Considerations

### DataFrame Operationen optimieren
```python
# ❌ LANGSAM - For-Loop
for i in range(len(df)):
    if df['close'].iloc[i] > df['close'].iloc[i-1]:
        signals.append(True)

# ✅ SCHNELL - Vectorized
signals = df['close'] > df['close'].shift(1)
```

### Memory efficient
```python
# ❌ Alles laden
data = pd.read_csv('huge_file.csv')  # Kann RAM überlasten

# ✅ In Chunks
chunks = pd.read_csv('huge_file.csv', chunksize=10000)
for chunk in chunks:
    process_chunk(chunk)
```

---

## 📋 Review Checklist

Bevor Sie einen PR erstellen, überprüfen Sie:

- [ ] Code folgt PEP 8 Style Guide
- [ ] Tests geschrieben & alle bestanden
- [ ] Keine Debug-Statements (`print()`, `breakpoint()`)
- [ ] Keine hardcodierten Werte
- [ ] Docstrings für neue Funktionen
- [ ] Keine Breaking Changes für bestehende APIs
- [ ] README/Doku aktualisiert wenn nötig
- [ ] Git Commit Messages sind aussagekräftig

---

## 🎓 Nützliche Ressourcen

- [PEP 8 Style Guide](https://www.python.org/dev/peps/pep-0008/)
- [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html)
- [pytest Documentation](https://docs.pytest.org/)
- [Git Workflow](https://www.atlassian.com/git/tutorials/comparing-workflows/gitflow-workflow)

---

## 💬 Fragen?

- Erstellen Sie ein Discussion/Issue
- Kontaktieren Sie die Maintainer
- Lesen Sie die [README.md](README.md) & [PROJECT_GUIDE.md](PROJECT_GUIDE.md)

---

**Vielen Dank für Ihren Beitrag!** 🚀

Happy coding! 💻
