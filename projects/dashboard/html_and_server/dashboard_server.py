import http.server
import socketserver
import socket
import json
import os

PORT = 8765
DIRECTORY = os.path.dirname(os.path.abspath(__file__))
# Read signals from root directory's signal_log.jsonl (has today's signals)
SIGNAL_LOG_PATH = os.path.join(os.path.dirname(os.path.dirname(DIRECTORY)), 'engine', 'core_engine', 'signal_log.jsonl')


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
            'signals': signals_for_table,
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
