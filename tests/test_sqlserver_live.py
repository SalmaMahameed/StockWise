"""Opt-in real SQL Server tests. Never run against the team's normal database.

Set STOCKWISE_SQLSERVER_LIVE_TESTS=1 and configure a dedicated database whose
name ends in _Test. Source data and saved outputs must already be installed.
"""
import os
from pathlib import Path
import secrets
import sys
import threading
import uuid

import pytest
import sqlalchemy as sa

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from stockwise.sqlserver import settings, make_engine, verify_connection
from stockwise.sqlserver_data import import_or_verify
from stockwise.auth_sqlserver import SQLServerAuthStore
from stockwise.data import load_data
from run_dashboard import create_server
from test_sqlserver_migration import Client

pytestmark = pytest.mark.skipif(os.environ.get('STOCKWISE_SQLSERVER_LIVE_TESTS') != '1',
                               reason='Requires an explicitly configured real SQL Server test database.')


@pytest.fixture(scope='module')
def live_engine():
    config = settings(ROOT)
    if not config['database'].lower().endswith('_test'):
        pytest.fail('Live tests require a dedicated database ending in _Test; no normal database is modified.')
    engine = make_engine(ROOT)
    try:
        verify_connection(engine)
        import_or_verify(engine, load_data(ROOT))
        yield engine
    finally:
        engine.dispose()


def test_live_source_readback(live_engine):
    result = import_or_verify(live_engine, load_data(ROOT), check_only=True)
    assert result['source_values_verified'] and len(result['tables']) == 11
    assert not result['created_source_tables']


def test_live_accounts_and_authenticated_data(live_engine):
    email = 'migration-' + uuid.uuid4().hex + '@example.test'
    password = secrets.token_urlsafe(32)
    server = create_server(0, ROOT, sql_engine=live_engine)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        client = Client(server)
        assert client.request('/api/inventory')[0] == 401
        client.csrf = client.request('/api/auth/csrf')[1]['csrf_token']
        body = {'name':'Temporary migration test', 'email':email, 'password':password, 'confirm_password':password}
        assert client.request('/api/auth/register', body)[0] == 201
        assert client.request('/api/inventory')[0] == 401
        assert client.request('/api/auth/login', body)[0] == 200
        status, meta = client.request('/api/meta')
        assert status == 200 and meta['database_engine'] == 'SQL Server'
        status, rows = client.request('/api/inventory')
        assert status == 200 and len(rows) == 240
        status, forecast = client.request('/api/forecast?store=S001&product=P001')
        assert status == 200 and len(forecast['forecast']) == 61 and len(forecast['history']) > 0
        assert all(isinstance(row['date'], str) for row in forecast['history'])
        assert client.request('/api/export')[0] == 200
        assert client.request('/api/auth/logout', {})[0] == 200
        assert client.request('/api/export')[0] == 401
    finally:
        server.shutdown();server.server_close();worker.join(timeout=5)
        # Remove only this test's account. Existing users/data are never cleared.
        users = server.auth_store.users
        with live_engine.begin() as connection:
            connection.execute(users.delete().where(users.c.email == email))
