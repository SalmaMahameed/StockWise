"""Reproducible experiments with SQL Server storage; saved outputs are replaced only on explicit execution."""
from pathlib import Path
import argparse
import sys
import time
import platform
import importlib.metadata
import datetime
import shutil

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
from stockwise.data import load_data, save_csv, dump_json, source_manifest
from stockwise.quality import check_quality
from stockwise.eda import run_eda
from stockwise.database import create_database
from stockwise.forecast import run_forecasting
from stockwise.inventory import produce_recommendations, simulate, plan_order


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--legacy-sqlite', action='store_true', help='Explicit historical reproduction, not SQL Server')
    parser.add_argument('--rebuild-db', action='store_true', help='Legacy SQLite only: back up before rebuilding')
    parser.add_argument('--skip-charts', action='store_true')
    args = parser.parse_args()
    if args.rebuild_db and not args.legacy_sqlite:
        parser.error('SQL Server tables are never dropped. Use a new empty project database for a new dataset.')
    start = time.perf_counter()
    for name in ['reports', 'reports/figures', 'models', 'outputs', 'database']:
        (ROOT / name).mkdir(parents=True, exist_ok=True)
    tables = load_data(ROOT)
    quality = check_quality(tables)
    if quality['status'].eq('failed').any():
        raise SystemExit('Structural source validation failed. No forecasts were produced.')
    if args.legacy_sqlite:
        db = ROOT / 'database/stockwise.db'
        if db.exists() and args.rebuild_db:
            stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
            shutil.move(str(db), str(db.with_suffix('.' + stamp + '.bak')))
        if not db.exists():
            create_database(tables, ROOT)
        backend = 'SQLite (explicit legacy mode)'
    else:
        from stockwise.sqlserver import make_engine, verify_connection
        from stockwise.sqlserver_data import import_or_verify
        engine = None
        try:
            engine = make_engine(ROOT)
            verify_connection(engine)
            result = import_or_verify(engine, tables)
            dump_json(result, ROOT / 'reports/sqlserver_migration.json')
        except Exception as exc:
            raise SystemExit('SQL Server preparation failed (' + type(exc).__name__ +
                             '). See docs/SQL_SERVER.md. No forecasts were regenerated.') from None
        finally:
            if engine is not None:
                engine.dispose()
        backend = 'SQL Server'
    save_csv(quality, ROOT / 'reports/data_quality.csv')
    dump_json(source_manifest(ROOT), ROOT / 'reports/source_manifest.json')
    run_eda(tables, ROOT)
    results = run_forecasting(tables, ROOT)
    produce_recommendations(tables, results, ROOT)
    simulate(tables, results, ROOT)
    import numpy as np
    import pandas as pd
    scenarios = []
    for name, hand, order in [('Low stock - test fixture', 0, 0), ('Sufficient stock - test fixture', 1000, 0),
                              ('In-transit order - test fixture', 0, 300)]:
        scenarios.append({'scenario_he': name, 'synthetic_test_fixture': True, 'on_hand': hand, 'on_order': order,
            'mean_forecast': 10, 'pack_size': 6, **plan_order(np.full(61, 10.), hand, order, 3, 1, 3, 6)})
    save_csv(pd.DataFrame(scenarios), ROOT / 'outputs/demo_scenarios.csv')
    if not args.skip_charts:
        from stockwise.charts import make_charts
        make_charts(ROOT)
    versions = {name: importlib.metadata.version(name) for name in
                ['numpy','pandas','scikit-learn','lightgbm','xgboost','SQLAlchemy','matplotlib','pytest']}
    dump_json({'run_time_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'python': platform.python_version(), 'platform': platform.platform(), 'versions': versions, 'seed': 42,
        'seconds': round(time.perf_counter() - start, 2), 'selected_model': results['selected'],
        'holdout_labels_used': False, 'source': 'Supervisor-provided synthetic dataset',
        'executed_database': backend, 'sql_server_executed': not args.legacy_sqlite,
        'ui': 'Local HTML/CSS/JavaScript with Python server', 'forecast_origin': '2026-08-31',
        'forecast_horizon_days': 61}, ROOT / 'reports/experiment_metadata.json')
    print('Pipeline completed. Review reports, outputs and the reconciliation warning.')


if __name__ == '__main__':
    main()
