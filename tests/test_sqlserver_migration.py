"""Offline migration tests. SQLite fixtures are NOT evidence of a live SQL Server run."""
from contextlib import contextmanager
from datetime import date
import hashlib
import http.cookiejar
import json
from pathlib import Path
import subprocess
import sys
import threading
import urllib.error
import urllib.request

import pandas as pd
import pytest
import sqlalchemy as sa
from sqlalchemy.dialects import mssql
from sqlalchemy.schema import CreateTable

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from stockwise.sqlserver import CONFIG_FILE, settings, connection_url, verify_connection
from stockwise.sqlserver_data import import_or_verify, project_schema
from stockwise.auth import AuthStore, SESSION_IDLE_SECONDS, SESSION_MAX_SECONDS
from stockwise.auth_sqlserver import SQLServerAuthStore, account_schema, migrate_legacy_accounts
from stockwise.webdata import DashboardData
from run_dashboard import create_server

PASSWORD = 'Migration test only: a unique phrase 93!'


def config(root, **updates):
    value = {'server': '.\\SQLEXPRESS', 'database': 'StockWise_Test',
             'driver': 'ODBC Driver 18 for SQL Server', 'trust_server_certificate': False}
    value.update(updates)
    path = root / CONFIG_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding='utf8')
    return value


def test_unconfigured_fails_closed(tmp_path):
    with pytest.raises(ValueError):
        settings(tmp_path, {})


def test_windows_auth_encrypts_and_validates(tmp_path):
    config(tmp_path)
    url = connection_url(settings(tmp_path, {}), {})
    assert url.drivername == 'mssql+pyodbc'
    assert url.query['Encrypt'] == 'yes' and url.query['TrustServerCertificate'] == 'no'
    connect_args = mssql.pyodbc.dialect().create_connect_args(url)[0][0]
    assert connect_args.count('Trusted_Connection=Yes') == 1
    assert url.password is None


def test_env_overrides_and_explicit_local_certificate_exception(tmp_path):
    config(tmp_path)
    value = settings(tmp_path, {'STOCKWISE_SQLSERVER_SERVER': 'local-server',
                               'STOCKWISE_SQLSERVER_TRUST_CERTIFICATE': 'yes'})
    assert value['server'] == 'local-server'
    assert connection_url(value, {}).query['TrustServerCertificate'] == 'yes'


@pytest.mark.parametrize('key,value', [('database','master'), ('database','msdb'), ('database','tempdb'),
    ('server','host;UID=other'), ('server',''), ('driver','unexpected'),
    ('trust_server_certificate','false'), ('password','do-not-save')])
def test_invalid_or_secret_config_rejected(tmp_path, key, value):
    config(tmp_path, **{key:value})
    with pytest.raises(ValueError):
        settings(tmp_path, {})


def test_sql_credentials_are_env_only_and_quoted(tmp_path):
    config(tmp_path)
    secret = 'p@ss;word:with/slash}'
    url = connection_url(settings(tmp_path, {}), {'STOCKWISE_SQLSERVER_USERNAME':'tester',
                                                'STOCKWISE_SQLSERVER_PASSWORD':secret})
    assert url.password == secret and 'Trusted_Connection' not in url.query
    assert secret not in (tmp_path / CONFIG_FILE).read_text()
    assert secret not in str(url)
    with pytest.raises(ValueError):
        connection_url(settings(tmp_path, {}), {'STOCKWISE_SQLSERVER_USERNAME':'tester'})


@pytest.fixture
def account_engine(tmp_path):
    engine = sa.create_engine('sqlite:///' + str(tmp_path / 'account_fixture.db'))
    account_schema(None)[0].create_all(engine)
    yield engine
    engine.dispose()


def test_sqlserver_account_ddl():
    meta, users, sessions = account_schema()
    ddl = str(CreateTable(users).compile(dialect=mssql.dialect()))
    session_ddl = str(CreateTable(sessions).compile(dialect=mssql.dialect()))
    assert 'IDENTITY' in ddl and 'NVARCHAR(160)' in ddl and 'IMAGE' not in ddl
    assert 'VARBINARY(32)' in ddl and 'BIGINT' in ddl
    assert 'FOREIGN KEY' in session_ddl and 'ON DELETE CASCADE' in session_ddl
    assert 'CREATE TABLE IF NOT EXISTS' not in ddl


