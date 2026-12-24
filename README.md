# StockWise

Inventory optimization and sales forecasting — Ruppin Academic Center, Project 23.

**Academic supervisor:** Shay Avraham  
**Scope:** Semester A initial implementation and submission edition, 24 December 2026  
**Repository and interface:** English · **Academic report and presentation:** Hebrew

**Start with the [submission index](SUBMISSION.md):** it connects the current code, Hebrew report, updated Canva presentation, Figma design, requirements, results and remaining sign-offs. A polished interface is not a claim of supervisor approval or completion of the annual project.

## Current application

StockWise validates supplied synthetic retail data, evaluates sales forecasts chronologically, produces initial inventory recommendations and displays saved results. Seven Sky & Cloud workspace destinations cover overview, inventory, forecasting, purchase planning, reports/data quality, branches and account/settings.

**Registration and sign-in are required.** An anonymous request to the local root redirects to `/login`. Choose **Create an account**, enter a name, email and a unique 15–128 character password/passphrase, then sign in separately. There is no guest workspace or default account. The server protects data endpoints and CSV export, not just browser navigation.

Accounts persist in `database/users.db`, separately from the retail database. All accounts on one installation share the supplied project dataset. GitHub does not synchronize application accounts. No email verification, password recovery, MFA, role-based access or public hosting is implemented. See [authentication](docs/AUTHENTICATION.md).

## Update your existing installation

Stop the running server with Ctrl+C. From the StockWise directory:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe run_dashboard.py
```

Open `http://127.0.0.1:8765`. Do not open `web/index.html` directly. Keep the terminal running while using the site. Preserve local edits if Git refuses the update; do not reset or delete your work.

This submission synchronization requires no new packages, data extraction or model training. Existing accounts and retail data remain local and unchanged.

## New checkout and existing results

```powershell
git clone https://github.com/SalmaMahameed/StockWise.git
cd StockWise
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements_demo.txt
.\.venv\Scripts\python.exe prepare_demo.py --start
```

Before the last command, download the separately shared original `StockWise_Semester_A_Full_Package.zip` to Downloads. Leave it as a ZIP. The installer verifies it and copies only `data/raw/`, `outputs/`, `reports/` and `database/stockwise.db`. It never replaces current code, account records or submission documents. Different existing destination files cause a safe stop; identical files are retained. See [demo setup](docs/DEMO_SETUP.md).

The old ZIP supplies data and saved results, **not the latest source code**. Do not copy its old `web/` or source files over this checkout. For macOS/Linux use `.venv/bin/python`. Python compatibility on each team computer must be checked; the original forecasting experiment used Python 3.13.5/Linux.

## Evidence, validation and hand-in

```powershell
.\.venv\Scripts\python.exe tools/submission_audit.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_submission*.py' -v
.\.venv\Scripts\python.exe tools/build_submission.py
```

The audit verifies saved source hashes, chronological coverage, all forecasting metric cuts, holdout keys and values, purchasing safeguards and SQLite integrity. It does not train models or access accounts. The archive tool packages the committed source and records its commit; it refuses dirty tracked files and tracked private/generated artifacts. It does not collect local users, datasets or academic documents. See [validation evidence](docs/VALIDATION.md) and [team acceptance](docs/ACCEPTANCE_TEST.md).

| Submission resource | Location |
|---|---|
| Current requirements and use cases | [Traceability](docs/REQUIREMENTS_TRACEABILITY.md) |
| Overall, store, category and difficult-product results | [Segment results](docs/RESULTS_BY_SEGMENT.md) |
| Method, assumptions and limitations | [Implementation](docs/IMPLEMENTATION.md) |
| Editable UI and account flow | [Figma](https://www.figma.com/design/9ziUOEYLdXyLJgZ0bIth3M) · [UI mapping](docs/UI_SKY_CLOUD.md) |
| Hebrew summary presentation, 31 slides | [Canva submission edition](https://www.canva.com/design/DAHepKwSV7E/edit) |
| Hebrew report, chapters 2–6 | `StockWise_Semester_A_Submission_HE.docx`, shared separately |

The Word report and PowerPoint are kept outside Git because academic documents may contain personal identifiers. The previous Canva progress deck is preserved; use the linked submission edition for the synchronized content.

## Rerun experiments only when needed

Use the original supervisor-supplied files, directly inside `data/raw/`, with unchanged filenames and values. Training ends on 2026-08-31; the closed holdout is 2026-09-01 through 2026-10-31, with 14,640 keys and no truth labels.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run_pipeline.py
.\.venv\Scripts\python.exe -m pytest -q
```

The pipeline replaces generated outputs at the same paths. Back up results before rerunning. Existing retail SQLite data are preserved unless `--rebuild-db` is supplied, which first backs up the retail database. The separate account database is not a pipeline output. Full project tests need source data, saved outputs and full dependencies; a clean clone alone is insufficient.

SQL Server schema/loader files remain an optional, unverified alternative. Use a dedicated empty database and `STOCKWISE_DATABASE_URL`; never hardcode or commit credentials. The executed local prototype uses SQLite.

## Boundaries and collaboration

The supplied retail data are synthetic. Sales are an imperfect demand proxy. Future promotion availability and inventory cost assumptions need supervisor confirmation. Inconsistent in-transit inventory blocks recommendations. Closed-holdout accuracy is unknown. Simulation outcomes are not proven commercial savings, and CSV export does not submit supplier orders.

Keep the server on `127.0.0.1`; do not expose this development HTTP server publicly. Do not upload `users.db`, passwords, source datasets or submission IDs. `.gitignore` does not protect manual GitHub browser uploads. Source names and `_he` fields are retained for compatibility; older output explanations may be Hebrew.

Use branches and pull requests: [CONTRIBUTING](CONTRIBUTING.md), [team setup](docs/GITHUB_SETUP.md). Application registration and GitHub invitations are separate. Record actual contributions and run the acceptance scenario on team machines before hand-in. No approvals, Windows results or personal contributions are generated on the team's behalf.

AI assistance was used. Team members must review, understand and be able to explain the code and evidence. No open-source license is selected; do not assume permission to redistribute the supplied dataset.
