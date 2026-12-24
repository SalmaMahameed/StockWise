"""Serve the read-only local Sky & Cloud dashboard. No production authentication."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote
import argparse
import csv
import io
import json
import sys
import threading

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
from stockwise.webdata import DashboardData

# An explicit allowlist prevents serving source data, credentials, or arbitrary files.
STATIC = {
    '/': ('web/index.html', 'text/html; charset=utf-8'),
    '/styles.css': ('web/styles.css', 'text/css; charset=utf-8'),
    '/app.js': ('web/app.js', 'text/javascript; charset=utf-8'),
    '/assets/cloud.svg': ('web/assets/cloud.svg', 'image/svg+xml'),
    '/assets/menu-marker.svg': ('web/assets/menu-marker.svg', 'image/svg+xml'),
}
API_PATHS = {'/api/meta', '/api/inventory', '/api/forecast', '/api/performance', '/api/export'}


def create_server(port=8765, root=ROOT):
    root = Path(root)
    data = None
    lock = threading.Lock()

    def get_data():
        nonlocal data
        with lock:
            if data is None:
                data = DashboardData(root)
            return data

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def send(self, status, payload, content_type='application/json; charset=utf-8'):
            if isinstance(payload, (dict, list)):
                payload = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf8')
            if isinstance(payload, str):
                payload = payload.encode('utf8')
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(payload)))
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            url = urlparse(self.path)
            path = unquote(url.path)
            query = parse_qs(url.query)
            store = query.get('store', [''])[0]
            product = query.get('product', [''])[0]
            if path in STATIC:
                filename, content_type = STATIC[path]
                try:
                    return self.send(200, (root / filename).read_bytes(), content_type)
                except OSError:
                    return self.send(404, {'error': 'Application asset not found. Update the repository.'})
            if path not in API_PATHS:
                return self.send(404, {'error': 'The requested page does not exist'})
            try:
                service = get_data()
            except (FileNotFoundError, OSError, ValueError, KeyError):
                return self.send(503, {'code': 'data_unavailable', 'error':
                    'Local demo data are unavailable or invalid. Run prepare_demo.py, then retry. No model training is started by this screen.'})
            try:
                if path == '/api/meta':
                    return self.send(200, service.meta())
                if path == '/api/inventory':
                    return self.send(200, service.inventory(store, product))
                if path == '/api/forecast':
                    return self.send(200, service.forecast(store, product))
                if path == '/api/performance':
                    return self.send(200, service.performance())
                if path == '/api/export':
                    rows = service.inventory(store, product)
                    fields = ['store_id', 'product_id', 'recommended_units', 'recommended_order_date',
                              'expected_arrival_date', 'reason_he', 'warnings_he']
                    buffer = io.StringIO()
                    writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction='ignore')
                    writer.writeheader()
                    writer.writerows(rows)
                    return self.send(200, ('\ufeff' + buffer.getvalue()).encode('utf8'), 'text/csv; charset=utf-8')
            except ValueError as error:
                return self.send(400, {'error': str(error)})
            except Exception:
                return self.send(500, {'error': 'Unable to read local results. Check the output files and database, then retry.'})

    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Local StockWise inventory dashboard')
    parser.add_argument('--port', type=int, default=8765)
    arguments = parser.parse_args()
    try:
        server = create_server(arguments.port)
        print(f'Dashboard available at http://127.0.0.1:{server.server_port} ; stop with Ctrl+C', flush=True)
        server.serve_forever()
    except KeyboardInterrupt:
        print('Dashboard stopped')
    except OSError as error:
        raise SystemExit(f'Startup error: {error}. Check whether the local port is already in use.')
