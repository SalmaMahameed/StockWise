# SQL Server setup and migration

## Scope and prerequisites

This candidate replaces runtime SQLite storage with SQL Server for both retail tables
and accounts. SSMS 20 is the management client, not the database engine. You need an
accessible SQL Server instance, a dedicated project database, and Microsoft ODBC Driver
18 for SQL Server installed on Windows. SSMS does not need to stay open while the site runs.

Stop the old Python server before migration. Preserve all existing `.db` files and the
original data package. The migration reads original CSV files, not edited screenshots.
It does not train models, invent data, send supplier orders, or edit academic documents.

## 1. Install the Python dependencies

From the repository root in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements_sqlserver.txt
.\.venv\Scripts\python.exe -c "import pyodbc; print(pyodbc.drivers())"
```

The driver list must include `ODBC Driver 18 for SQL Server` (or deliberately configure
Microsoft Driver 17). The `pyodbc` Python wheel and Microsoft's system ODBC driver are
separate installations. Keep the application's existing Python environment.

## 2. Use the same instance as SSMS

Connect in SSMS and note **Server name** and **Authentication**. Start with Windows
Authentication when that is how you already connect. Save non-secret connection settings:

```powershell
.\.venv\Scripts\python.exe configure_sqlserver.py
```

The command prompts for the exact server name. Do not guess that it is SQLEXPRESS.
An explicit example, only when it matches your SSMS connection:

```powershell
.\.venv\Scripts\python.exe configure_sqlserver.py --server ".\SQLEXPRESS" --database "StockWise"
```

The resulting `config/sqlserver.local.json` is excluded from Git and accepts no credentials.
Use `--replace` only when deliberately changing an existing local configuration.
Environment overrides are `STOCKWISE_SQLSERVER_SERVER`, `_DATABASE`, `_DRIVER` and
`STOCKWISE_SQLSERVER_TRUST_CERTIFICATE` (use the full common prefix).

Windows authentication uses the Windows identity running Python. For SQL authentication,
set `STOCKWISE_SQLSERVER_USERNAME` and `STOCKWISE_SQLSERVER_PASSWORD` in your local process
via a secure prompt or secret manager. Do not type real passwords in committed scripts,
screenshots or messages. Both must be set together; otherwise Windows authentication is used.
The former optional `STOCKWISE_DATABASE_URL` is superseded by this validated configuration.
Never mix up SQL login credentials with the application's registration form.

### Certificate trust

`Encrypt=yes` and `TrustServerCertificate=no` are the defaults. Prefer a certificate
trusted by the client with the correct server name. For a **trusted local development
instance only**, you can deliberately opt out of certificate validation:

```powershell
.\.venv\Scripts\python.exe configure_sqlserver.py --replace --server ".\SQLEXPRESS" --trust-server-certificate
```

Replace the example instance with your actual one. This keeps encryption on but disables
server certificate validation. It is not appropriate for an untrusted network/public service.
Never solve a certificate error by automatically switching off encryption or falling back to SQLite.

## 3. Create a dedicated empty database in SSMS

Open `database/create_sqlserver_database.sql` in SSMS and execute it. It creates `StockWise`
only if absent; it drops nothing. To use another database, edit the database name deliberately
and configure the same name in Python. Do not use `master`, `model`, `msdb` or `tempdb`.
The SQL account must have permission to create the database, or a DBA must create it.

**Do not execute schema_sqlserver.sql before the importer.** The SQL files document the
schema for review; `load_sqlserver.py` creates/imports the source tables in a transaction.
A partially existing schema is rejected rather than guessed at or erased.

## 4. Import and validate original source data

Existing team installations already have `data/raw`, `outputs` and `reports`.
New installations must obtain the original ZIP and run `python prepare_demo.py` without
`--start` first; never replace the current source code from that old ZIP.

```powershell
.\.venv\Scripts\python.exe load_sqlserver.py
```

The importer creates 11 source tables plus `dbo.app_users` and `dbo.app_sessions`.
All source rows are read back, ordered by their keys and compared with the original files
(numeric tolerance `1e-12`; source dates, names and missing values preserved).
Existing complete project tables are verified without re-inserting rows; mismatches stop the operation.
Foreign keys must be enabled/trusted. New source import and schema changes form one transaction.
A failed transaction does not authorize deleting or overwriting any prior database.

The report is `reports/sqlserver_migration.json`. The original historical SQLite reports are
not relabelled as SQL Server runs. Saved forecasts and recommendations remain CSV files.

Runtime permissions can be limited to SELECT on retail tables and SELECT/INSERT/UPDATE/DELETE
on `dbo.app_users` and `dbo.app_sessions`; runtime does not need CREATE TABLE. Setup requires
DDL/DML permission. Use a restricted database account rather than `sa` for a deployment.

## 5. Existing accounts — optional, before creating new ones

```powershell
.\.venv\Scripts\python.exe load_sqlserver.py --migrate-users
```

This reads `database/users.db` in read-only mode, copies the existing salted scrypt hashes,
and leaves the file untouched. SQL account/session tables must be empty. Sessions are never
migrated, so users must sign in again. This account transaction is separate from source import;
if it fails because SQL accounts already exist, the verified retail import can still be present.
Do not delete either account store to bypass a conflict. Without this option, register a new
account in SQL Server; the existing SQLite accounts remain available only in legacy mode.

## 6. Launch and confirm

```powershell
.\.venv\Scripts\python.exe run_dashboard.py
```

Expect `Database backend: SQL Server`. Open `http://127.0.0.1:8765` in the browser.
Register/sign in, view inventory, select a product/store, view history plus forecasts,
inspect a valid and blocked recommendation, export, then sign out. Anonymous API access
must return 401. Account/settings must report **SQL Server**. No SQL credentials appear in the UI.

