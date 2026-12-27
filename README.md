# StockWise — SQL Server migration candidate

Inventory optimization and sales forecasting, Ruppin Academic Center, Project 23.
Repository and interface: English. Academic documents: Hebrew, maintained separately.

## Status of this branch

This branch makes **Microsoft SQL Server the default runtime database**, managed using
SSMS. It migrates both original retail tables and website accounts/sessions. It does
not retrain forecasting models or replace saved CSV/JSON experiment results.

**A live SQL Server/Windows acceptance run is still required before merging.**
Offline tests and T-SQL compilation do not establish a successful server deployment.
The working SQLite edition on `main` is preserved while this candidate is reviewed.
See [setup and migration](docs/SQL_SERVER.md) and [validation scope](docs/SQL_SERVER_VALIDATION.md).

## Existing Windows checkout

Stop the running server with Ctrl+C. Review `git status` and preserve local edits.
After selecting the migration branch:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements_sqlserver.txt
.\.venv\Scripts\python.exe configure_sqlserver.py
```

Enter the **exact Server name used in SSMS**. No password is requested or saved by
this command. Windows authentication is the default. The non-secret per-machine
configuration is ignored by Git. Microsoft ODBC Driver 18 is a separate Windows
installation; installing the Python package `pyodbc` does not install that driver.

In SSMS, create a dedicated empty database using `database/create_sqlserver_database.sql`.
Do not manually create the source tables. Then:

```powershell
.\.venv\Scripts\python.exe load_sqlserver.py
.\.venv\Scripts\python.exe run_dashboard.py
```

Open `http://127.0.0.1:8765`, not `web/index.html`. Keep the terminal running.
The login screen protects the workspace. Create an account in the configured
SQL database, or migrate existing accounts **before** creating new accounts:

```powershell
.\.venv\Scripts\python.exe load_sqlserver.py --migrate-users
```

This opt-in step preserves existing password hashes from local `database/users.db`,
requires empty SQL account/session tables, and never copies active sessions.
Original SQLite files are left unchanged. Existing data tables are verified, not overwritten.

Certificate errors, SQL-login alternatives, permissions, and the exact first-time
setup sequence are documented in [SQL_SERVER.md](docs/SQL_SERVER.md). Encryption is
on and certificate validation is on by default; do not disable them casually.

## New team checkout

Accept the GitHub collaborator invitation, clone the project, create `.venv`, and
install `requirements_sqlserver.txt`. Obtain the original shared data ZIP separately.
Run `python prepare_demo.py` **without `--start`** to install saved data/results first,
then configure/import SQL Server as above. The old ZIP is a data source, not current code.
Do not overwrite this checkout's `web/` or `src/` with old archived code.

## Data boundaries

- `dbo.suppliers`, `stores`, `products`, `calendar`, `promotions`, `sales`, `inventory`,
  `orders`, `order_lines`, `movements`, `holdout`: original supplied source tables.
- `dbo.app_users`, `dbo.app_sessions`: website account records and hashed sessions.
- `outputs/`, `reports/`: unchanged saved forecasts, recommendations and experiment results.
- SQL Server is read for sales history and the product catalog; login/session operations
  use SQL Server. The old retail/account `.db` files are not used in this mode.

The supplied data are synthetic; source names remain unchanged. Existing model scores
refer to the earlier experiments, not a new training run. No purchase orders are sent.
All accounts using one configured database share its workspace. GitHub invitations,
SQL Server login permissions, and website accounts are three different things.

## Verification and safe rollback

```powershell
.\.venv\Scripts\python.exe load_sqlserver.py --check-only
.\.venv\Scripts\python.exe -m pytest tests/test_sqlserver_migration.py -q
```

Install `pytest` separately or use the full `requirements.txt` for tests.
Real-server tests are opt-in and require a separate `_Test` database; see the validation guide.
Do not interpret old SQLite test results as evidence about the new backend.

To use the preserved old local files deliberately while troubleshooting:

```powershell
.\.venv\Scripts\python.exe run_dashboard.py --legacy-sqlite
```

There is **no automatic fallback** on a failed SQL Server connection. New SQL accounts
are not copied back to SQLite. Both account stores remain independent during migration.
Do not delete `.db` files, reset Git, or drop tables to get past an error.

## Experiments and submission

`run_pipeline.py` now imports/verifies SQL Server before running the unchanged modeling
functions. Running it deliberately replaces generated outputs; back them up first.
`--rebuild-db` is rejected for SQL Server. `--legacy-sqlite` is for historical reproduction only.

Earlier [submission material](SUBMISSION.md), diagrams and guides document the prior
SQLite experiment. They must not be relabelled as a completed SQL Server deployment
until the team's real-server acceptance test passes. Original results and documents
are not modified by this migration. Source data, accounts, credentials, `.db` files,
backups and personal submission identifiers must remain outside Git.

Use feature branches and review requests. This is a loopback-only academic development
server, not a public production service. No email verification, password recovery,
role-based authorization, public hosting or supplier integration is added here.
