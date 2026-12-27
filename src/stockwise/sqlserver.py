"""SQL Server configuration and connection factory. Never fall back to SQLite.

Only non-secret settings may be saved in config/sqlserver.local.json.
SQL-login credentials, when needed, are read from environment variables only.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Mapping

import sqlalchemy as sa
from sqlalchemy.engine import Engine, URL

CONFIG_FILE = Path('config/sqlserver.local.json')
DEFAULT_DRIVER = 'ODBC Driver 18 for SQL Server'
SYSTEM_DATABASES = {'master', 'model', 'msdb', 'tempdb'}


def settings(root: Path, environ: Mapping[str, str] | None = None) -> dict:
    env = os.environ if environ is None else environ
    path = Path(root) / CONFIG_FILE
    saved = json.loads(path.read_text(encoding='utf-8-sig')) if path.is_file() else {}
    allowed = {'server', 'database', 'driver', 'trust_server_certificate'}
    if not isinstance(saved, dict) or set(saved) - allowed:
        raise ValueError('Invalid local SQL Server settings. Do not save credentials in this file.')
    config = {
        'server': env.get('STOCKWISE_SQLSERVER_SERVER', saved.get('server', '')),
        'database': env.get('STOCKWISE_SQLSERVER_DATABASE', saved.get('database', 'StockWise')),
        'driver': env.get('STOCKWISE_SQLSERVER_DRIVER', saved.get('driver', DEFAULT_DRIVER)),
        'trust_server_certificate': saved.get('trust_server_certificate', False),
    }
    trust = env.get('STOCKWISE_SQLSERVER_TRUST_CERTIFICATE')
    if trust is not None:
        if trust.lower() not in {'yes', 'no', 'true', 'false', '1', '0'}:
            raise ValueError('STOCKWISE_SQLSERVER_TRUST_CERTIFICATE must be yes or no.')
        config['trust_server_certificate'] = trust.lower() in {'yes', 'true', '1'}
    if type(config['trust_server_certificate']) is not bool:
        raise ValueError('trust_server_certificate must be a JSON boolean.')
    for key in ('server', 'database', 'driver'):
        value = config[key]
        if not isinstance(value, str) or not value.strip() or len(value) > 250 \
                or any(c in value for c in '\r\n\x00;{}'):
            raise ValueError(f'Configure a valid SQL Server {key}; run configure_sqlserver.py.')
        config[key] = value.strip()
    if config['database'].casefold() in SYSTEM_DATABASES:
        raise ValueError('Use a dedicated project database, never a SQL Server system database.')
    if config['driver'] not in {'ODBC Driver 17 for SQL Server', DEFAULT_DRIVER}:
        raise ValueError('Use Microsoft ODBC Driver 17 or 18 for SQL Server.')
    return config


def connection_url(config: dict, environ: Mapping[str, str] | None = None) -> URL:
    """URL.create quotes credentials correctly; do not log this URL or its query."""
    env = os.environ if environ is None else environ
    username = env.get('STOCKWISE_SQLSERVER_USERNAME')
    password = env.get('STOCKWISE_SQLSERVER_PASSWORD')
    if bool(username) != bool(password):
        raise ValueError('Set both SQL-login credential variables, or neither for Windows authentication.')
    query = {'driver': config['driver'], 'Encrypt': 'yes',
             'TrustServerCertificate': 'yes' if config['trust_server_certificate'] else 'no'}
    # The mssql+pyodbc dialect adds Trusted_Connection=Yes when username is absent.
    return URL.create('mssql+pyodbc', username=username, password=password,
                      host=config['server'], database=config['database'], query=query)


def make_engine(root: Path) -> Engine:
    config = settings(root)
    try:
        import pyodbc
    except ImportError as exc:
        raise RuntimeError('Install requirements_sqlserver.txt in the project environment.') from exc
    if config['driver'] not in pyodbc.drivers():
        raise RuntimeError('Install the Microsoft ODBC driver selected in the local configuration.')
    # Fixed-size executemany batches avoid SQL Server's parameter limit for multi-value INSERT.
    return sa.create_engine(connection_url(config), pool_pre_ping=True, hide_parameters=True,
                            fast_executemany=True, use_insertmanyvalues=False,
                            connect_args={'timeout': 10})


def verify_connection(engine: Engine) -> dict:
    if engine.dialect.name != 'mssql':
        raise ValueError('This operation requires SQL Server; SQLite fallback is not permitted.')
    with engine.connect() as connection:
        row = connection.execute(sa.text(
            "SELECT DB_NAME() AS database_name, CAST(SERVERPROPERTY('ProductVersion') AS varchar(128)) AS version"
        )).mappings().one()
        if row['database_name'].casefold() in SYSTEM_DATABASES:
            raise ValueError('Refusing a system database.')
        return dict(row)
