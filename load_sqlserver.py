"""Import original project data to a dedicated SQL Server database; never overwrite tables."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
from stockwise.data import load_data, dump_json
from stockwise.sqlserver import make_engine, verify_connection
from stockwise.sqlserver_data import import_or_verify
from stockwise.auth_sqlserver import migrate_legacy_accounts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-only', action='store_true', help='Verify all source values without importing data or creating tables')
    parser.add_argument('--migrate-users', action='store_true', help='Copy existing local password hashes to EMPTY SQL account tables; sessions are not copied')
    args = parser.parse_args()
    if args.check_only and args.migrate_users:
        parser.error('--check-only cannot be combined with --migrate-users')
    engine = None
    try:
        engine = make_engine(ROOT)
        info = verify_connection(engine)
        tables = load_data(ROOT)
        print('Connected to SQL Server. Importing/verifying all original source tables...', flush=True)
        result = import_or_verify(engine, tables, check_only=args.check_only)
        if args.migrate_users:
            result['account_count'] = migrate_legacy_accounts(engine, ROOT / 'database/users.db')
            result['accounts_migrated'] = True
        result['sqlserver_version'] = info['version']
        dump_json(result, ROOT / 'reports/sqlserver_migration.json')
        print(f"Verified {len(result['tables'])} source tables and {result['total_rows']:,} rows.")
        print('Source files and saved experiment outputs were not changed. No models were trained.')
        print('See reports/sqlserver_migration.json. Next: python run_dashboard.py')
    except Exception as exc:
        # DB exceptions can contain credentials/connection details; never echo them.
        raise SystemExit('SQL Server setup/check failed (' + type(exc).__name__ + '). '
            'Check docs/SQL_SERVER.md: server, database, ODBC driver, authentication, '
            'certificate, permissions and existing tables. No source files were deleted.') from None
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == '__main__':
    main()
