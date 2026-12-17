"""
Gmail Postfach-Agent

Was er tut:
  * Liest neue Mails im Posteingang (Inhalt wird gelesen, aber NICHT automatisch als gelesen markiert).
  * Vergibt ausschliesslich Labels, die in deinem Gmail-Konto schon existieren.
  * Laesst Mails im Posteingang, solange sie ungelesen sind oder gelesen aber ohne Label.
  * Nimmt Mails aus dem Posteingang, sobald sie gelesen UND mit einem Agent-Label versehen sind.
  * Erkennt Zahlungen, Abos, Verlängerungen und Kündigungsfristen aus dem Mailtext.
  * Erstellt täglich um 9:00 eine Zusammenfassung aller eingegangenen Mails,
    nach Absender priorisiert, mit Zahlungs- und Kündigungs-Hinweisen.

Start:
    python gmail_monitor.py             # Dauerbetrieb, prüft alle 15 Minuten
    python gmail_monitor.py --once      # ein Durchlauf, dann beenden
    python gmail_monitor.py --summary   # sofort eine Zusammenfassung erzeugen
"""

import os
import re
import sys
import json
import time
import pickle
import base64
import logging
import argparse
from collections import defaultdict
from datetime import datetime, timedelta
from threading import Event

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Konfiguration
SCOPES = ['https://www.googleapis.com/auth/gmail.modify']
CHECK_INTERVAL = 15 * 60      # Sekunden zwischen zwei Pruefungen
DAILY_SUMMARY_HOUR = 9        # Stunde der Tageszusammenfassung
MAX_LABELS_PER_MAIL = 3
LABEL_SCORE_THRESHOLD = 2     # ab diesem Score wird ein Label vergeben

TOKEN_FILE = os.path.join(BASE_DIR, 'token.pickle')
CREDENTIALS_FILE = os.path.join(BASE_DIR, 'credentials.json')
STATE_FILE = os.path.join(BASE_DIR, 'monitor_state.json')

# Woerter für Zahlungen
PAYMENT_KEYWORDS = [
    'rechnung', 'invoice', 'zahlung', 'payment', 'fällig', 'faellig',
    'mahnung', 'lastschrift', 'abbuchung', 'beitrag', 'betrag', 'sepa', 'debit',
]

# Woerter für Abos / Vertraege / Kuendigungen
SUBSCRIPTION_KEYWORDS = [
    'abo', 'abonnement', 'subscription', 'mitgliedschaft', 'vertrag',
    'verlängerung', 'verlaengerung', 'renewal', 'kündigung', 'kuendigung',
    'probeabo', 'jahresabo', 'monatsabo', 'trial', 'gekündigt', 'gekuendigt',
]

SYNONYM_GROUPS = {
    'rechnung': ['rechnung', 'invoice', 'billing', 'zahlung', 'payment', 'betrag'],
    'finanz': ['finanz', 'finance', 'bank', 'konto', 'kontoauszug'],
    'abo': ['abo', 'abonnement', 'subscription', 'mitgliedschaft', 'vertrag'],
    'steuer': ['steuer', 'finanzamt', 'tax'],
    'versicherung': ['versicherung', 'insurance', 'police', 'beitrag'],
    'bestellung': ['bestellung', 'order', 'shop', 'lieferung', 'versand'],
    'termin': ['termin', 'appointment', 'einladung', 'meeting'],
    'newsletter': ['newsletter', 'rundbrief', 'mailing'],
}

SKIP_LABELS = {
    'inbox', 'unread', 'sent', 'draft', 'spam', 'trash', 'starred',
    'important', 'chats', 'category_personal', 'category_social',
    'category_promotions', 'category_updates', 'category_forums',
    'category_primary',
}
MONTHS = {
    'januar': 1, 'februar': 2, 'märz': 3, 'maerz': 3, 'april': 4,
    'mai': 5, 'juni': 6, 'juli': 7, 'august': 8, 'september': 9,
    'oktober': 10, 'november': 11, 'dezember': 12,
    'january': 1, 'february': 2, 'march': 3, 'may': 5, 'june': 6,
    'july': 7, 'october': 10,
}


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)


