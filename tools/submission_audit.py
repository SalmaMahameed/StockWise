"""Check saved Semester A evidence without training models or changing source data.

Run from a StockWise checkout: python tools/submission_audit.py
The optional --root argument supports a separately installed demonstration folder.
Only reports/submission_audit.json is written. Account databases are never read.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
MODELS = {'seasonal_naive', 'weekday_mean4', 'lightgbm', 'xgboost'}


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            raise ValueError(f'{path.name}: missing header')
        return list(reader)


def finite(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError('Non-finite numerical value')
    return number


def aggregate(predictions, products, suffix=None):
    totals = defaultdict(lambda: [0, 0.0, 0.0, 0.0])
    for row in predictions:
        actual, predicted = finite(row['actual']), finite(row['prediction'])
        key = (row['fold'], row['model'])
        if suffix:
            value = products[row['product_id']]['category_he'] if suffix == 'category_he' else row[suffix]
            key += (value,)
        count, absolute, signed, volume = totals[key]
        error = predicted - actual
        totals[key] = [count + 1, absolute + abs(error), signed + error, volume + actual]
    return totals


def verify_metrics(reported, totals, suffix=None):
    seen = set()
    for row in reported:
        key = (row['fold'], row['model']) + ((row[suffix],) if suffix else ())
        if key in seen or key not in totals:
            raise ValueError('Duplicate or unexpected metric group')
        seen.add(key)
        count, absolute, signed, volume = totals[key]
        expected = {'MAE': absolute/count, 'Bias': signed/count}
        if int(row['n']) != count:
            raise ValueError(f'Observation count mismatch: {key}')
        if volume > 0:
            expected['WAPE'] = 100 * absolute / volume
        elif row.get('WAPE', '').strip():
            raise ValueError('WAPE must be unavailable for zero actual volume')
        for field, value in expected.items():
            if not math.isclose(finite(row[field]), value, abs_tol=1e-5, rel_tol=1e-7):
                raise ValueError(f'{field} mismatch: {key}')
    if seen != set(totals):
        raise ValueError('Missing metric groups')


def verify_holdout(template, forecast):
    fields = ['date', 'store_id', 'product_id', 'predicted_units_sold']
    if not template or not forecast or list(forecast[0]) != fields:
        raise ValueError('Unexpected holdout columns or empty input')
    key = lambda row: tuple(row[name] for name in fields[:3])
    keys = [key(row) for row in forecast]
    if keys != [key(row) for row in template] or len(keys) != 14640 or len(set(keys)) != len(keys):
        raise ValueError('Holdout keys, order, row count or uniqueness do not match')
    if any(finite(row['predicted_units_sold']) < 0 for row in forecast):
        raise ValueError('Negative holdout prediction')
    if any(row['predicted_units_sold'].strip() for row in template):
        raise ValueError('Expected an unlabeled holdout template')


def audit(root: Path) -> dict:
    root = root.resolve()
    checks = []
    def check(name, operation):
        try:
            detail = operation()
            checks.append({'check': name, 'status': 'passed', 'details': detail or 'Verified'})
        except (OSError, ValueError, KeyError, sqlite3.Error, TypeError) as error:
            checks.append({'check': name, 'status': 'failed', 'details': str(error)})
    try:
        products = {r['product_id']: r for r in rows(root / 'data/raw/products.csv')}
        predictions = rows(root / 'outputs/validation_predictions.csv')
    except (OSError, ValueError, KeyError) as error:
        return {'status': 'failed', 'checks': [{'check': 'Required local evidence', 'status': 'failed', 'details': str(error)}]}

    def source_hashes():
        manifest = json.loads((root / 'reports/source_manifest.json').read_text(encoding='utf8'))
        for entry in manifest:
            path = root / 'data/raw' / entry['file']
            if hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
                raise ValueError(f'Source hash mismatch: {entry["file"]}')
        return f'{len(manifest)} source files match the recorded manifest'
    check('Source files match the recorded experiment', source_hashes)

    def coverage():
        counts = defaultdict(int)
        for row in predictions:
            if row['date'] > '2026-08-31' or row['date'] <= row['origin']:
                raise ValueError('Invalid chronological validation date')
            counts[(row['fold'], row['model'])] += 1
        expected = {(str(fold), model) for fold in (1, 2, 3) for model in MODELS}
        if set(counts) != expected or any(n != 14640 for n in counts.values()):
            raise ValueError('Validation must contain 12 groups of 14,640 observations')
        return 'Three validation windows; four models; 175,680 saved predictions'
    check('Chronological validation coverage', coverage)
    for filename, suffix in [('validation_metrics.csv', None), ('metrics_by_store.csv', 'store_id'),
                             ('metrics_by_category.csv', 'category_he'), ('metrics_by_product.csv', 'product_id')]:
        check(f'Metrics recomputed: {filename}', lambda filename=filename, suffix=suffix:
              verify_metrics(rows(root / 'reports' / filename), aggregate(predictions, products, suffix), suffix))
    check('Holdout format, keys and values', lambda: verify_holdout(
        rows(root / 'data/raw/holdout_prediction_template.csv'), rows(root / 'outputs/holdout_predictions.csv')))

    def inventory():
        records = rows(root / 'outputs/recommendations.csv')
        if len(records) != 240 or len({(r['store_id'], r['product_id']) for r in records}) != 240:
            raise ValueError('Expected 240 unique recommendation pairs')
        blocked = orders = 0
        for row in records:
            quantity, pack = finite(row['recommended_units']), finite(row['order_pack_size'])
            if quantity < 0 or pack <= 0 or quantity % pack != 0:
                raise ValueError('Invalid order quantity or pack rounding')
            inconsistent = finite(row['in_transit_units']) != finite(row['pending_orders_units'])
            if inconsistent:
                blocked += 1
                if quantity != 0:
                    raise ValueError('Inconsistent pair has an automatic order')
            orders += quantity > 0
        return f'{blocked} inconsistent pairs blocked; {orders} positive order suggestions'
    check('Purchasing guard and pack rounding', inventory)

    def database():
        uri = (root / 'database/stockwise.db').resolve().as_uri() + '?mode=ro'
        with sqlite3.connect(uri, uri=True) as conn:
            if conn.execute('PRAGMA quick_check').fetchone()[0] != 'ok' or conn.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('SQLite integrity check failed')
            count = conn.execute('SELECT COUNT(*) FROM sales').fetchone()[0]
            if count != 233760:
                raise ValueError('Unexpected historical sales count')
        return 'Read-only integrity check; 233,760 historical sales rows'
    check('Retail database integrity', database)
    return {'checked_at_utc': datetime.now(timezone.utc).isoformat(),
            'status': 'passed' if all(c['status'] == 'passed' for c in checks) else 'failed',
            'checks': checks, 'model_training_performed': False, 'holdout_truth_used': False,
            'account_database_accessed': False,
            'scope': 'Consistency of supplied saved evidence; not a Windows acceptance, security or supervisor approval.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    report = audit(args.root)
    target = args.root / 'reports/submission_audit.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf8')
    for item in report['checks']:
        print(f"{item['status'].upper()}: {item['check']} - {item['details']}")
    print(f'Audit written to {target}')
    return 0 if report['status'] == 'passed' else 1

if __name__ == '__main__':
    sys.exit(main())
