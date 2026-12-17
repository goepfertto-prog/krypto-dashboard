import http.server
import socketserver
import socket
import json
import os
import threading
import time
import urllib.request
import subprocess
import sys
import re

PORT = 8765
DIRECTORY = os.path.dirname(os.path.abspath(__file__))
# Read signals from root directory's signal_log.jsonl (has today's signals)
SIGNAL_LOG_PATH = os.path.join(os.path.dirname(os.path.dirname(DIRECTORY)), 'engine', 'core_engine', 'signal_log.jsonl')

# ---------------------------------------------------------------------------
# Aktien-Dashboard: Depot-Daten aus projects/depot-daten/daten/
# ---------------------------------------------------------------------------
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # .../Omniroute-Test
DEPOT_DATEN = os.path.join(REPO_ROOT, 'projects', 'depot-daten', 'daten')
DEPOT_SKRIPTE = os.path.join(REPO_ROOT, 'projects', 'depot-daten', 'skripte')

AKTIEN_FILES = [
    'kpi', 'positions', 'sectors', 'brokers', 'top', 'ratings',
    'advice', 'fundamentals', 'news', 'value', 'value_excluded',
    'world', 'sector_top5', 'players', 'players_13f_consensus', 'players_13f_summary', 'manual', 'data',
]


def read_json(name):
    path = os.path.join(DEPOT_DATEN, name + '.json')
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        return {'_error': str(e), '_path': path}


def _load_depot_data():
    data = {}
    for name in AKTIEN_FILES:
        data[name] = read_json(name)
        # players-Dateien haben die Form {meta, rows} - so lassen, das HTML kennt beide Formen
    # Name -> Yahoo-Ticker (aus holdings.json), damit die Live-Tabelle
    # die Top-Positionen ihren Live-Kursen zuordnen kann.
    sym_map = {}
    hold = read_json('holdings')
    for p in hold.get('positions', []):
        n, s = p.get('name'), p.get('yahoo')
        if n and s and n not in sym_map:
            sym_map[n] = s
    data['sym_map'] = sym_map

    return data


# ---------------------------------------------------------------------------
# Live-Kurse von Yahoo Finance (Server-seitig, mit Cache)
# ---------------------------------------------------------------------------
YAHOO_SYMBOLS = None  # wird beim ersten Aufruf aus holdings.json gelesen
YAHOO_CACHE = {'quotes': [], 'as_of': 0, 'error': None}


def _yahoo_symbols():
    """Liest die Yahoo-Ticker aus holdings.json (Feld 'yahoo')."""
    global YAHOO_SYMBOLS
    if YAHOO_SYMBOLS is not None:
        return YAHOO_SYMBOLS
    try:
        h = read_json('holdings')
        syms = []
        for p in h.get('positions', []):
            s = p.get('yahoo')
            if s and re.fullmatch(r'[A-Z0-9.=\-^]{1,10}', s) and s not in syms:
                syms.append(s)
        # auf die 25 wichtigsten begrenzen (nach Depot-Wert)
        YAHOO_SYMBOLS = syms[:25] if syms else []
    except Exception:
        YAHOO_SYMBOLS = []
    return YAHOO_SYMBOLS


def _refresh_yahoo():
    """Holt Kurse für alle Ticker (ein Sammel-Abruf), 60 s Cache."""
    global YAHOO_CACHE
    now = time.time()
    if now - YAHOO_CACHE['as_of'] < 60:
        return
    symbols = _yahoo_symbols()
    if not symbols:
        YAHOO_CACHE = {'quotes': [], 'as_of': now, 'error': 'Keine Ticker in holdings.json'}
        return
    quotes = []
    errors = []
    for sym in symbols:
        try:
            url = f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1d&interval=1d'
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=8) as r:
                d = json.loads(r.read())
            res = d['chart']['result'][0]
            meta = res['meta']
            price = meta.get('regularMarketPrice')
            prev = meta.get('chartPreviousClose') or meta.get('previousClose')
            if price is None:
                closes = res['indicators']['quote'][0].get('close') or []
                if closes:
                    price = closes[-1]
            change = (price / prev - 1) if (price and prev) else None
            quotes.append({'symbol': sym, 'price': price, 'currency': meta.get('currency'),
                           'change': change, 'name': meta.get('shortName', sym)})
        except Exception as e:
            errors.append(f'{sym}: {e}')
    YAHOO_CACHE = {'quotes': quotes, 'as_of': time.time(),
                   'error': '; '.join(errors[:3]) if errors and not quotes else None}