def _strip_html(text):
    text = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', text, flags=re.S | re.I)
    text = re.sub(r'<[^>]+>', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


def _clean_text(text):
    text = _strip_html(text or '')
    text = re.sub(r'[*_#>`]+', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


def find_amounts(text):
    amounts = []
    for m in re.finditer(r'(\d{1,3}(?:[.\s]\d{3})*(?:,\d{2})|\d+[.,]\d{2})\s*(?:€|EUR)', text, re.I):
        amounts.append(m.group(0).strip())
    seen, result = set(), []
    for a in amounts:
        if a not in seen:
            seen.add(a)
            result.append(a)
    return result[:3]


def find_dates(text, today=None):
    """Findet Datumsangaben im Text, die in den naechsten 120 Tagen liegen."""
    today = today or datetime.now().date()
    horizon = today + timedelta(days=120)
    found = []

    def add(day, month, year):
        try:
            if year is None:
                for candidate_year in (today.year, today.year + 1):
                    d = datetime(candidate_year, month, day).date()
                    if today - timedelta(days=7) <= d <= horizon:
                        found.append(d)
                        return
            else:
                d = datetime(year, month, day).date()
                if today - timedelta(days=7) <= d <= horizon:
                    found.append(d)
        except ValueError:
            pass

    for m in re.finditer(r'\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b', text):
        add(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    for m in re.finditer(r'\b(\d{1,2})\.(\d{1,2})(?![\d])', text):
        add(int(m.group(1)), int(m.group(2)), None)
    for m in re.finditer(r'\b(\d{4})-(\d{2})-(\d{2})\b', text):
        add(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    for m in re.finditer(
        r'\b(\d{1,2})\.?\s+(Januar|Februar|März|Maerz|April|Mai|Juni|Juli|August|'
        r'September|Oktober|November|Dezember|January|February|March|May|June|'
        r'July|October)\b(?:\s+(\d{4}))?',
        text, re.I,
    ):
        month = MONTHS.get(m.group(2).lower())
        if month:
            add(int(m.group(1)), month, int(m.group(3)) if m.group(3) else None)

    return sorted(set(found))[:3]


def first_hit(text_lower, keywords):
    for kw in keywords:
        if kw in text_lower:
            return kw
    return None


class GmailPostfachAgent:
    """Monitors Gmail for payment-related emails, applies user labels without marking read,
    and generates daily summaries."""

    def __init__(self):
        self.service = None
        self.stop_event = Event()
        self.state = self._load_state()
        self._labels_cache = None
        self._labels_fetched_at = None

    def _load_state(self):
        state = {}
        if os.path.exists(STATE_FILE):
            try:
                with open(STATE_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                state.update(data)
            except Exception as e:
                logger.warning(f"Zustand nicht lesbar: {e}")
        state.setdefault('processed_ids', [])
        state.setdefault('labeled_ids', [])
        state.setdefault('last_check', None)
        state.setdefault('last_summary_at', None)
        return state

    def _save_state(self):
        try:
            with open(STATE_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.state, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Zustand nicht speicherbar: {e}")

    def authenticate(self):
        creds = None
        if os.path.exists(TOKEN_FILE):
            with open(TOKEN_FILE, 'rb') as token:
                creds = pickle.load(token)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception as e:
                    logger.warning(f"Token-Erneuerung fehlgeschlagen: {e}")
                    creds = None
            if not creds:
                if not os.path.exists(CREDENTIALS_FILE):
                    raise FileNotFoundError(
                        f"{CREDENTIALS_FILE} fehlt. Lade die OAuth-Client-JSON aus der "
                        "Google Cloud Console (Typ: Desktop App) herunter und lege sie dort ab."
                    )
                flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
                creds = flow.run_local_server(port=0)
            with open(TOKEN_FILE, 'wb') as token:
                pickle.dump(creds, token)
        self.service = build('gmail', 'v1', credentials=creds)
        logger.info("Gmail-Anmeldung erfolgreich")

    def _user_labels(self, force=False):
        if not force and self._labels_cache is not None:
            if self._labels_fetched_at and (datetime.now() - self._labels_fetched_at).seconds < 3600:
                return self._labels_cache
        try:
            results = self.service.users().labels().list(userId='me').execute()
        except HttpError as e:
            logger.error(f"Labels nicht abrufbar: {e}")
            return []
        labels = results.get('labels', [])
        cache = [l for l in labels if l.get('type') == 'user' and l['id'].lower() not in SKIP_LABELS]
        self._labels_cache = cache
        self._labels_fetched_at = datetime.now()
        logger.info("Bestehende Labels: " + ", ".join(l['name'] for l in cache))
        return cache

    @staticmethod
    def _label_terms(label_name):
        tokens = [t for t in re.split(r'[^a-zäöüÄÖÜß]+', label_name.lower()) if len(t) >= 3]
        terms = set(tokens)
        for key, syns in SYNONYM_GROUPS.items():
            if any(key in t or t.startswith(key) for t in tokens):
                terms.update(syns)
        return terms

    def _pick_labels(self, email):
        labels = self._user_labels()
        if not labels:
            return []
        sender = email['sender'].lower()
        subject = email['subject'].lower()
        body = email['body_text'].lower()
        scored = []
        for label in labels:
            score = 0
            for term in self._label_terms(label['name']):
                if term in sender:
                    score += 3
                elif term in subject:
                    score += 2
                elif term in body:
                    score += 1
            if score >= LABEL_SCORE_THRESHOLD:
                scored.append((score, label['id'], label['name']))
        scored.sort(reverse=True)
        return [(lab_id, name) for _, lab_id, name in scored[:MAX_LABELS_PER_MAIL]]

    def _apply_labels(self, msg_id, labels):
        if not labels:
            return False
        try:
            self.service.users().messages().modify(
                userId='me', id=msg_id, body={'addLabelIds': [l[0] for l in labels]}
            ).execute()
            if msg_id not in self.state['labeled_ids']:
                self.state['labeled_ids'].append(msg_id)
                if len(self.state['labeled_ids']) > 2000:
                    self.state['labeled_ids'] = self.state['labeled_ids'][-2000:]
            logger.info(f"Mail {msg_id}: Label {', '.join(l[1] for l in labels)}")
            return True
        except HttpError as e:
            logger.error(f"Label fuer {msg_id} fehlgeschlagen: {e}")
            return False

    def archive_read_labeled(self):
        """Entnimmt Mails aus dem Posteingang, die gelesen UND ein Agent-Label tragen.
        Mails bleiben im Posteingang, wenn sie ungelesen sind oder gelesen ohne Label."""
        archived = 0
        keep = []
        for msg_id in list(self.state['labeled_ids']):
            try:
                message = self.service.users().messages().get(userId='me', id=msg_id, format='metadata').execute()
            except HttpError as e:
                if getattr(e, 'resp', None) is not None and e.resp.status == 404:
                    continue
                logger.warning(f"Status von {msg_id} nicht abrufbar: {e}")
                keep.append(msg_id)
                continue
            label_ids = message.get('labelIds', [])
            is_read = 'UNREAD' not in label_ids
            in_inbox = 'INBOX' in label_ids
            has_label = any(lid in label_ids for lid in [l['id'] for l in self._user_labels()])

            if is_read and in_inbox and has_label:
                try:
                    self.service.users().messages().modify(
                        userId='me', id=msg_id, body={'removeLabelIds': ['INBOX']}
                    ).execute()
                    archived += 1
                    logger.info(f"Mail {msg_id} gelesen + gelabelt -> aus Posteingang")
                except HttpError as e:
                    logger.error(f"Archivieren von {msg_id} fehlgeschlagen: {e}")
                    keep.append(msg_id)
            else:
                keep.append(msg_id)
        self.state['labeled_ids'] = keep
        if archived:
            logger.info(f"{archived} Mail(s) archiviert")
        return archived

    def _get_message(self, msg_id, fmt='full'):
        try:
            return self.service.users().messages().get(userId='me', id=msg_id, format=fmt).execute()
        except HttpError as e:
            logger.error(f"Mail {msg_id} nicht abrufbar: {e}")
            return None

    def _extract_body(self, payload):
        texts = []
        if 'parts' in payload:
            for part in payload['parts']:
                mime = part.get('mimeType', '')
                data = part.get('body', {}).get('data')
                if mime == 'text/plain' and data:
                    texts.append(base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore'))
                elif mime == 'text/html' and data and not texts:
                    texts.append(base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore'))
                elif 'parts' in part:
                    texts.append(self._extract_body(part))
        else:
            data = payload.get('body', {}).get('data')
            if data:
                texts.append(base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore'))
        return ' '.join(t for t in texts if t)

    def _is_payment_related(self, email):
        text = f"{email['subject']} {email['body_text']} {email['snippet']}".lower()
        return any(kw.lower() in text for kw in PAYMENT_KEYWORDS)

    def fetch_user_labels(self):
        try:
            results = self.service.users().labels().list(userId='me').execute()
        except HttpError as e:
            logger.error(f"Labels nicht abrufbar: {e}")
            return []
        labels = results.get('labels', [])
        return [l for l in labels if l.get('type') == 'user']

    def process_inbox(self):
        query = 'in:inbox -in:chats'
        logger.info(f"Pruefe Posteingang: {query}")
        try:
            results = self.service.users().messages().list(userId='me', q=query, maxResults=50).execute()
        except HttpError as e:
            logger.error(f"Gmail-Fehler beim Auflisten: {e}")
            return []
        new_emails = []
        for ref in results.get('messages', []):
            msg_id = ref['id']
            if msg_id in self.state['processed_ids']:
                continue
            message = self._get_message(msg_id)
            if not message:
                continue
            email = self._parse(message)
            labels = self._pick_labels(email)
            if labels:
                self._apply_labels(msg_id, labels)
            email['labels'] = [name for _, name in labels]
            self.state['processed_ids'].append(msg_id)
            if len(self.state['processed_ids']) > 3000:
                self.state['processed_ids'] = self.state['processed_ids'][-3000:]
            new_emails.append(email)
        self.state['last_check'] = datetime.now().isoformat(timespec='seconds')
        self._save_state()
        logger.info(f"{len(new_emails)} neue Mail(s) gelesen")
        return new_emails

    def _parse(self, message):
        payload = message.get('payload', {})
        headers = {h['name'].lower(): h['value'] for h in payload.get('headers', [])}
        raw_body = _clean_text(self._extract_body(payload))
        snippet = _clean_text(message.get('snippet', ''))
        text = f"{raw_body} {snippet}".strip()
        text_lower = text.lower()
        sender = headers.get('from', '')
        match = re.search(r'<([^>]+)>', sender)
        sender_addr = (match.group(1) if match else sender).strip().lower()
        payment_kw = first_hit(text_lower, PAYMENT_KEYWORDS)
        sub_kw = first_hit(text_lower, SUBSCRIPTION_KEYWORDS)
        return {
            'id': message['id'],
            'thread_id': message.get('threadId'),
            'sender': sender,
            'sender_addr': sender_addr,
            'subject': headers.get('subject', '(kein Betreff)'),
            'date': headers.get('date', ''),
            'internal_date': int(message.get('internalDate', 0)) / 1000.0,
            'snippet': snippet[:300],
            'body_text': text[:8000],
            'is_payment': bool(payment_kw),
            'payment_hit': payment_kw,
            'is_subscription': bool(sub_kw),
            'subscription_hit': sub_kw,
            'amounts': find_amounts(text),
            'deadlines': [d.isoformat() if hasattr(d, 'isoformat') else str(d) for d in find_dates(text)],
        }

    def _group_by_sender(self, emails):
        sender_groups = defaultdict(list)
        for email in emails:
            sender = email['sender_addr']
            match = re.search(r'<([^>]+)>', sender)
            sender_email = match.group(1) if match else sender
            sender_groups[sender_email].append(email)
        sorted_senders = sorted(
            sender_groups.items(),
            key=lambda x: len(x[1]),
            reverse=True,
        )
        return sorted_senders

    def _sender_display(self, email):
        """Extract a clean display name from sender field."""
        sender = email.get('sender', '')
        # Try to extract name from "Name <email>" format
        match = re.search(r'^([^<]+)\s*<', sender)
        if match:
            name = match.group(1).strip().strip('"\'')
            if name:
                return name
        # Fallback: use email address before @
        sender_addr = email.get('sender_addr', '')
        if '@' in sender_addr:
            return sender_addr.split('@')[0]
        return sender_addr or 'Unbekannt'

    def generate_daily_summary(self, emails=None):
        if emails is None:
            emails = self.check_emails()
        if not emails:
            return "Keine zahlungsspezifischen E-Mails gefunden heute."

        grouped = self._group_by_sender(emails)
        summary_lines = [
            '=' * 60,
            f"  POSTFACH-ZUSAMMENFASSUNG  {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            '=' * 60,
            f"Mails im Zeitraum: {len(emails)} | Absender: {len(grouped)}",
            "",
            'NACH ABSENDER (wichtigste zuerst)',
            "-" * 60,
        ]
        for sender_addr, mails in grouped:
            display = self._sender_display(mails[0])
            tags = []
            if any(m['is_payment'] for m in mails):
                tags.append('ZAHLUNG')
            if any(m['is_subscription'] for m in mails):
                tags.append('ABO/KUENDIGUNG')
            tag_str = f"  [{', '.join(tags)}]" if tags else ''
            summary_lines.append(f"\n{display} <{sender_addr}> - {len(mails)} Mail(s){tag_str}")
            for m in sorted(mails, key=lambda x: x['internal_date'], reverse=True):
                when = datetime.fromtimestamp(m['internal_date'])
                date_part = when.strftime('%d.%m.%Y')
                subject = m['subject'][:80]
                summary_lines.append(f"  • {subject}")
                summary_lines.append(f"    Datum: {date_part}")
                snippet = m['snippet'][:200]
                for kw in PAYMENT_KEYWORDS:
                    snippet = snippet.replace(kw, f"**{kw}**")
                    snippet = snippet.replace(kw.lower(), f"**{kw.lower()}**")
                summary_lines.append(f"    Vorabview: {snippet}...")
                summary_lines.append("")
        summary_lines += ["=" * 60, "End of summary"]
        return '\n'.join(summary_lines)

    def save_summary(self, summary):
        filename = os.path.join(BASE_DIR, f"postfach_summary_{datetime.now():%Y%m%d}.txt")
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(summary)
            logger.info(f"Zusammenfassung gespeichert: {filename}")
        except Exception as e:
            logger.error(f"Zusammenfassung nicht speicherbar: {e}")

    def should_generate_summary(self):
        now = datetime.now()
        last = self.state.get('last_summary_at')
        if not last:
            return True
        last_date = datetime.fromisoformat(last).date()
        if last_date == now.date():
            return False
        return now.hour >= DAILY_SUMMARY_HOUR

    def _record_daily_emails(self, emails):
        today = datetime.now().date().isoformat()
        if self.state.get('daily_emails_date') != today:
            self.state['daily_emails'] = []
            self.state['daily_emails_date'] = today
        self.state['daily_emails'].extend(emails)
        if len(self.state['daily_emails']) > 500:
            self.state['daily_emails'] = self.state['daily_emails'][-500:]
        return self.state['daily_emails']

    def check_emails(self):
        """Return the list of emails currently in the inbox (unprocessed)."""
        return self.process_inbox()

    def run_check_cycle(self):
        logger.info("Durchlauf startet")
        new_emails = self.process_inbox()
        self.archive_read_labeled()
        if self.should_generate_summary():
            logger.info("Tageszusammenfassung faellig")
            pending = self._record_daily_emails(new_emails)
            summary = self.generate_daily_summary(pending)
            self.save_summary(summary)
            print("\n" + summary + "\n")
            self.state['last_summary_at'] = datetime.now().isoformat(timespec='seconds')
            self._save_state()
        return new_emails

    def run(self):
        logger.info("Gmail-Postfach-Agent startet")
        logger.info(f"Pruefung alle {CHECK_INTERVAL // 60} Minuten, Zusammenfassung um {DAILY_SUMMARY_HOUR}:00")
        try:
            self.authenticate()
        except Exception as e:
            logger.error(f"Anmeldung fehlgeschlagen: {e}")
            return
        self._user_labels(force=True)
        self.run_check_cycle()
        while not self.stop_event.is_set():
            self.stop_event.wait(CHECK_INTERVAL)
            if self.stop_event.is_set():
                break
            try:
                self.run_check_cycle()
            except Exception as e:
                logger.error(f"Durchlauf fehlgeschlagen: {e}")
        logger.info("Agent beendet")

    def stop(self):
        self.stop_event.set()


def main():
    parser = argparse.ArgumentParser(description='Gmail Postfach-Agent')
    parser.add_argument('--once', action='store_true', help='nur ein Durchlauf')
    parser.add_argument('--summary', action='store_true', help='sofort Zusammenfassung erzeugen')
    args = parser.parse_args()

    agent = GmailPostfachAgent()
    try:
        agent.authenticate()
        agent._user_labels(force=True)
        if args.summary:
            agent.generate_daily_summary()
        elif args.once:
            agent.run_check_cycle()
        else:
            agent.run()
    except KeyboardInterrupt:
        logger.info("Abgebrochen")
        agent.stop()
    except Exception as e:
        logger.error(f"Schwerer Fehler: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
