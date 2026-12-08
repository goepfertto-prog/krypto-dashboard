import http.server
import socketserver
import socket
import json
import os
from pathlib import Path
from datetime import datetime

PORT = 8765
DIRECTORY = os.path.dirname(os.path.abspath(__file__))

class DashboardHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def do_GET(self):
        if self.path == '/api/signals':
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
        if self.path == '/' or self.path == '/index.html':
            self.path = '/crypto_dashboard_v2.html'
        return super().do_GET()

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
    print(f"  Auf dem Handy:  http://{ip}:{PORT}")
    print(f"=======================================================\n")

    with ReusableTCPServer(("0.0.0.0", PORT), DashboardHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
