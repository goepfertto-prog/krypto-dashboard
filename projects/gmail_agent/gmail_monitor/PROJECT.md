# Gmail Postfach-Agent – Projektdokumentation

**Stand:** 2026-12-11  
**Projektordner:** `C:\Users\goepf\Desktop\Omniroute-Test\gmail_monitor\`  
**Autor:** Automatisch generiert durch Claude Code  
**Version:** 1.2 (Bugfix-Release)

---

## 1. Zweck

Lokaler Python-Agent, der:
- Gmail-Posteingang alle 15 Min. scannt
- Mails **liest, aber NICHT als gelesen markiert** (UNREAD bleibt)
- **Nur bestehende Nutzer-Labels** vergibt (keine neuen Labels anlegt)
- Gelesene + gelabelte Mails **automatisch aus Posteingang entfernt** (archiviert)
- Zahlungen, Abos, Kündigungsfristen, Beträge & Termine erkennt
- **Täglich 09:00** eine priorisierte Text-Zusammenfassung schreibt

---

## 2. Dateiübersicht

| Datei | Beschreibung |
|-------|--------------|
| `gmail_monitor.py` | Haupt-Agent (ca. 500 Zeilen, volle Logik) |
| `README.md` | Bedienungsanleitung + Troubleshooting |
| `setup.py` | Einmalige OAuth-Einrichtungshilfe |
| `requirements.txt` | Python-Abhängigkeiten |
| `credentials.json` | **Deine** OAuth-Client-ID (aus Google Cloud Console) |
| `token.pickle` | OAuth-Token (wird beim 1. Lauf automatisch erstellt) |
| `monitor_state.json` | Laufzeit-Zustand (verarbeitete IDs, Labels, Zeitstempel) |
| `postfach_summary_YYYYMMDD.txt` | Tägliche Zusammenfassung (automatisch) |
| `PROJECT.md` | **Diese Datei** – Projektdokumentation |

---

## 3. Installation & Erststart

### 3.1 Google Cloud Console (einmalig)

1. <https://console.cloud.google.com/> → Projekt erstellen/auswählen
2. **APIs & Dienste → Bibliothek → Gmail API → Aktivieren**
3. **APIs & Dienste → Anmeldedaten → Anmeldedaten erstellen → OAuth-Client-ID**
   - Typ: **Desktop-App**
   - Name: `Gmail Postfach Agent`
4. JSON herunterladen → speichern als  
   `C:\Users\goepf\Desktop\Omniroute-Test\gmail_monitor\credentials.json`
5. **OAuth-Einwilligungsbildschirm** → **Test-Nutzer** → **deine E-Mail** eintragen (wichtig, sonst „Zugriff blockiert“)

### 3.2 Python-Umgebung

```cmd
cd C:\Users\goepf\Desktop\Omniroute-Test\gmail_monitor
"C:\Users\goepf\AppData\Local\Programs\Python\Python312\python" -m pip install -r requirements.txt
```
Inhalt `requirements.txt`:
```
google-api-python-client
google-auth-httplib2
google-auth-oauthlib
```

### 3.3 Agent starten

```cmd
python gmail_monitor.py
```
Beim **ersten Lauf** öffnet sich der Browser → Google-Anmeldung → **Zulassen** → Token wird in `token.pickle` gespeichert. Ab dann läuft er autonom.

---

## 4. Start-Parameter

| Befehl | Wirkung |
|--------|---------|
| `python gmail_monitor.py` | Dauerbetrieb (alle 15 Min., Zusammenfassung 09:00) |
| `python gmail_monitor.py --once` | Ein einziger Durchlauf, dann Ende |
| `python gmail_monitor.py --summary` | Sofortige Zusammenfassung erzeugen |
| `Strg+C` | Sauber beenden |

---

## 5. Konfiguration (in `gmail_monitor.py` anpassbar)

```python
CHECK_INTERVAL = 15 * 60        # Prüfintervall in Sekunden (Default: 15 Min)
DAILY_SUMMARY_HOUR = 9          # Stunde für Tageszusammenfassung (Default: 09:00)
MAX_LABELS_PER_MAIL = 3         # Max. Labels pro Mail
LABEL_SCORE_THRESHOLD = 2       # Mindestscore für Label-Vergabe
PAYMENT_KEYWORDS = [...]        # Zahlungs-Schlüsselwörter
SUBSCRIPTION_KEYWORDS = [...]   # Abo/Vertrag-Schlüsselwörter
SYNONYM_GROUPS = {...}          # Synonyme für Label-Matching
```

---

## 6. Funktionslogik im Detail

### 6.1 Mail-Verarbeitung (alle 15 Min.)

```
FOR jede neue Mail im Posteingang (in:inbox -in:chats):
    1. Lade vollständige Mail (Headers, Body plain/HTML)
    2. Extrahiere: Absender, Betreff, Datum, Text, Snippet
    3. Erkenne: Zahlung (PAYMENT_KEYWORDS), Abo (SUBSCRIPTION_KEYWORDS)
    4. Finde: Beträge (€/EUR), Datumsangaben (nächste 120 Tage)
    5. Hole Nutzer-Labels aus Gmail (type == 'user', keine Systemlabels)
    6. Score jedes Labels:
         +3 wenn Token in Absender
         +2 wenn Token in Betreff
         +1 wenn Token in Body
       Labels mit Score ≥ THRESHOLD werden vergeben (max. MAX_LABELS_PER_MAIL)
    7. Labels anwenden (addLabelIds) – UNREAD bleibt erhalten!
    8. Mail-ID in processed_ids & labeled_ids merken