def refresh_yahoo():
    """Thread-sicherer Wrapper mit Lock, damit parallele Requests nur 1 Abruf starten."""
    with _YAHOO_LOCK:
        try:
            _refresh_yahoo()
        except Exception as e:
            global YAHOO_CACHE
            YAHOO_CACHE['error'] = str(e)


_YAHOO_LOCK = threading.Lock()


# ---------------------------------------------------------------------------
# Wochen-Update anstoßen (skripte/update.py + export.py) im Hintergrund-Thread
# ---------------------------------------------------------------------------
_refresh_lock = threading.Lock()
_refresh_running = {'running': False, 'last_result': None, 'last_run': 0}


def run_weekly_update():
    """Führt update.py + export.py aus (braucht trader-skill im depot-daten-Ordner)."""
    with _refresh_lock:
        if _refresh_running['running']:
            return {'ok': False, 'message': 'Aktualisierung läuft bereits.'}
        _refresh_running['running'] = True
    try:
        depot_dir = os.path.dirname(DEPOT_DATEN)
        skill_dir = os.path.join(depot_dir, 'trader-skill')
        if not os.path.isdir(skill_dir):
            _refresh_running['last_result'] = {
                'ok': False,
                'message': ('trader-skill nicht gefunden. Einmalig ausführen:\n'
                            f'cd "{depot_dir}"\n'
                            'git clone --depth 1 https://github.com/Jakeschincariol/trader-skill.git')
            }
            return _refresh_running['last_result']
        data_neu = os.path.join(DEPOT_DATEN, 'data_neu.json')
        data_alt = os.path.join(DEPOT_DATEN, 'data.json')
        holdings = os.path.join(DEPOT_DATEN, 'holdings.json')
        r1 = subprocess.run([sys.executable, '-X', 'utf8', '-I',
                             os.path.join(DEPOT_SKRIPTE, 'update.py'),
                             holdings, skill_dir, data_neu, data_alt],
                            capture_output=True, text=True, timeout=900, cwd=depot_dir)
        if r1.returncode != 0:
            _refresh_running['last_result'] = {'ok': False,
                                               'message': 'update.py Fehler: ' + (r1.stderr or r1.stdout)[-500:]}
            return _refresh_running['last_result']
        r2 = subprocess.run([sys.executable, '-X', 'utf8', '-I',
                             os.path.join(DEPOT_SKRIPTE, 'export.py'), data_neu, DEPOT_DATEN],
                            capture_output=True, text=True, timeout=120, cwd=depot_dir)
        if r2.returncode != 0:
            _refresh_running['last_result'] = {'ok': False,
                                               'message': 'export.py Fehler: ' + (r2.stderr or r2.stdout)[-500:]}
            return _refresh_running['last_result']
        _refresh_running['last_result'] = {'ok': True, 'message': 'Aktualisierung erfolgreich: Kurse, News & Kennzahlen erneuert.'}
        _refresh_running['last_run'] = time.time()
        return _refresh_running['last_result']
    except Exception as e:
        _refresh_running['last_result'] = {'ok': False, 'message': f'Fehler: {e}'}
        return _refresh_running['last_result']
    finally:
        _refresh_running['running'] = False


def start_update_async():
    if _refresh_running['running']:
        return {'ok': False, 'message': 'Aktualisierung läuft bereits.'}
    t = threading.Thread(target=run_weekly_update, daemon=True)
    t.start()
    return {'ok': True, 'message': 'Aktualisierung im Hintergrund gestartet (kann 5-15 Minuten dauern).'}


class DashboardHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def _compute_performance(self):
        log_path = SIGNAL_LOG_PATH
        entries = []
        try:
            with open(log_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            entries.append(json.loads(line))
                        except json.JSONDecodeError:
                            pass
        except Exception as e:
            return {'error': str(e), 'signals': []}

        total = len(entries)
        wins = sum(1 for e in entries if e.get('outcome') == 'win')
        losses = sum(1 for e in entries if e.get('outcome') == 'loss')
        pending = sum(1 for e in entries if not e.get('outcome'))

        if total == 0:
            return {'total': 0, 'wins': 0, 'losses': 0, 'pending': 0,
                     'win_rate_percent': 0.0, 'by_direction': {}, 'latest_symbol': '', 'latest_outcome': '', 'signals': []}

        by_dir = {}
        for e in entries:
            d = e.get('direction', 'UNKNOWN')
            by_dir[d] = by_dir.get(d, 0) + 1

        latest = ''
        latest_outcome = ''
        for e in reversed(entries):
            sym = str(e.get('symbol', '')).split('\n')[0]
            if sym:
                latest = sym
                latest_outcome = e.get('outcome')

        signals_for_table = list(reversed(entries))[:100]

        return {
            'total': total,
            'wins': wins,
            'losses': losses,
            'pending': pending,
            'win_rate_percent': round(wins / max(total, 1) * 100, 1),
            'by_direction': dict(by_dir),
            'latest_symbol': latest,
            'latest_outcome': latest_outcome,
            'signals_for_table': signals_for_table,
            'signals': entries,
        }

    def do_GET(self):
        parsed_path = self.path.split('?')[0]
        if parsed_path == '/api/expenses':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            try:
                with open(os.path.join(DIRECTORY, 'expenses.json'), 'r', encoding='utf-8') as f:
                    self.wfile.write(f.read().encode('utf-8'))
            except Exception as e:
                self.wfile.write(json.dumps({"error": str(e)}).encode('utf-8'))
            return
        elif parsed_path == '/expenses' or parsed_path == '/expenses.html':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            try:
                with open(os.path.join(DIRECTORY, 'expenses_dashboard.html'), 'rb') as f:
                    self.wfile.write(f.read())
            except Exception as e:
                self.wfile.write(b"Expenses Dashboard HTML not found")
            return
        elif parsed_path == '/api/signals':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            try:
                with open(os.path.join(DIRECTORY, 'TRADING_SIGNALS_DEZ_2026.json'), 'r', encoding='utf-8') as f:
                    self.wfile.write(f.read().encode('utf-8'))
            except Exception as e:
                self.wfile.write(json.dumps({"error": str(e), "signals": []}).encode('utf-8'))
            return
        elif parsed_path == '/api/performance':
            perf = self._compute_performance()
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(perf, ensure_ascii=False).encode('utf-8'))
            return
        elif parsed_path == '/api/dashboard':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            try:
                with open(os.path.join(DIRECTORY, 'crypto_dashboard_performance.html'), 'rb') as f:
                    self.wfile.write(f.read())
            except Exception as e:
                self.wfile.write(b"Dashboard HTML not found")
            return
        elif parsed_path == '/api/unified':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            try:
                with open(os.path.join(DIRECTORY, 'unified_dashboard.html'), 'rb') as f:
                    self.wfile.write(f.read())
            except Exception as e:
                self.wfile.write(b"Unified Dashboard HTML not found")
            return
        elif parsed_path == '/' or parsed_path == '/index.html':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            try:
                with open(os.path.join(DIRECTORY, 'unified_dashboard.html'), 'rb') as f:
                    self.wfile.write(f.read())
            except Exception as e:
                self.wfile.write(b"Unified Dashboard HTML not found")
            return
        elif parsed_path == '/aktien_dashboard.html':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            try:
                with open(os.path.join(DIRECTORY, 'aktien_dashboard.html'), 'rb') as f:
                    self.wfile.write(f.read())
            except Exception as e:
                self.wfile.write(b"Aktien Dashboard HTML not found")
            return
        elif parsed_path == '/api/aktien':
            # Live-Daten: KPI + Positionen + Sektoren + Advice + Weltmarkt etc.
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            data = _load_depot_data()
            # Caches laden und Preise in Positionen mergen (für KGV/Tabellen)
            refresh_yahoo()
            data['live'] = YAHOO_CACHE
            # Merge Yahoo live prices into positions via sym_map (name -> yahoo symbol)
            sym_map = data.get('sym_map', {})
            quotes = YAHOO_CACHE.get('quotes', [])
            price_by_symbol = {q['symbol']: q['price'] for q in quotes if q.get('price') is not None}
            for p in data.get('positions', []):
                name = p.get('name', '')
                yahoo_sym = sym_map.get(name)
                if yahoo_sym and yahoo_sym in price_by_symbol:
                    p['price'] = price_by_symbol[yahoo_sym]
            self.wfile.write(json.dumps(data, ensure_ascii=False, indent=2).encode('utf-8'))
            return
        elif parsed_path == '/api/refresh':
            # Wochen-Update anstoßen
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            result = run_weekly_update()
            self.wfile.write(json.dumps(result, ensure_ascii=False).encode('utf-8'))
            return
        elif parsed_path == '/api/live':
            # Live-Kurse (cache-abhängig)
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            refresh_yahoo()
            self.wfile.write(json.dumps(YAHOO_CACHE, ensure_ascii=False).encode('utf-8'))
            return
        return super().do_GET()

    def do_POST(self):
        parsed_path = self.path.split('?')[0]
        print(f">>> POST request received: {parsed_path}")

        if parsed_path == '/api/expenses':
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length).decode('utf-8')

            # Detect CSV: header line contains "Datum" or "date"
            lines = body.strip().split('\n')
            if len(lines) > 1 and ('Datum' in lines[0] or 'date' in lines[0] or ',' in lines[0]):
                expenses = []
                for line in lines[1:]:  # skip header
                    cols = [c.strip().strip('"') for c in line.split(',')]
                    if len(cols) >= 3:
                        date_str = cols[0]
                        desc = cols[1] if len(cols) > 1 else ''
                        amt_str = cols[2] if len(cols) > 2 else '0'

                        # Normalize date to YYYY-MM-DD
                        date_str = date_str.replace('.', '-').replace('/', '-')
                        amount = float(amt_str.replace(',', '.').replace(' ', ''))

                        expenses.append({
                            'id': str(len(expenses) + 1),
                            'description': desc,
                            'amount': abs(amount),
                            'currency': 'EUR',
                            'date': date_str[:10] if len(date_str) >= 10 else date_str,
                            'status': 'debited',
                            'category': 'Aus CSV importiert',
                            'payment_method': 'CSV-Upload'
                        })

                # Write to expenses.json
                expenses_path = os.path.join(DIRECTORY, 'expenses.json')
                with open(expenses_path, 'w', encoding='utf-8') as f:
                    json.dump(expenses, f, ensure_ascii=False, indent=2)

                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(json.dumps({'imported': len(expenses)}).encode('utf-8'))
                return

            # Fallback: treat as plain JSON
            try:
                data = json.loads(body)
                expenses_path = os.path.join(DIRECTORY, 'expenses.json')
                with open(expenses_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)

                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(json.dumps({'updated': True}).encode('utf-8'))
            except json.JSONDecodeError:
                self.send_response(400)
                self.send_header('Content-type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(json.dumps({'error': 'Unsupported format'}).encode('utf-8'))
            return

        if parsed_path == '/api/refresh':
            # Wochen-Update im Hintergrund anstoßen (HTML-Button nutzt POST)
            result = start_update_async()
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(result, ensure_ascii=False).encode('utf-8'))
            return

        self.send_response(404)
        self.end_headers()


def get_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        IP = s.getsockname()[0]
    except Exception:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP


class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True


if __name__ == '__main__':
    ip = get_ip()
    print(f"\n=======================================================")
    print(f"  [SUPER TRADER ENGINE] DASHBOARD SERVER GESTARTET")
    print(f"=======================================================")
    print(f"  Lokal am PC:    http://localhost:{PORT}")
    print(f"  Ausgaben:       http://localhost:{PORT}/expenses")
    print(f"  Auf dem Handy:  http://{ip}:{PORT}/expenses")
    print(f"  Performance:    http://localhost:{PORT}/api/dashboard")
    print(f"=======================================================\n")

    with ReusableTCPServer(("0.0.0.0", PORT), DashboardHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
