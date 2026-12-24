"""Account and HTTP authorization tests. All test accounts use temporary databases."""
from __future__ import annotations
import hashlib
import http.cookiejar
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import threading
import urllib.error
import urllib.request
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT)]
from stockwise.auth import AuthStore, RateLimiter, SESSION_IDLE_SECONDS, SESSION_MAX_SECONDS
from run_dashboard import create_server

PASSWORD = 'Test-only long passphrase 47!'

class Client:
    def __init__(self, server):
        self.base = f'http://127.0.0.1:{server.server_port}'
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.csrf = ''

    def request(self, path, body=None, headers=None, raw=None):
        if body is not None or raw is not None:
            data = raw if raw is not None else json.dumps(body).encode()
            defaults = {'Origin': self.base, 'Content-Type': 'application/json', 'X-CSRF-Token': self.csrf}
        else:
            data, defaults = None, {}
        request = urllib.request.Request(self.base + path, data=data, headers={**defaults, **(headers or {})})
        try:
            response = self.opener.open(request, timeout=15)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            payload = response.read()
            try:
                payload = json.loads(payload)
            except (ValueError, UnicodeDecodeError):
                pass
            return response.status, payload, response.headers, response.url

    def prepare(self):
        status, payload, _, _ = self.request('/api/auth/csrf')
        assert status == 200
        self.csrf = payload['csrf_token']

    def register(self, email='tester@example.test'):
        return self.request('/api/auth/register', {'name': 'Test User', 'email': email,
                                                  'password': PASSWORD, 'confirm_password': PASSWORD})

    def login(self, email='tester@example.test'):
        return self.request('/api/auth/login', {'email': email, 'password': PASSWORD})

@pytest.fixture(scope='module')
def local_server(tmp_path_factory):
    root = tmp_path_factory.mktemp('auth_http')
    shutil.copytree(ROOT / 'web', root / 'web')
    server = create_server(0, root)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown(); server.server_close(); thread.join(timeout=5)

@pytest.fixture
def client(local_server):
    c = Client(local_server); c.prepare(); return c

@pytest.mark.parametrize('path', ['/api/meta', '/api/inventory', '/api/forecast?store=S001&product=P001',
                                 '/api/performance', '/api/export', '/api/auth/session', '/app.js'])
def test_anonymous_is_rejected(client, path):
    status, body, _, _ = client.request(path)
    assert status == 401
    assert body['code'] == 'authentication_required'

@pytest.mark.parametrize('suffix', ['', '#overview', '#inventory', '#home', '#signin'])
def test_root_redirects_to_real_login(client, suffix):
    status, body, _, url = client.request('/' + suffix)
    assert status == 200 and url.endswith('/login')
    assert b'id="access-form"' in body
    assert b'id="navigation"' not in body

@pytest.mark.parametrize('path', ['/database/users.db', '/database/stockwise.db', '/web/index.html',
                                 '/outputs/recommendations.csv', '/src/stockwise/auth.py', '/../../database/users.db'])
def test_files_are_not_directly_served(client, path):
    assert client.request(path)[0] == 404

@pytest.mark.parametrize('headers', [{'X-CSRF-Token': 'invalid'}, {'Origin': 'http://evil.example'},
                                   {'Origin': 'null'}, {'Content-Type': 'text/plain'}, {'Host': 'evil.example'}])
def test_unsafe_post_is_rejected(client, headers):
    status = client.request('/api/auth/register', {'name': 'No Account'}, headers=headers)[0]
    assert status in {403, 415}

@pytest.mark.parametrize('raw', [b'not-json', b'[]', b'null', b'123', b'"abc"'])
def test_json_shape_checked(client, raw):
    assert client.request('/api/auth/login', raw=raw)[0] == 400


def test_register_requires_explicit_login_and_logout_revokes(local_server):
    c = Client(local_server);c.prepare()
    assert c.register()[0] == 201
    assert c.request('/api/meta')[0] == 401
    # Normalized duplicate email cannot create a second account.
    assert c.register('TESTER@example.test')[0] == 400
    bad = c.request('/api/auth/login', {'email': 'tester@example.test', 'password': 'wrong'})
    unknown = c.request('/api/auth/login', {'email': 'missing@example.test', 'password': 'wrong'})
    assert bad[0] == unknown[0] == 401 and bad[1] == unknown[1]
    status, body, headers, _ = c.login('TESTER@example.test')
    assert status == 200 and body['user']['name'] == 'Test User'
    assert 'HttpOnly' in headers.get('Set-Cookie') and 'SameSite=Strict' in headers.get('Set-Cookie')
    old_session = next(x.value for x in c.jar if x.name.startswith('stockwise_session_'))
    assert c.request('/')[0] == 200
    assert c.request('/app.js')[0] == 200
    assert c.request('/api/auth/session')[0] == 200
    # Authentication must succeed before data loading; no dataset gives 503, not invented data.
    assert c.request('/api/inventory')[0] == 503
    assert c.request('/api/auth/logout', {})[0] == 200
    assert local_server.auth_store.session(old_session) is None
    assert c.request('/api/auth/session')[0] == 401
    assert c.request('/api/inventory')[0] == 401


