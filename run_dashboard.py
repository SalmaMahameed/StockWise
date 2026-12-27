"""Local authenticated StockWise server. SQL Server is the default command-line backend.

--legacy-sqlite explicitly selects the previous backend for rollback only.
The server is loopback-only, not an Internet deployment server.
"""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie, CookieError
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
from stockwise.auth import AuthStore, RateLimiter, CSRF_SECONDS

STATIC = {
    '/': ('web/index.html', 'text/html; charset=utf-8'),
    '/styles.css': ('web/styles.css', 'text/css; charset=utf-8'),
    '/app.js': ('web/app.js', 'text/javascript; charset=utf-8'),
    '/storage-settings.js': ('web/storage-settings.js', 'text/javascript; charset=utf-8'),
    '/assets/cloud.svg': ('web/assets/cloud.svg', 'image/svg+xml'),
    '/assets/menu-marker.svg': ('web/assets/menu-marker.svg', 'image/svg+xml'),
    '/auth.css': ('web/auth.css', 'text/css; charset=utf-8'),
    '/account.css': ('web/account.css', 'text/css; charset=utf-8'),
    '/auth.js': ('web/auth.js', 'text/javascript; charset=utf-8'),
    '/login': ('web/auth.html', 'text/html; charset=utf-8'),
    '/register': ('web/auth.html', 'text/html; charset=utf-8'),
}
DATA_PATHS = {'/api/meta', '/api/inventory', '/api/forecast', '/api/performance', '/api/export'}
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; "
       "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")