def test_sql_auth_roundtrip_salted_and_revocable(account_engine):
    store = SQLServerAuthStore(account_engine)
    store.register('Unicode user \u05e9\u05dc\u05d5\u05dd', 'FIRST@example.test', PASSWORD, PASSWORD)
    store.register('Second User', 'second@example.test', PASSWORD, PASSWORD)
    with account_engine.connect() as c:
        rows = c.execute(sa.select(store.users)).mappings().all()
    assert rows[0]['salt'] != rows[1]['salt']
    assert rows[0]['password_hash'] != rows[1]['password_hash']
    assert all(PASSWORD.encode() not in bytes(row['password_hash']) for row in rows)
    token, user = store.login('first@example.test', PASSWORD)
    assert user['email'] == 'first@example.test'
    assert store.session(token) == user
    with account_engine.connect() as c:
        saved = c.execute(sa.select(store.sessions.c.token_hash)).scalar_one()
    assert token != saved and len(saved) == 64
    assert store.login('first@example.test', 'wrong') is None
    assert store.login("' OR 1=1 --", PASSWORD) is None
    store.logout(token)
    assert store.session(token) is None
    assert SQLServerAuthStore(account_engine).login('first@example.test', PASSWORD)


def test_duplicate_case_normalized(account_engine):
    store = SQLServerAuthStore(account_engine)
    store.register('Test User', 'test@example.test', PASSWORD, PASSWORD)
    with pytest.raises(ValueError):
        store.register('Different User', 'TEST@example.test', PASSWORD, PASSWORD)


@pytest.mark.parametrize('name,email,password,confirmation', [
    ('x', 'test@example.test', PASSWORD, PASSWORD),
    ('Valid User', 'not-email', PASSWORD, PASSWORD),
    ('Valid User', 'test@example.test', 'short', 'short'),
    ('Valid User', 'test@example.test', PASSWORD, 'different'),
    ('Valid User', 'test@example.test', 'x'*20, 'x'*20),
    ('Valid User', 'test@example.test', 'x'*129, 'x'*129),
])
def test_sql_account_validation(account_engine, name, email, password, confirmation):
    with pytest.raises(ValueError):
        SQLServerAuthStore(account_engine).register(name, email, password, confirmation)


def test_sql_idle_absolute_and_session_limit(account_engine):
    now = [1000000]
    store = SQLServerAuthStore(account_engine, clock=lambda:now[0])
    store.register('Test User', 'test@example.test', PASSWORD, PASSWORD)
    tokens = []
    for _ in range(6):
        now[0] += 1
        tokens.append(store.login('test@example.test', PASSWORD)[0])
    assert store.session(tokens[0], touch=False) is None
    assert all(store.session(t, touch=False) for t in tokens[1:])
    now[0] += SESSION_IDLE_SECONDS
    assert store.session(tokens[-1], touch=False) is None
    token = store.login('test@example.test', PASSWORD)[0]
    for _ in range(17):
        now[0] += 1700
        result = store.session(token)
    assert result is None


def test_sql_csrf_tampering_and_expiry(account_engine):
    now = [10000]
    store = SQLServerAuthStore(account_engine, clock=lambda:now[0])
    token = store.issue_csrf()
    assert store.valid_csrf(token, token)
    assert not store.valid_csrf(token+'x', token+'x')
    now[0] += 3601
    assert not store.valid_csrf(token, token)


def test_legacy_accounts_preserve_hashes_not_sessions(account_engine, tmp_path):
    path = tmp_path / 'legacy.db'
    legacy = AuthStore(path)
    legacy.register('Existing User', 'old@example.test', PASSWORD, PASSWORD)
    old_token = legacy.login('old@example.test', PASSWORD)[0]
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    assert migrate_legacy_accounts(account_engine, path) == 1
    store = SQLServerAuthStore(account_engine)
    assert store.session(old_token) is None
    assert store.login('old@example.test', PASSWORD)
    with pytest.raises(ValueError):
        migrate_legacy_accounts(account_engine, path)
    assert before == hashlib.sha256(path.read_bytes()).hexdigest()


def source_fixture():
    when = pd.Timestamp('2026-08-31')
    pair = {'date':when, 'store_id':'S001', 'product_id':'P001'}
    records = {
        'suppliers':[{'supplier_id':'SUP001'}], 'stores':[{'store_id':'S001','city_he':'\u05d7\u05d9\u05e4\u05d4'}],
        'products':[{'product_id':'P001','primary_supplier_id':'SUP001','product_name_he':'\u05d7\u05dc\u05d1','category_he':'Dairy'}],
        'calendar':[{'date':when,'event_name_he':None,'event_type':None}],
        'promotions':[{'promotion_id':'PR1','product_id':'P001'}],
        'sales':[{**pair,'units_sold':4}],
        'inventory':[{**pair,'opening_stock_units':10,'received_units':2,'waste_units':1,'sold_units':4,
                      'returned_units':1,'closing_stock_units':8,'in_transit_units':0}],
        'orders':[{'purchase_order_id':'PO1','store_id':'S001','supplier_id':'SUP001'}],
        'order_lines':[{'line_id':'L1','purchase_order_id':'PO1','product_id':'P001'}],
        'movements':[{'movement_id':'M1', **pair}],
        'holdout':[{**pair,'predicted_units_sold':float('nan')}],
    }
    return {key:pd.DataFrame(value) for key,value in records.items()}


