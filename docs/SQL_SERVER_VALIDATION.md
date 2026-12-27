# SQL Server migration validation

## What was executed here

- 36 offline tests in `tests/test_sqlserver_migration.py` passed.
- Python compilation of changed modules passed.
- JavaScript syntax check of `web/storage-settings.js` passed.
- T-SQL schema compilation covers the 11 supplied source tables and two account tables.
- Existing recommendation values and saved 61-day forecasts were read without changing
  the source artifacts; no forecasting training or simulation was rerun.

The offline account/import tests use temporary SQLite engines to exercise SQLAlchemy logic.
This is **not a SQL Server integration result**. A schema test caught the generic binary
mapping and the SQL Server variant was corrected to VARBINARY(16)/VARBINARY(32).
The HTTP regression test runs the explicit legacy factory; it verifies protection and
sanitized errors, not the pyodbc connection. No Windows or SSMS test was performed here.

## Required real-server acceptance gate

SQL Server and a Microsoft ODBC driver are not available in this execution environment.
The candidate must be tested on the team's instance before merge or submission claims.
Use `docs/SQL_SERVER.md` to import and verify the supplied files, then demonstrate the
registration/login/data/logout flow. Preserve SQL logs privately without credentials.

Two opt-in integration tests are provided in `tests/test_sqlserver_live.py`. They require
an **empty, dedicated test database whose name ends in `_Test`**, the data package and
all SQL Server dependencies. They never accept the normal `StockWise` database.
They import source tables and create/delete only a uniquely named temporary test account.

```powershell
$env:STOCKWISE_SQLSERVER_DATABASE = "StockWise_Test"
$env:STOCKWISE_SQLSERVER_LIVE_TESTS = "1"
.\.venv\Scripts\python.exe -m pytest tests/test_sqlserver_migration.py tests/test_sqlserver_live.py -q
Remove-Item Env:STOCKWISE_SQLSERVER_LIVE_TESTS
Remove-Item Env:STOCKWISE_SQLSERVER_DATABASE
```

Create the test database in SSMS first and use the correct configured instance. Do not set
this opt-in against a database belonging to another project. Integration tests skipped
because no server is configured are **not passes**. Do not sum these tests with older runs
to claim a full rerun of the project test suite.

Existing `submission_audit.py` checks the archived experiment/SQLite snapshot. It is not
SQL Server acceptance; use `load_sqlserver.py --check-only` for the configured SQL database.
Old Word/Figma/Canva claims must be updated only after recording which backend was actually
executed and which account/data checks the team observed.