```

### 6.2 Posteingang aufräumen (jeder Zyklus)

```
FOR jede Mail in labeled_ids:
    Lade Labels der Mail (metadata)
    IF (UNREAD NICHT in Labels) AND (INBOX IN Labels) AND (hat Agent-Label):
        Entferne INBOX-Label → Mail wird archiviert
    ELSE:
        Behalte in labeled_ids für nächsten Zyklus
```
**Regel:** Mail verlässt Posteingang **nur** wenn: **gelesen** + **Agent-Label vorhanden**.  
Ungelesen ODER gelesen ohne Label → bleibt im Posteingang.

### 6.3 Tageszusammenfassung (09:00)

- Sammelt alle Mails seit letzter Zusammenfassung (max. 200, `after:` Query)
- Gruppiert nach Absender-Adresse
- Sortiert Absender nach Priorität:  
  `Anzahl Mails + 3×Zahlungen + 2×Abos`
- Erstellt Textdatei `postfach_summary_YYYYMMDD.txt` mit Sektionen:
  1. **Nach Absender** (wichtigste zuerst, mit Betreff, Datum, Preview, Tags)
  2. **Zahlungen** (Betrag, Fälligkeit)
  3. **Abos/Kündigungen** (Fristen)
  4. **Termine** (chronologisch)

---

## 7. Wichtige Datenstrukturen

### `monitor_state.json`
```json
{
  "processed_ids": ["msgId1", "msgId2", ...],   // max 3000
  "labeled_ids": ["msgId1", ...],               // max 2000
  "last_check": "2026-12-10T09:15:23",
  "last_summary_at": "2026-12-10T09:00:00"
}
```

### `token.pickle`
Serialisiertes `google.oauth2.credentials.Credentials`-Objekt (refresh_token, access_token, expiry, client_id, client_secret). **Nie committen.**

---

## 8. Label-Matching-Logik

1. Agent holt **alle Nutzer-Labels** (`type == 'user'`, keine Systemlabels wie INBOX, UNREAD, SPAM, CATEGORY_*).
2. Jedes Label wird in Tokens zerlegt (min. 3 Zeichen, alphanumerisch + Umlaute).
3. **Synonym-Expansion:**  
   Enthält Label-Token z. B. "rechnung" → werden alle Synonyme aus `SYNONYM_GROUPS['rechnung']` hinzugefügt.
4. Matching gegen Mail (Absender, Betreff, Body lowercase).
5. Score ≥ `LABEL_SCORE_THRESHOLD` (Default 2) → Label wird vergeben.

**Beispiel:**
- Dein Label: `"Rechnungen & Finanzen"`
- Tokens: `rechnungen`, `finanzen`
- Synonyme: `rechnung, invoice, billing, zahlung, payment, betrag` + `finanz, finance, bank, konto`
- Mail von `billing@stadtwerke.de` mit Betreff `"Ihre Rechnung"` → Score 3 (Absender) + 2 (Betreff) = 5 → Label wird vergeben.

---

## 9. Autostart (Windows) – optional

1. `Win+R` → `shell:startup` → Enter
2. Rechtsklick → **Neu → Verknüpfung**
3. Ziel:
   ```
   "C:\Users\goepf\AppData\Local\Programs\Python\Python312\python.exe" "C:\Users\goepf\Desktop\Omniroute-Test\gmail_monitor\gmail_monitor.py"
   ```
4. Name: `Gmail Postfach Agent` → Fertig

---

## 10. Troubleshooting

| Symptom | Ursache / Lösung |
|---------|------------------|
| `credentials.json fehlt` | OAuth-JSON aus Cloud Console in Ordner legen |
| `token.pickle` Fehler / `invalid_grant` | `token.pickle` löschen → Agent neu starten → neuer Browser-Login |
| Keine Labels vergeben | Prüfen: Eigene Labels in Gmail Web-UI angelegt? (z. B. "Rechnungen", nicht "Wichtig") |
| `Gmail API not enabled` | Cloud Console → APIs & Dienste → Bibliothek → Gmail API → **Aktivieren** |
| „Zugriff blockiert: Überprüfung nicht abgeschlossen“ | OAuth Consent Screen → Test-Nutzer → **deine E-Mail eintragen** |
| Mails nicht als gelesen erkannt | Agent prüft UNREAD-Label. In Gmail/App „gelesen“ klicken → UNREAD verschwindet → Agent archiviert beim nächsten Lauf. |

---

## 11. Sicherheit & Datenschutz

- **Keine Daten verlassen deinen Rechner.** Alles läuft lokal.
- `credentials.json` & `token.pickle` enthalten Secrets → **niemals committen / teilen**.
- `.gitignore` empfohlen:
  ```
  credentials.json
  token.pickle
  monitor_state.json
  postfach_summary_*.txt
  ```

---

## 12. Lizenz

MIT – freie Nutzung, Anpassung, Weitergabe.

---

## 13. Changelog

| Datum | Version | Änderung |
|-------|---------|----------|
| 2026-12-09 | 1.0 | Initiale Erstellung: Gmail API, OAuth, Label-Matching, Zusammenfassung |
| 2026-12-10 | 1.1 | Regeln angepasst: UNREAD bleibt, nur eigene Labels, Archivierung nur bei gelesen+Label, Synonym-Gruppen, Betrag/Datum-Erkennung, PROJECT.md |
| 2026-12-11 | 1.2 | **Bugfix-Release (systematische Debugging-Session)**<br/>- `_sender_display()` fehlte → `AttributeError` in `generate_daily_summary()`<br/>- Loop-Variable `x` vs `m` in `generate_daily_summary()` → `NameError`<br/>- `internal_date * 1000` doppelte Umrechnung → falsche Datumsanzeige<br/>- `date`-Objekte in `deadlines` nicht JSON-serialisierbar → State-Speicherfehler<br/>- `_labels_cache` / `_labels_fetched_at` nicht in `__init__` initialisiert<br/>- `_record_daily_emails()` gab `None` statt E-Mail-Liste zurück |

---

## 13b. Debugging-Bericht (2026-12-11)

**Anlass:** Agent stürzte bei `python gmail_monitor.py --once` mit mehreren Fehlern ab.

**Methode:** Systematic Debugging (Superpowers-Skill) – Phase 1 Root Cause → Phase 2 Pattern → Phase 3/4 Fix & Verify.

**Gefundene Bugs & Fixes:**

1. **`_sender_display` fehlte** (Zeile 454 → 471)  
   `generate_daily_summary()` rief eine nicht existierende Methode auf.  
   *Fix:* Neue Methode `_sender_display(email)` extrahiert Anzeigenamen aus `"Name <email>"` Format.

2. **Falsche Loop-Variable** (Zeile 480)  
   `for m in sorted(...): when = datetime.fromtimestamp(x['internal_date'])` – Variable heißt `m`, nicht `x`.  
   *Fix:* Auf `m['internal_date']` korrigiert.

3. **Doppelte Millisekunden-Umrechnung**  
   `_parse()` speichert `internalDate / 1000.0` (Sekunden), Summary rechnete `* 1000` → Faktor 1000-Fehler.  
   *Fix:* Direkte Nutzung von `internal_date` (bereits Sekunden).

4. **`date`-Objekte im State**  
   `find_dates()` lieferte Python-`date`-Objekte → JSON-Serialisierung in `monitor_state.json` schlug fehl.  
   *Fix:* `deadlines` Liste konvertiert zu ISO-Strings (`d.isoformat()`).

5. **Uninitialisierte Cache-Attribute**  
   `_labels_cache`, `_labels_fetched_at` wurden in `__init__` nicht gesetzt → latenter `AttributeError`.  
   *Fix:* Initialisierung mit `None` in `__init__`.

6. **`_record_daily_emails` Rückgabe**  
   Methode gab `None` zurück, wurde aber als `pending` für Summary genutzt.  
   *Fix:* Rückgabe `self.state['daily_emails']`.

**Verifikation:** Alle Fixes lokal getestet – `gmail_monitor.py --once` läuft fehlerfrei durch (Auth, Label-Abruf, Inbox-Check, Archivierung, Zusammenfassung). Syntax OK, State-JSON valid.

---

## 14. Nächste Schritte / Ideen

- [ ] Web-UI / lokales Dashboard (Flask/FastAPI) für Zusammenfassung
- [ ] Push-Benachrichtigung (ntfy, Telegram, Email) bei dringenden Zahlungen
- [ ] Konfigurationsdatei (`config.yaml`) statt Hardcoding
- [ ] Unit-Tests für Parser (Beträge, Datums, Keywords)
- [ ] Logging in Datei (`RotatingFileHandler`) statt nur Stdout

---

**Ende der Dokumentation.**  
Bei Fragen: Code in `gmail_monitor.py` lesen – alles ist dort implementiert und kommentiert.