@pytest.fixture
def retail_engine(tmp_path):
    engine = sa.create_engine('sqlite:///' + str(tmp_path / 'retail_fixture.db'))
    @sa.event.listens_for(engine, 'connect')
    def fk_on(connection, _):
        connection.execute('PRAGMA foreign_keys=ON')
    yield engine
    engine.dispose()


def test_non_sqlserver_rejected_without_explicit_fixture(retail_engine):
    with pytest.raises(ValueError):
        import_or_verify(retail_engine, source_fixture())
    with pytest.raises(ValueError):
        verify_connection(retail_engine)


def test_tsql_source_schema_compiles():
    meta = project_schema(source_fixture())
    assert len(meta.tables) == 11
    for table in meta.sorted_tables:
        sql = str(CreateTable(table).compile(dialect=mssql.dialect()))
        assert 'dbo.' in sql and 'PRIMARY KEY' in sql
        assert 'PRAGMA' not in sql and 'IF NOT EXISTS' not in sql


def test_import_readback_repeat_no_overwrite(retail_engine):
    source = source_fixture()
    first = import_or_verify(retail_engine, source, _test_backend=True)
    second = import_or_verify(retail_engine, source, _test_backend=True)
    assert first['total_rows'] == 11 and first['created_source_tables']
    assert not second['created_source_tables']
    assert all(row['values_match'] for row in second['tables'])
    assert {'app_users','app_sessions'} <= set(sa.inspect(retail_engine).get_table_names())


def test_check_only_creates_nothing(retail_engine):
    with pytest.raises(ValueError):
        import_or_verify(retail_engine, source_fixture(), check_only=True, _test_backend=True)
    assert not sa.inspect(retail_engine).get_table_names()


def test_partial_database_is_not_overwritten(retail_engine):
    with retail_engine.begin() as c:
        c.exec_driver_sql('CREATE TABLE sales (marker TEXT)')
        c.exec_driver_sql("INSERT INTO sales VALUES ('keep me')")
    with pytest.raises(ValueError):
        import_or_verify(retail_engine, source_fixture(), _test_backend=True)
    with retail_engine.connect() as c:
        assert c.exec_driver_sql('SELECT marker FROM sales').scalar_one() == 'keep me'


def test_existing_value_mismatch_is_not_repaired(retail_engine):
    source = source_fixture()
    import_or_verify(retail_engine, source, _test_backend=True)
    with retail_engine.begin() as c:
        c.exec_driver_sql('UPDATE sales SET units_sold=99')
    with pytest.raises(ValueError):
        import_or_verify(retail_engine, source, _test_backend=True)
    with retail_engine.connect() as c:
        assert c.exec_driver_sql('SELECT units_sold FROM sales').scalar_one() == 99


def test_invalid_inventory_transaction_rolls_back_rows(retail_engine):
    source = source_fixture()
    source['inventory'].loc[0,'closing_stock_units'] = 99
    with pytest.raises(sa.exc.IntegrityError):
        import_or_verify(retail_engine, source, _test_backend=True)
    # SQLite DDL semantics are not SQL Server DDL semantics; only assert row rollback here.
    with retail_engine.connect() as c:
        for name in sa.inspect(c).get_table_names():
            table = sa.Table(name, sa.MetaData(), autoload_with=c)
            assert c.execute(sa.select(sa.func.count()).select_from(table)).scalar_one() == 0


def test_legacy_artifacts_stay_numerically_identical():
    paths = [ROOT / p for p in ('outputs/recommendations.csv','outputs/holdout_predictions.csv','database/stockwise.db')]
    if not all(p.exists() for p in paths):
        pytest.skip('Supplied package is needed for source-output regression.')
    before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
    data = DashboardData(ROOT)
    original = pd.read_csv(paths[0], encoding='utf-8-sig').fillna('')
    actual = pd.DataFrame(data.inventory())[original.columns]
    pd.testing.assert_frame_equal(original, actual, check_dtype=False)
    assert len(data.forecast('S001','P001')['forecast']) == 61
    assert before == [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]


class Client:
    def __init__(self, server):
        self.base = f'http://127.0.0.1:{server.server_port}'
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf = ''
    def request(self, path, body=None, headers=None):
        h = {} if body is None else {'Origin':self.base,'Content-Type':'application/json','X-CSRF-Token':self.csrf}
        request = urllib.request.Request(self.base+path, data=None if body is None else json.dumps(body).encode(),
                                         headers={**h, **(headers or {})})
        try:
            response = self.opener.open(request)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            raw = response.read()
            try:
                payload = json.loads(raw)
            except ValueError:
                payload = raw
            return response.status, payload