In SSMS you can inspect harmless counts (not password hashes or session tokens):

```sql
USE [StockWise];
SELECT COUNT_BIG(*) AS sales_rows FROM dbo.sales;
SELECT COUNT_BIG(*) AS inventory_rows FROM dbo.inventory;
SELECT COUNT_BIG(*) AS products FROM dbo.products;
SELECT COUNT_BIG(*) AS stores FROM dbo.stores;
SELECT COUNT_BIG(*) AS registered_users FROM dbo.app_users;
```

The supplied dataset has 233,760 sales rows, 233,760 inventory rows, 48 products and 5 stores.
Account counts depend on your registration/migration. No sample account is created automatically.

A read-only recheck is available:

```powershell
.\.venv\Scripts\python.exe load_sqlserver.py --check-only
```

## Troubleshooting and rollback

- Driver not found: install Microsoft's ODBC driver, not just `pyodbc`.
- Cannot connect/login: check the exact instance, running Database Engine, Windows identity,
  network protocol/instance configuration, selected database and permissions in SSMS.
- Certificate error: fix trust/name validation; use the explicit local-only exception only knowingly.
- Partial schema or value mismatch: use a new dedicated empty database or investigate with the team.
  Never drop tables automatically or point this importer at an unrelated database.
- Missing package: install the original data package without copying its old code.
- Existing SQL accounts block migration: they are preserved. Resolve manually without sharing credentials.
- Startup fails after switching branches: the candidate needs SQL setup first; do not assume `git pull` installs a server.

Explicit old-mode fallback: `python run_dashboard.py --legacy-sqlite`. This uses the unchanged
old `.db` files. SQL-created accounts are not synchronized back. Keep `main` unchanged until
real SQL Server acceptance succeeds. Do not expose the loopback HTTP server publicly.

## Primary technical references

- https://docs.sqlalchemy.org/en/20/dialects/mssql.html
- https://learn.microsoft.com/en-us/sql/connect/odbc/configure-connections
- https://learn.microsoft.com/en-us/sql/connect/odbc/dsn-connection-string-attribute
- https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/special-cases-for-encrypting-connections-sql-server
