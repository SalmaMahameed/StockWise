"""Save non-secret SQL Server settings. Windows authentication is the default."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
from stockwise.sqlserver import CONFIG_FILE, DEFAULT_DRIVER, settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--server', help='Exact Server name shown in SSMS, for example .\\SQLEXPRESS')
    parser.add_argument('--database', default='StockWise')
    parser.add_argument('--driver', default=DEFAULT_DRIVER)
    parser.add_argument('--trust-server-certificate', action='store_true',
                        help='Explicitly skip certificate validation for a trusted local development server only')
    parser.add_argument('--replace', action='store_true', help='Replace an existing non-secret local configuration')
    args = parser.parse_args()
    server = args.server or input('Server name from SSMS (no password): ').strip()
    path = ROOT / CONFIG_FILE
    if path.exists() and not args.replace:
        parser.error('Local configuration already exists. Review it, or use --replace deliberately.')
    config = {'server': server, 'database': args.database, 'driver': args.driver,
              'trust_server_certificate': args.trust_server_certificate}
    # Validate before writing; no login or password is ever saved here.
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        candidate = Path(tmp) / CONFIG_FILE
        candidate.parent.mkdir(parents=True)
        candidate.write_text(json.dumps(config), encoding='utf8')
        settings(Path(tmp), {})
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(config, indent=2) + '\n', encoding='utf8')
    print('Saved config/sqlserver.local.json (ignored by Git).')
    if args.trust_server_certificate:
        print('WARNING: certificate validation is disabled explicitly. Use only your trusted local development server.')
    print('Create the database in SSMS, then run: python load_sqlserver.py')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError):
        raise SystemExit('Configuration failed. Check the server/database values and local file permissions.')