def test_http_legacy_auth_and_new_asset_are_protected(tmp_path):
    import shutil
    shutil.copytree(ROOT/'web', tmp_path/'web')
    server = create_server(0, tmp_path)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        c = Client(server)
        assert c.request('/api/meta')[0] == 401
        assert c.request('/storage-settings.js')[0] == 401
        assert c.request('/config/sqlserver.local.json')[0] == 404
        c.csrf = c.request('/api/auth/csrf')[1]['csrf_token']
        details = {'name':'Test User','email':'http@example.test','password':PASSWORD,'confirm_password':PASSWORD}
        assert c.request('/api/auth/register', details)[0] == 201
        assert c.request('/api/meta')[0] == 401
        assert c.request('/api/auth/login', details, {'Origin':'http://evil.example'})[0] == 403
        assert c.request('/api/auth/login', details)[0] == 200
        assert c.request('/storage-settings.js')[0] == 200
        assert c.request('/api/meta')[0] == 503
        assert c.request('/api/auth/logout', {})[0] == 200
        assert c.request('/api/export')[0] == 401
    finally:
        server.shutdown();server.server_close();thread.join(timeout=3)


def test_cli_default_does_not_silently_create_sqlite(tmp_path):
    text = (ROOT/'run_dashboard.py').read_text()
    assert "parser.add_argument('--legacy-sqlite'" in text
    assert 'if not args.legacy_sqlite:' in text and 'engine = make_engine(ROOT)' in text
    assert 'No SQLite fallback was attempted' in text
    assert 'config/sqlserver.local.json' in (ROOT/'.gitignore').read_text()


def test_sql_style_history_adapter_serializes_dates_without_legacy_open(monkeypatch):
    from types import SimpleNamespace
    import stockwise.webdata as module
    if not (ROOT/'outputs/recommendations.csv').exists():
        pytest.skip('Supplied outputs required for adapter regression.')
    # An explicit offline query fixture, NOT an ODBC/SQL Server integration test.
    engine = sa.create_engine('sqlite://')
    with engine.begin() as c:
        c.exec_driver_sql("ATTACH DATABASE ':memory:' AS dbo")
        c.exec_driver_sql('CREATE TABLE dbo.products(product_id TEXT, category_he TEXT)')
        c.exec_driver_sql("INSERT INTO dbo.products VALUES ('P001','Fixture category')")
        c.exec_driver_sql('CREATE TABLE dbo.sales(date TEXT, store_id TEXT, product_id TEXT, units_sold INTEGER)')
        c.exec_driver_sql("INSERT INTO dbo.sales VALUES ('2026-08-31','S001','P001',17)")
    fake = SimpleNamespace(dialect=SimpleNamespace(name='mssql'), connect=engine.connect)
    def forbidden(*args, **kwargs):
        raise AssertionError('Legacy .db access is forbidden in configured SQL mode')
    monkeypatch.setattr(module, 'sqlite3', SimpleNamespace(connect=forbidden))
    try:
        data = DashboardData(ROOT, engine=fake)
        result = data.forecast('S001','P001')
        assert result['history'] == [{'date':'2026-08-31','units_sold':17}]
        assert data.meta()['database_engine'] == 'SQL Server'
        assert data.inventory('S001','P001')[0]['category_he'] == 'Fixture category'
    finally:
        engine.dispose()


def test_settings_extension_uses_reported_backend():
    import shutil
    if not shutil.which('node'):
        pytest.skip('Node is needed for the settings-renderer contract check.')
    script = r'''
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const ctx = {settings:()=>'', state:{loading:true, error:'', route:'overview', density:'comfortable', user:{name:'Test',email:'test@example.test'},meta:{database_engine:'SQL Server',account_storage:'dbo.app_users / dbo.app_sessions',as_of:'2026-08-31',decision_date:'2026-09-01',model:'lightgbm'}},
 e:x=>String(x??''), heading:(...a)=>a.join(' '), metric:(...a)=>a.join(' '),table:(...a)=>JSON.stringify(a),modelName:x=>x,options:()=>''};
vm.createContext(ctx); vm.runInContext(fs.readFileSync('web/storage-settings.js','utf8'),ctx);
assert(ctx.settings().includes('SQL Server'));assert(ctx.settings().includes('dbo.app_users'));
ctx.state.meta.database_engine='SQLite (legacy)';ctx.state.meta.account_storage='database/users.db';
const legacy=ctx.settings();assert(legacy.includes('SQLite (legacy)'));assert(!legacy.includes('dbo.app_users'));
'''
    subprocess.run(['node','-e',script], cwd=ROOT, check=True, capture_output=True)
