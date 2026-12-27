"""Non-destructive SQL Server import and read-back verification of source tables."""
from pathlib import Path
import pandas as pd
import sqlalchemy as sa
from .data import KEYS
from .database import build_schema, ORDER
from .auth_sqlserver import account_schema


def project_schema(tables, schema='dbo'):
    original = build_schema(tables)
    metadata = sa.MetaData(schema=schema)
    for name in ORDER:
        original.tables[name].to_metadata(metadata, schema=schema)
    return metadata


def normalized(frame):
    frame = frame.copy()
    for column in frame:
        if column == 'date' or column.endswith('_date'):
            frame[column] = pd.to_datetime(frame[column], errors='raise')
    return frame


def verify_tables(connection, tables, metadata):
    results = []
    for name in ORDER:
        table = metadata.tables[f'{metadata.schema}.{name}' if metadata.schema else name]
        expected = normalized(tables[name]).sort_values(KEYS[name]).reset_index(drop=True)
        actual = normalized(pd.read_sql(sa.select(table).order_by(*(table.c[k] for k in KEYS[name])), connection))
        actual = actual[expected.columns].reset_index(drop=True)
        for column in expected:
            if pd.api.types.is_numeric_dtype(expected[column]):
                actual[column] = pd.to_numeric(actual[column], errors='raise')
        try:
            pd.testing.assert_frame_equal(expected, actual, check_dtype=False, check_exact=False,
                                          rtol=1e-12, atol=1e-12)
        except AssertionError as exc:
            raise ValueError(f'Database read-back differs from source table {name}. No replacement is performed.') from exc
        results.append({'table': name, 'expected': len(expected), 'actual': len(actual), 'values_match': True})
    return results


def import_or_verify(engine, tables, *, check_only=False, _test_backend=False):
    """All source inserts and DDL in one transaction. Never truncate/drop existing data.

    An existing complete database is verified, not overwritten. Partial schemas are rejected.
    _test_backend is only for isolated SQLite unit fixtures, never for launcher/config fallback.
    """
    if engine.dialect.name != 'mssql' and not _test_backend:
        raise ValueError('SQL Server is required.')
    schema = 'dbo' if engine.dialect.name == 'mssql' else None
    metadata = project_schema(tables, schema)
    accounts, _, _ = account_schema(schema)
    with engine.begin() as connection:
        if engine.dialect.name == 'mssql' and not check_only:
            # Avoid concurrent setup races without creating unrelated objects.
            rc = connection.execute(sa.text("SET NOCOUNT ON; DECLARE @r int; EXEC @r = sys.sp_getapplock "
                "@Resource='StockWiseSchemaSetup', @LockMode='Exclusive', @LockOwner='Transaction', "
                "@LockTimeout=10000; SELECT @r")).scalar_one()
            if rc < 0:
                raise ValueError('Another database setup is running. Retry after it finishes.')
        existing = set(sa.inspect(connection).get_table_names(schema=schema))
        present = existing.intersection(ORDER)
        if present and present != set(ORDER):
            raise ValueError('Partial project schema found. Use a new dedicated empty database; nothing was deleted.')
        created = not present
        if created and check_only:
            raise ValueError('Project tables are missing. Run load_sqlserver.py first.')
        if created:
            if existing - {'app_users', 'app_sessions'}:
                raise ValueError('The target contains unrelated tables. Use a dedicated empty database.')
            metadata.create_all(connection)
            for name in ORDER:
                frame = tables[name].copy()
                for column in frame:
                    if pd.api.types.is_datetime64_any_dtype(frame[column]):
                        frame[column] = frame[column].dt.date
                frame = frame.astype(object).where(pd.notna(frame), None)
                table = metadata.tables[f'{schema}.{name}' if schema else name]
                # One SQL INSERT template, many parameter sets, bounded memory/parameter use.
                for start in range(0, len(frame), 500):
                    records = frame.iloc[start:start + 500].to_dict('records')
                    if records:
                        connection.execute(table.insert(), records)
        results = verify_tables(connection, tables, metadata)
        if not check_only:
            accounts.create_all(connection)
        if engine.dialect.name == 'mssql':
            bad_constraints = connection.execute(sa.text(
                "SELECT COUNT(*) FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1"
            )).scalar_one()
            if bad_constraints:
                raise ValueError('Disabled or untrusted foreign keys found. Review the dedicated database.')
    return {'engine': engine.dialect.name, 'created_source_tables': created, 'tables': results,
            'total_rows': sum(row['actual'] for row in results), 'source_values_verified': True,
            'accounts_migrated': False, 'models_retrained': False}