def test_auth_storage_salted_and_not_plaintext(tmp_path):
    store = AuthStore(tmp_path / 'users.db')
    for email in ['first@example.test', 'second@example.test']:
        store.register('Sample Name', email, PASSWORD, PASSWORD)
    with store.connect() as connection:
        rows = connection.execute('SELECT salt,password_hash FROM users ORDER BY id').fetchall()
    assert rows[0]['salt'] != rows[1]['salt']
    assert rows[0]['password_hash'] != rows[1]['password_hash']
    assert PASSWORD.encode() not in store.path.read_bytes()
    token, _ = store.login('first@example.test', PASSWORD)
    assert token.encode() not in store.path.read_bytes()
    assert store.session(token)
    assert AuthStore(store.path).login('first@example.test', PASSWORD)


def test_server_side_timeouts(tmp_path):
    now = [1000000]
    store = AuthStore(tmp_path / 'users.db', clock=lambda: now[0])
    store.register('Test User', 'timeout@example.test', PASSWORD, PASSWORD)
    token, _ = store.login('timeout@example.test', PASSWORD)
    now[0] += SESSION_IDLE_SECONDS
    assert store.session(token) is None
    token, _ = store.login('timeout@example.test', PASSWORD)
    for _ in range(17):
        now[0] += 1700
        result = store.session(token)
    assert result is None  # Eight-hour absolute deadline applies even with activity.


def test_session_poll_does_not_extend_idle(tmp_path):
    now = [1000000];store = AuthStore(tmp_path / 'users.db', clock=lambda: now[0])
    store.register('Test User', 'poll@example.test', PASSWORD, PASSWORD)
    token, _ = store.login('poll@example.test', PASSWORD)
    now[0] += 1700;assert store.session(token, touch=False)
    now[0] += 101;assert store.session(token, touch=False) is None


def test_csrf_tampering_and_expiry(tmp_path):
    now = [1000000];store = AuthStore(tmp_path / 'users.db', clock=lambda: now[0])
    token = store.issue_csrf()
    assert store.valid_csrf(token, token)
    assert not store.valid_csrf(token + 'a', token + 'a')
    assert not store.valid_csrf(token, '')
    now[0] += 3601
    assert not store.valid_csrf(token, token)

@pytest.mark.parametrize('password,confirmation', [('short', 'short'), (PASSWORD, 'different'), ('x'*129,'x'*129), ('x'*20,'x'*20)])
def test_password_validation(tmp_path, password, confirmation):
    store = AuthStore(tmp_path / 'users.db')
    with pytest.raises(ValueError):
        store.register('Test User', 'valid@example.test', password, confirmation)


def test_rate_limit_and_reset():
    now=[1000];limit=RateLimiter(clock=lambda:now[0])
    assert limit.allow([('one',2)]) and limit.allow([('one',2)])
    assert not limit.allow([('one',2)])
    now[0]+=601
    assert limit.allow([('one',2)])


def test_no_credentials_in_browser_storage():
    text = (ROOT / 'web/auth.js').read_text()
    assert 'localStorage' not in text and 'sessionStorage' not in text
    assert 'csrf' in text


def test_real_project_data_after_login(tmp_path):
    required = ['outputs/recommendations.csv','outputs/holdout_predictions.csv','reports/validation_metrics.csv',
                'reports/data_quality.csv','reports/simulation_results.csv','reports/eda_insights.json',
                'reports/model_selection.json','reports/simulation_assumptions.json','data/raw/products.csv',
                'database/stockwise.db']
    if not all((ROOT / name).is_file() for name in required):
        pytest.skip('Install the supplied project package to test its actual data.')
    for name in required:
        dest=tmp_path/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,dest)
    shutil.copytree(ROOT/'web',tmp_path/'web')
    before={name:hashlib.sha256((tmp_path/name).read_bytes()).hexdigest() for name in required}
    server=create_server(0,tmp_path);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        c=Client(server);c.prepare();assert c.register()[0]==201;assert c.login()[0]==200
        status, meta, _, _=c.request('/api/meta');assert status==200 and meta['authentication'] is True
        assert len(meta['products'])==48 and len(meta['stores'])==5
        status, rows, _, _=c.request('/api/inventory');assert status==200 and len(rows)==240
        status, result, _, _=c.request('/api/forecast?store=S001&product=P001')
        assert status==200 and len(result['forecast'])==61
        assert c.request('/api/performance')[0]==200
        assert c.request('/api/export')[0]==200
        assert c.request('/api/inventory?store=unknown')[0]==400
        assert c.request('/api/auth/logout',{})[0]==200
        assert c.request('/api/export')[0]==401
    finally:
        server.shutdown();server.server_close();thread.join(timeout=5)
    after={name:hashlib.sha256((tmp_path/name).read_bytes()).hexdigest() for name in required}
    assert before==after
