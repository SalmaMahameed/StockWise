# StockWise

Inventory optimization and sales forecasting for an academic final project at Ruppin Academic Center.

**Academic supervisor:** Shay Avraham  
**Project:** 23 — Semester A prototype  
**Repository language:** English  
**Academic submission language:** Hebrew; submission documents are maintained separately.

StockWise combines data validation, exploratory data analysis, chronological forecasting experiments, inventory recommendations, and a local dashboard. The supplied retail dataset is synthetic. The application does not send purchase orders to suppliers and is not a production system.

## Sky & Cloud interface

The interface follows the team's updated Figma design. Seven workspace destinations cover overview, inventory, forecasting, purchase planning, reports and data quality, branches, and read-only settings. Home and prototype-access screens complete the navigation; the access screen does not collect credentials or implement authentication.

The UI uses saved experiment outputs, with explicit loading, empty, error and blocked-recommendation states. This design update does not retrain models or change the saved forecasts, recommendations or database. See [design mapping, behavior and validation](docs/UI_SKY_CLOUD.md).

For an existing checkout with demonstration data installed, stop the dashboard, run `git pull --ff-only`, then run `python run_dashboard.py` in the project's virtual environment. Do not overwrite repository code with the older demonstration ZIP.

## Repository contents

```text
StockWise/
├── src/stockwise/       # Data, validation, forecasting, inventory, and dashboard services
├── tests/              # Automated project tests
├── tools/              # Browser checks
├── web/                # Sky & Cloud HTML, CSS, JavaScript and local SVG assets
├── database/           # SQL Server schema; local databases are not committed
├── data/raw/           # Local source data; see the preparation instructions
├── docs/               # Implementation, design and collaboration documentation
├── prepare_demo.py     # Safely install data and outputs from the shared local ZIP
├── run_pipeline.py
├── run_dashboard.py
├── load_sqlserver.py
├── requirements.txt
├── requirements_demo.txt
├── requirements_optional.txt
└── CONTRIBUTING.md
```

Source data, databases, trained models, generated reports, credentials, and academic documents containing personal identifiers are intentionally excluded from Git. Do not upload them through the GitHub website: `.gitignore` does not protect manual browser uploads.

## Prepare a local checkout

Clone this repository and work in its root directory:

```powershell
git clone https://github.com/SalmaMahameed/StockWise.git
cd StockWise
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

For Command Prompt, activate with `.venv\Scripts\activate.bat`. For macOS or Linux, use `source .venv/bin/activate`.

The original experiment was executed with Python 3.13.5 on Linux. Compatibility with each team member's operating system must be checked locally; this repository does not change anyone's installed Python version.

## Prepare the data

Use the dataset supplied by the academic supervisor. Place one copy of its source files directly in `data/raw/`, preserving the original filenames and contents. See [data preparation](data/raw/README.md). For the existing demonstration package, use the automatic setup below instead of copying files manually.

The training data end on **2026-08-31**. The closed holdout covers **2026-09-01 to 2026-10-31**, with **14,640** product-store-date keys. Holdout truth labels are not available and must not be fabricated.

Original column names such as `product_name_he` remain unchanged for compatibility with the supplied dataset. Source-language product and location names are not translated or altered in the raw data.

## Run the pipeline

```powershell
python run_pipeline.py
python -m pytest -q
python run_dashboard.py
```

Open `http://127.0.0.1:8765` in a browser. Stop the server with `Ctrl+C`.

The pipeline creates a local SQLite database, reports, charts, model artifacts, forecasts, and purchasing recommendations. Generated outputs at the same paths are replaced. An existing database is preserved unless `--rebuild-db` is supplied; that option backs it up before rebuilding.

```powershell
python run_pipeline.py --rebuild-db
```

The full test suite requires the source dataset and generated outputs. A clean clone without those local files is not sufficient to run all tests.

## Use existing demonstration outputs — automatic setup

Download the separately shared `StockWise_Semester_A_Full_Package.zip` from the project conversation. Leave it in Downloads; no extraction or manual copying is needed. With the virtual environment created, run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements_demo.txt
.\.venv\Scripts\python.exe prepare_demo.py --start
```

The script verifies the ZIP, finds it automatically or opens a file picker, and installs only `data/raw/`, `outputs/`, `reports/`, and `database/stockwise.db`. It does not replace repository code or academic documents, train models, or upload data. Identical files are kept; different existing files cause a safe stop before copying. Stop any running dashboard before setup.

The ZIP must already be available locally; it is not downloaded from GitHub by the script. For a custom package location or troubleshooting, see [automatic demo setup](docs/DEMO_SETUP.md). Once installed, start future sessions with `python run_dashboard.py` in the project's virtual environment.

Previously generated artifacts may contain Hebrew text. Regenerate the pipeline outputs to obtain the English messages used by this repository. The Hebrew academic submission is not replaced by the repository documentation.

## SQL Server

The executed local implementation uses SQLite. SQL Server support is provided through `database/schema_sqlserver.sql` and `load_sqlserver.py`. Use a dedicated empty database and supply the SQLAlchemy connection URL through the `STOCKWISE_DATABASE_URL` environment variable. Do not put credentials in source code or commit environment files. Install the optional dependencies and the appropriate system ODBC driver before using this path.

The team's SQL Server connection must be verified separately. The loader refuses to overwrite existing project tables.

## Forecasting and inventory safeguards

- Compare seasonal-naive and four-week weekday-average baselines with LightGBM and XGBoost.
- Use three chronological 61-day validation windows; select the model using the first two only.
- Forecast recursively without using actual future sales as lag inputs.
- Block automated purchase recommendations when reported in-transit inventory does not reconcile with open orders.
- Treat observed sales as an imperfect demand proxy and simulated costs as scenario assumptions, not proven business savings.
- Keep the dashboard local; it has no production authentication or authorization layer.

See [implementation details and limitations](docs/IMPLEMENTATION.md).

## Team collaboration

Use a separate branch for each change and open a pull request for review. See [CONTRIBUTING.md](CONTRIBUTING.md) and [team setup](docs/GITHUB_SETUP.md). Collaborator invitations remain the repository owner's responsibility; no teammates are added automatically.

All maintained repository documentation, comments, issue templates, and commit messages should be written in English. Academic submission documents remain in Hebrew and outside this repository.

## Academic use

This implementation was developed with AI assistance. Team members must review, understand, test, and be able to explain the code and the reported results. This repository does not establish supervisor approval or completion of the annual project. No open-source license has been selected; do not assume permission to redistribute the supplied dataset or publish submission documents.
