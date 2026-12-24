# StockWise

Inventory optimization and sales forecasting for an academic final project at Ruppin Academic Center.

**Academic supervisor:** Shay Avraham  
**Project:** 23 — Semester A prototype  
**Repository language:** English  
**Academic submission language:** Hebrew; submission documents are maintained separately.

StockWise combines data validation, exploratory analysis, chronological forecasting experiments, inventory recommendations and a local dashboard. The supplied retail dataset is synthetic. The application does not send purchase orders to suppliers and is not a production system.

## Sky & Cloud interface and account access

The interface follows the team's Figma design. Seven workspace destinations cover overview, inventory, forecasting, purchase planning, reports/data quality, branches and account/settings.

**Registration and sign-in are now required.** Opening the local server without a valid session redirects to `/login`. Choose **Create an account**, enter your name, email and a unique password/passphrase of 15–128 characters, then sign in. There is no guest workspace or default account. Data endpoints and CSV export enforce this requirement on the server, not only in the browser.

Account data is stored locally in `database/users.db`, separately from the supplied retail database. All registered users of one installation share the existing project dataset. Accounts are not synchronized by GitHub. Email verification, password recovery, roles and public hosting are not implemented. See [account setup, security boundaries and tests](docs/AUTHENTICATION.md).

The UI uses the saved experiment outputs with explicit loading, empty, error and blocked-recommendation states. Registration does not change those outputs or retrain models. The original Sky & Cloud workspace stylesheet remains unchanged. See [design mapping](docs/UI_SKY_CLOUD.md); its earlier visual-only access statements are superseded by the authentication guide.

## Update an existing local installation

Stop the dashboard with Ctrl+C. In the StockWise directory:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe run_dashboard.py
```

Open `http://127.0.0.1:8765`. Create an account once, then sign in. No additional dependency installation or data extraction is needed for the authentication update. Do not overwrite repository code with the older demonstration ZIP. Preserve local edits if Git refuses a fast-forward update.

## Repository contents

```text
StockWise/
├── src/stockwise/       # Data, validation, forecasts, inventory, accounts, dashboard services
├── tests/              # Project, HTTP and account tests
├── tools/              # Browser checks with disposable accounts
├── web/                # Sky & Cloud workspace and real account forms
├── database/           # SQL Server schema; local databases are not committed
├── data/raw/           # Local supplied data; see its README
├── docs/               # Implementation, design, access and collaboration documentation
├── prepare_demo.py     # Install only data and outputs from the shared local ZIP
├── run_pipeline.py
├── run_dashboard.py
├── load_sqlserver.py
├── requirements.txt
├── requirements_demo.txt
├── requirements_optional.txt
└── CONTRIBUTING.md
```

Source data, databases (including account records), trained models, generated reports, credentials and academic documents containing personal identifiers are intentionally excluded from Git. Do not upload them through the GitHub website: `.gitignore` does not protect manual browser uploads.

## Prepare a new local checkout

```powershell
git clone https://github.com/SalmaMahameed/StockWise.git
cd StockWise
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements_demo.txt
```

These commands use the environment's interpreter directly; activation is optional. For macOS/Linux, use `.venv/bin/python`. The original forecasting experiment ran on Python 3.13.5/Linux; compatibility with the team's operating systems still needs local verification.

## Use existing demonstration outputs — automatic setup

Download the separately shared `StockWise_Semester_A_Full_Package.zip` from the project conversation. Leave it in Downloads, without extracting it. From the repository root:

```powershell
.\.venv\Scripts\python.exe prepare_demo.py --start
```

The script verifies the ZIP, locates it automatically or opens a file picker, and installs only `data/raw/`, `outputs/`, `reports/` and `database/stockwise.db`. It does not replace source code, account records or academic documents, train models, or upload data. Identical files are kept; different existing destination files cause a safe stop before copying. Stop any running dashboard before setup.

The ZIP must already be available locally. It is not downloaded from GitHub by the script. See [automatic demo setup](docs/DEMO_SETUP.md) for paths and troubleshooting. After installation, normal launches only require `run_dashboard.py`; you do not need to rerun the installer.

Older outputs may contain Hebrew explanations. The current interface and repository documentation are in English; original product and location names remain unchanged. No data values are substituted to match visual mockups.

## Prepare source data and rerun experiments

Place one copy of the supervisor's original source files directly in `data/raw/`, retaining their filenames and contents. See [data preparation](data/raw/README.md).

Training data end on **2026-08-31**. The closed holdout covers **2026-09-01 to 2026-10-31**, with **14,640** product-store-date keys. Holdout truth is not available and must not be fabricated. Source columns such as `product_name_he` are retained.

Install the full dependencies only when running experiments/tests, not merely opening existing results:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run_pipeline.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe run_dashboard.py
```

The pipeline creates SQLite retail tables, reports, charts, model artifacts, forecasts and recommendations. Generated outputs at the same paths are replaced. Back up results before rerunning. An existing retail database is preserved unless `--rebuild-db` is supplied; that option backs it up before rebuilding. The separate account database is not a pipeline output.

The full test suite requires source data and generated outputs. A clean clone alone is insufficient for all project tests. Authentication tests use temporary account databases and do not register real teammates.

## SQL Server

The executed local implementation uses SQLite. SQL Server support is provided through `database/schema_sqlserver.sql` and `load_sqlserver.py`. Use a dedicated empty database and supply the SQLAlchemy connection URL in the `STOCKWISE_DATABASE_URL` environment variable. Do not hardcode or commit credentials. Install optional dependencies and the appropriate system ODBC driver for this path.

The team's SQL Server connection must be verified separately. The loader refuses to overwrite project tables. The new local account store uses SQLite and is not part of this optional SQL Server import.

## Forecasting and inventory safeguards

- Compare seasonal-naive and four-week weekday-average baselines with LightGBM and XGBoost.
- Use three chronological 61-day windows; select the model using the first two only.
- Forecast recursively without actual future sales as lag inputs.
- Block purchase recommendations when reported in-transit stock does not reconcile with open orders.
- Treat observed sales as an imperfect demand proxy and simulated costs as scenario assumptions, not proven business savings.
- Keep the server on loopback. Local account access is not a production identity/deployment system; do not expose this HTTP development server publicly.

See [implementation details](docs/IMPLEMENTATION.md) and [current authentication scope](docs/AUTHENTICATION.md).

## Team collaboration and academic use

Use a separate branch for each change and a pull request for review. See [CONTRIBUTING.md](CONTRIBUTING.md) and [team setup](docs/GITHUB_SETUP.md). GitHub collaborator invitations and application registration are separate; teammates are not automatically given either kind of account.

All maintained code documentation, comments, issue templates and commit messages are in English. Academic documents remain in Hebrew and outside the repository.

This implementation was developed with AI assistance. Team members must review, understand, test and explain the code and results. This repository does not establish supervisor approval or completion of the annual project. No open-source license has been selected; do not assume permission to redistribute the supplied dataset or publish submission documents.