def create_server(port=8765, root=ROOT, *, auth_path=None, sql_engine=None):
    """Inject SQL Server in runtime. No-engine mode preserves isolated legacy tests."""
    root = Path(root)
    if sql_engine is not None:
        if auth_path is not None or sql_engine.dialect.name != 'mssql':
            raise ValueError('SQL runtime requires a SQL Server engine and no legacy account path.')
        from stockwise.auth_sqlserver import SQLServerAuthStore
        auth = SQLServerAuthStore(sql_engine)
    else:
        auth = AuthStore(Path(auth_path) if auth_path is not None else root / 'database/users.db')
    limiter = RateLimiter()
    data = None
    lock = threading.Lock()

    def get_data():
        nonlocal data
        with lock:
            if data is None:
                data = DashboardData(root, engine=sql_engine)
            return data

    class Handler(BaseHTTPRequestHandler):
        server_version = 'StockWise'
        sys_version = ''

        def setup(self):
            super().setup()
            self.connection.settimeout(15)

        def log_message(self, format, *args):
            pass  # Do not log request bodies, cookies, credentials or SQL exceptions.

        def send(self, status, payload=b'', content_type='application/json; charset=utf-8', extra=None):
            if isinstance(payload, (dict, list)):
                payload = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf8')
            if isinstance(payload, str):
                payload = payload.encode('utf8')
            self.send_response(status)
            for key, value in [('Content-Type', content_type), ('Content-Length', str(len(payload))),
                               ('X-Content-Type-Options', 'nosniff'), ('Cache-Control', 'no-store'),
                               ('Referrer-Policy', 'no-referrer'), ('X-Frame-Options', 'DENY'),
                               ('Cross-Origin-Resource-Policy', 'same-origin'), ('Content-Security-Policy', CSP)]:
                self.send_header(key, value)
            for key, value in extra or []:
                self.send_header(key, value)
            self.end_headers()
            try:
                self.wfile.write(payload)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def host_ok(self):
            hosts = self.headers.get_all('Host') or []
            return len(hosts) == 1 and hosts[0] in {f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'}

        def cookie_name(self, kind):
            return f'stockwise_{kind}_{self.server.server_port}'

        def cookie_value(self, kind):
            try:
                value = SimpleCookie(self.headers.get('Cookie', '')).get(self.cookie_name(kind))
                return value.value if value else ''
            except CookieError:
                return ''

        def cookie_header(self, kind, value, delete=False):
            cookie = SimpleCookie()
            cookie[self.cookie_name(kind)] = value
            item = cookie[self.cookie_name(kind)]
            item['path'], item['httponly'], item['samesite'] = '/', True, 'Strict'
            # Loopback HTTP only. Public hosting requires HTTPS and Secure cookies.
            if delete:
                item['max-age'] = 0
            elif kind == 'csrf':
                item['max-age'] = CSRF_SECONDS
            return ('Set-Cookie', item.OutputString())

        def user(self, touch=True):
            return auth.session(self.cookie_value('session'), touch=touch)

        def unauthorized(self):
            return self.send(401, {'error': 'Sign in to access StockWise.', 'code': 'authentication_required'})

        def do_GET(self):
            try:
                self.handle_get()
            except Exception:
                # A database outage must fail closed, not expose a traceback or bypass login.
                self.send(503, {'error': 'Account or project storage is unavailable. Check the configured database.',
                                'code': 'storage_unavailable'})

        def handle_get(self):
            if not self.host_ok() or self.headers.get('Sec-Fetch-Site') == 'cross-site':
                return self.send(403, {'error': 'Open StockWise at its local server address.'})
            url = urlparse(self.path)
            path = unquote(url.path)
            if path == '/api/auth/csrf':
                token = auth.issue_csrf()
                return self.send(200, {'csrf_token': token}, extra=[self.cookie_header('csrf', token)])
            if path == '/api/auth/session':
                user = self.user(touch=False)
                return self.send(200, {'user': user}) if user else self.unauthorized()
            if path in {'/', '/app.js', '/storage-settings.js'} | DATA_PATHS:
                if not self.user():
                    if path == '/':
                        return self.send(303, extra=[('Location', '/login')])
                    return self.unauthorized()
            if path in {'/login', '/register'} and self.user(touch=False):
                return self.send(303, extra=[('Location', '/')])
            if path in STATIC:
                filename, content_type = STATIC[path]
                try:
                    return self.send(200, (root / filename).read_bytes(), content_type)
                except OSError:
                    return self.send(404, {'error': 'Application asset not found. Update the repository.'})
            if path not in DATA_PATHS:
                return self.send(404, {'error': 'The requested page does not exist'})
            try:
                service = get_data()
            except Exception:
                return self.send(503, {'code': 'data_unavailable', 'error':
                    'Project data are unavailable. Check the configured database, saved outputs and setup guide. '
                    'No invented values are substituted and no models are retrained.'})
            query = parse_qs(url.query)
            store, product = query.get('store', [''])[0], query.get('product', [''])[0]
            try:
                if path == '/api/meta':
                    return self.send(200, {**service.meta(), 'authentication': True, 'access_scope': 'local_shared_workspace'})
                if path == '/api/inventory':
                    return self.send(200, service.inventory(store, product))
                if path == '/api/forecast':
                    return self.send(200, service.forecast(store, product))
                if path == '/api/performance':
                    return self.send(200, service.performance())
                rows = service.inventory(store, product)
                fields = ['store_id', 'product_id', 'recommended_units', 'recommended_order_date',
                          'expected_arrival_date', 'reason_he', 'warnings_he']
                buffer = io.StringIO()
                writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction='ignore')
                writer.writeheader()
                for row in rows:
                    safe = {key: ("'" + value if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@'))
                                  else value) for key, value in row.items()}
                    writer.writerow(safe)
                return self.send(200, ('\ufeff' + buffer.getvalue()).encode('utf8'), 'text/csv; charset=utf-8')
            except ValueError as error:
                return self.send(400, {'error': str(error)})
            except Exception:
                return self.send(500, {'error': 'Unable to read project results. Check the configured database and output files.'})

        def do_POST(self):
            try:
                self.handle_post()
            except Exception:
                self.send(503, {'error': 'Account storage is unavailable. Contact the local project owner.'})

        def handle_post(self):
            path = urlparse(self.path).path
            if not self.host_ok() or self.headers.get('Origin') != f"http://{self.headers.get('Host')}" \
                    or self.headers.get('Sec-Fetch-Site') == 'cross-site':
                return self.send(403, {'error': 'This action requires a same-origin request.'})
            if path not in {'/api/auth/register', '/api/auth/login', '/api/auth/logout'}:
                return self.send(404, {'error': 'The requested action does not exist'})
            if not auth.valid_csrf(self.headers.get('X-CSRF-Token', ''), self.cookie_value('csrf')):
                return self.send(403, {'error': 'The form expired. Refresh the page and try again.'})
            if self.headers.get_content_type() != 'application/json' or self.headers.get('Transfer-Encoding'):
                return self.send(415, {'error': 'A JSON request is required.'})
            lengths = self.headers.get_all('Content-Length') or []
            try:
                length = int(lengths[0]) if len(lengths) == 1 else -1
                if not 0 < length <= 8192:
                    return self.send(413, {'error': 'Invalid request size.'})
                body = json.loads(self.rfile.read(length).decode('utf-8'))
                if not isinstance(body, dict):
                    raise ValueError()
            except (ValueError, UnicodeDecodeError, TimeoutError):
                return self.send(400, {'error': 'Invalid request.'})
            if path == '/api/auth/logout':
                if not self.user(touch=False):
                    return self.unauthorized()
                auth.logout(self.cookie_value('session'))
                return self.send(200, {'ok': True}, extra=[self.cookie_header('session', '', delete=True)])
            email = body.get('email', '')
            key = email.strip().lower() if isinstance(email, str) else ''
            limits = [('attempts:' + self.client_address[0], 30), ('account:' + key[:254], 10)]
            if path.endswith('/register'):
                limits.append(('register:' + self.client_address[0], 10))
            if not limiter.allow(limits):
                return self.send(429, {'error': 'Too many attempts. Try again in 10 minutes.'}, extra=[('Retry-After', '600')])
            try:
                if path.endswith('/register'):
                    auth.register(body.get('name'), email, body.get('password'), body.get('confirm_password'))
                    return self.send(201, {'ok': True, 'message': 'Account created. Sign in to continue.'})
                result = auth.login(email, body.get('password'))
                if result is None:
                    return self.send(401, {'error': 'Incorrect email or password.'})
                token, user = result
                auth.logout(self.cookie_value('session'))
                return self.send(200, {'user': user}, extra=[self.cookie_header('session', token)])
            except ValueError as error:
                return self.send(400, {'error': str(error)})
            except Exception:
                return self.send(500, {'error': 'Account storage is unavailable. Contact the local project owner.'})

    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.auth_store = auth
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--legacy-sqlite', action='store_true', help='Explicit rollback/test mode; not SQL Server')
    args = parser.parse_args()
    server, engine = None, None
    try:
        if not args.legacy_sqlite:
            from stockwise.sqlserver import make_engine, verify_connection
            engine = make_engine(ROOT)
            verify_connection(engine)
        server = create_server(args.port, sql_engine=engine)
        print('Database backend: ' + ('SQLite (explicit legacy mode)' if engine is None else 'SQL Server'), flush=True)
        print(f'Dashboard available at http://127.0.0.1:{server.server_port} ; sign in required ; stop with Ctrl+C', flush=True)
        server.serve_forever()
    except KeyboardInterrupt:
        print('Dashboard stopped')
    except Exception as exc:
        raise SystemExit('Startup failed (' + type(exc).__name__ + '). Check docs/SQL_SERVER.md, '
                         'install requirements_sqlserver.txt, configure the server and run load_sqlserver.py. '
                         'No SQLite fallback was attempted. Do not share credentials.') from None
    finally:
        if server is not None:
            server.server_close()
        if engine is not None:
            engine.dispose()


if __name__ == '__main__':
    main()
