# Gmail Postfach-Agent

Was er macht:
  * Liest neue Mails im Posteingang (Inhalt wird gelesen, aber NICHT automatisch als gelesen markiert).
  * Vergibt ausschliesslich Labels, die in deinem Gmail-Konto schon existieren.
  * Laesst Mails im Posteingang, solange sie ungelesen sind oder gelesen aber ohne Label.
  * Nimmt Mails aus dem Posteingang, sobald sie gelesen UND mit einem Agent-Label versehen sind.
  * Erkennt Zahlungen, Abos, Verlängerungen und Kündigungsfristen aus dem Mailtext.
  * Erstellt täglich um 9:00 eine Zusammenfassung aller eingegangenen Mails, nach Absender priorisiert, mit Zahlungs- und Kündigungs-Hinweisen.

## Voraussetzungen

1. Google Cloud Console einrichten (einmalig):
   * Gehe zur [Google Cloud Console](https://console.cloud.google.com/).
   * Erstelle ein Projekt (oder nimm ein bestehendes).
   * Aktiviere die **Gmail API** (APIs & Services → Library → Gmail API → Enable).
   * Erstelle ein **OAuth 2.0 Client ID** (APIs & Services → Credentials → Create Credentials → OAuth client ID):
     - Anwendungstyp: **Desktop app**
     - Name: `Gmail Postfach Agent`
   * Lade die JSON-Datei herunter und speichere sie als `credentials.json` in diesem Ordner.

2. Abhängigkeiten installieren:
   ```bash
   cd gmail_monitor
   pip install -r requirements.txt
   ```

## Dateien

| Datei | Beschreibung |
|-------|-------------|
| `gmail_monitor.py` | Haupt-Deskript |
| `credentials.json` | OAuth-Client-ID (du legst sie an) |
| `token.pickle` | Gecachtes OAuth-Token (wird automatisch erstellt) |
| `monitor_state.json` | Zustands-Datenbank (Labels, verarbeitete Mails, Zeitstempel) |
| `postfach_summary_YYYYMMDD.txt` | Tageszusammenfassung (automatisch erstellt) |

## Security Notes

- `credentials.json` und `token.pickle` enthalten sensible Zugangsdaten – commite sie niemals.
- Füge diese Dateien zu `.gitignore` hinzu:
  ```
  credentials.json
  token.pickle
  monitor_state.json
  postfach_summary_*.txt
  ```

## Konfigurierbarkeiten

Editiere `gmail_monitor.py`, um folgende Werte anzupassen:

- `CHECK_INTERVAL` – Prüffrequenz in Sekunden (Standard: 15 min = 900)
- `DAILY_SUMMARY_HOUR` – Stunde für die Tageszusammenfassung (Standard: 9 = 9:00 AM)
- `LABEL_SCORE_THRESHOLD` – Mindestscore, damit ein Label vergeben wird (Standard: 2)
- `MAX_LABELS_PER_MAIL` – Maximale Labels pro Mail (Standard: 3)
- `PAYMENT_KEYWORDS` – Liste von Zahlungs-Wörtern
- `SUBSCRIPTION_KEYWORDS` – Liste von Abonnement/Vertrag-Wörtern

## Start

```bash
python gmail_monitor.py     # Dauerbetrieb: prüft alle 15 Minuten und macht Zusammenfassung um 9:00
python gmail_monitor.py --once   # Einmal-Durchlauf, dann beenden
python gmail_monitor.py --summary   # Sofortige Tageszusammenfassung erzeugen (ohne Dauermodus)
```

## Funktionsweise

### 1. Mail verarbeiten (immer, wenn er läuft)

- Er scannt alle Mails im Posteingang (`in:inbox -in:chats`), die er noch nicht verarbeitet hat.
- Für jede Mail analysiert er:
  - Absender (Name + Adresse)
  - Betreff
  - Textkörper (plain + fallback HTML)
  - Datum
  - Erkannte Schlüsselwörter (Zahlung, Abo, Termin, etc.)
  - Beträge und Datumsangaben
- Er sucht nach passenden Labels im Konto des Nutzers.
- Er trägt passende Labels auf (ohne das UNREAD-Label zu entfernen / die Mail also nicht als "gelesen" zu markieren).
- Die Mail bleibt im Posteingang, solange sie ungelesen ist oder gelesen aber **ohne** Label.
- Sobald die Mail von dir gelesen wurde UND sie hat ein Agent-Label → wird sie automatisch aus dem Posteingang genommen (INBOX-Label wird entfernt, aber die Agent-Labels bleiben erhalten).

### 2. Mails aus dem Posteingang entfernen (aufräumen)

- Wenn du eine Mail gelesen hast und sie ein Label trägt, das dieser Agent vergibt → wird sie automatisch aus dem Posteingang "verschoben".
- Ungelesene Mails bleiben im Posteingang (UNREAD Label bleibt erhalten).
- Gelesene Mails ohne Label bleiben im Posteingang.

### 3. Tageszusammenfassung

- Jeden Tag um 9:00 Uhr wird eine Zusammenfassung erstellt, falls seitdem neue Mails im Posteingang waren.
- Die Zusammenfassung listet Mails nach Absender priorisiert (Absender mit den meisten Mails zuerst).
- Enthält: Anzahl Mails, Zahlungshinweise, Abo/Kündigungs-Infos, Beträge, Fälligkeitsdaten.
- Die Datei landet im Ordner `gmail_monitor/` und heißt z.B. `postfach_summary_20261210.txt`.

## Erste Schritte

1. `credentials.json` in den Ordner legen.
2. Erstmal starten – ein Browser-Fenster öffnet sich für die OAuth-Autorisierung.
3. Der Agent speichert das Token in `token.pickle` – du musst das nur einmal tun.
4. Ab jetzt läuft er im Hintergrund (oder du startest ihn per `--once`).

## Troubleshooting

**Authentifizierung schlägt fehl:**
- `token.pickle` löschen und neu starten.
- `credentials.json` korrekt und Gmail API aktiviert.
- OAuth-Konsent-Bildschirm korrekt konfiguriert (Test-User bei Bedarf hinzufügen).

**Keine Mails gefunden:**
- Prüfe im Gmail Web-Interface, ob Mails im Posteingang sind.
- Keywords: `is:unread (Rechnung OR Abonnement OR fällig)`

**Labels werden nicht vergeben:**
- Stelle sicher, dass im Gmail-Konto Labels existieren, die mit den Schlüsselwörtern übereinstimmen (z.B. ein Label namens "Rechnung", "Abo", "Steuer").
- Die Labels müssen vom Nutzer selbst erstellt worden sein (Systemlabels wie "Inbox" werden ignoriert).

**Zusammenfassung schlägt fehl / Summary leer:**
- Der Agent benötigt die behebbaren Bugs aus Version 1.2 (2026-12-11) — sie sind bereits in `gmail_monitor.py` enthalten.
- Details: Changelog und Debugging-Bericht in `PROJECT.md` (Abschnitt 13 / 13b).

**Änderungen Version 1.2 (2026-12-11):**
- Neue Methode `_sender_display()` für die Zusammenfassung (Absender-Anzeige).
- Korrektur der Datumsberechnung in der Zusammenfassung (`internal_date` direkt verwenden).
- `deadlines` werden als ISO-Strings gespeichert (JSON-kompatibel).
- Label-Cache (`_labels_cache`, `_labels_fetched_at`) wird initialisiert.
- `_record_daily_emails()` gibt die E-Mail-Liste zurück.

## Lizenz

MIT
