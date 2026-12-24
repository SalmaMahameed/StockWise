# Semester A implementation

Current submission index: [SUBMISSION](../SUBMISSION.md). Synchronized 24 December 2026. The method and saved experiment below are unchanged; account access and submission documentation now reflect the current release.

## Scope and provenance

StockWise began as an English-language adaptation of the code in `StockWise_Semester_A_Full_Package.zip` and now includes the Sky & Cloud interface and real local registration. It is an academic prototype, not a production inventory system. Hebrew submission chapters 2–6 and personal cover details are maintained separately.

The results below were recorded in the supplied implementation package. Models were not retrained during repository initialization or this submission synchronization. Forecasting and purchasing calculations are preserved. Legacy `_he` column names remain for compatibility; old saved explanations can be Hebrew while regenerated messages use English.

## Data and database

The synthetic dataset contains 5 stores, 48 products and 8 suppliers. Training and internal validation cover 2024-01-01 through 2026-08-31. The 61-day closed holdout covers 2026-09-01 through 2026-10-31 and contains 14,640 product-store-date keys.

The executed implementation imports 11 source tables into SQLite with keys, relationships, constraints and indexes. The dashboard reads sales history from SQLite and experiment outputs from files. The holdout table preserves blank targets; generated forecasts are separate.

SQL Server schema and loader files are optional. Their connection on team machines remains unverified. Use a dedicated empty database; do not create tables manually and then run a loader that requires an empty database. Credentials belong in `STOCKWISE_DATABASE_URL`, not source control. SQLite was selected for a portable relational initial implementation; supervisor confirmation of the rationale remains a review item.

## Forecasting experiment

Four models are compared: weekly seasonal naive, matching-weekday mean over four previous weeks, LightGBM and XGBoost. Origins are 2026-02-28, 2026-04-30 and 2026-07-01; each window is 61 days across 240 series.

Hyperparameters are prespecified. Selection minimizes pooled WAPE over the first two windows only and is frozen before the third. The third window is additional internal validation, not the closed holdout.

| Model | Recorded fold-3 WAPE |
|---|---:|
| Seasonal naive | 46.2346% |
| Four-week weekday mean | 36.8902% |
| LightGBM | 33.4954% |
| XGBoost | 34.4539% |

LightGBM improves relatively by 27.55% against seasonal naive and 9.20% against the stronger weekday-average baseline. Both comparisons must be reported. Its mean bias is approximately -0.885 units per observation. The proposed 10% target is not met against the stronger baseline. Confidence intervals and statistical significance are not established.

[RESULTS_BY_SEGMENT](RESULTS_BY_SEGMENT.md) presents store/category/product cuts from the same frozen third window. These were independently recomputed from the saved validation predictions for the synchronized submission, without retraining or model reselection.

Features include product/store/category codes, calendar information, list price, planned discounts, past sales and shifted rolling summaries. Future closing inventory, actual future prices, stockout flags, post-origin actual sales and the simulation demand multiplier are excluded.

**Promotion availability is an assumption:** the supplied promotion calendar is treated as known in advance. No creation timestamp verifies this. Confirm with the supervisor or perform a separate sensitivity experiment without future promotions.

Forecasts are recursive: predictions rather than actual future sales extend the history after each origin. Errors can accumulate. Expected sales can be fractional; purchasing quantities are rounded to pack-size multiples.

No holdout accuracy is calculated because truth labels are unavailable. The 14,640 predictions are not observations or measured holdout results.

## Data quality finding

The original run recorded 107 checks: 102 passed, four expected missing-value cases and one reconciliation warning. On 2026-08-31, 22 product-store pairs have in-transit quantities inconsistent with summed open orders. Source data are not automatically repaired. Recommendations for these pairs are blocked and show both quantities and an explanation.

At the different simulation origin, 23 inconsistent pairs were excluded, leaving 217 series. Exclusions are in `reports/simulation_excluded_pairs.csv`. The different counts must not be conflated.

## Purchasing policy and simulation

The prototype combines a reorder point and target-stock rule, nominal lead time, safety stock, physical stock, in-transit stock and pack sizes. The 95% service target is a planning parameter under a normal approximation, not a guaranteed achieved level. Daily forecast-error variability uses folds 1 and 2 only; the formula assumes independent daily errors.

Both policies start from the same stock and pipeline. The baseline uses the 28-day pre-origin sales mean; the proposed policy uses the frozen forecast. Other policy parameters are shared. Observed sales proxy demand and retain historical stockout censoring.

The scenario assumes fixed nominal lead times and daily waste rates estimated from past data. Overdue initial orders arrive on the first simulation day by assumption, without using actual future arrivals. There is no batch-age model, latent-demand recovery, causal identification or random supplier-delay experiment.

Costs are ILS 20 per order and 0.05% of unit cost per holding day. Operating cost includes holding, ordering, waste and a lost-margin proxy. Purchasing outlay and ending inventories are reported separately. A lower simulated cost is not proven real-world savings. Full budget/quantity optimization is not implemented.

## Dashboard and account access

Seven destinations cover overview, inventory, forecasts, purchase planning, reports, branches and account/settings. The application starts at `/login` without a valid session. Registration creates a local account; a separate sign-in is required. Logout invalidates the session. Every retail-data API and export is protected on the server.

`database/users.db` stores accounts/sessions separately from `database/stockwise.db`. All accounts on one installation share the same retail dataset. They are not manager/operator authorization roles or separate tenants. Neither account records nor personal submission identifiers are committed. See [AUTHENTICATION](AUTHENTICATION.md) for password hashing, cookies, CSRF controls and explicit limitations.

The server remains on `127.0.0.1`. It does not send supplier orders. Email verification, password recovery, MFA, role-based access and secure public deployment are absent. Local account verification is not production security certification.

## Running and checking

Use the README for setup and existing saved results. Full experiments require the full dependencies and replace generated artifacts at the same paths; back up outputs first. `--rebuild-db` backs up and rebuilds the retail database only; `--skip-charts` skips plots. Raw data and the separate account database are not pipeline outputs.

```powershell
python run_pipeline.py
python -m pytest -q --junitxml=reports/test_results.xml
python run_dashboard.py
```

Original forecasting used Python 3.13.5/Linux with pinned requirements. Team Windows compatibility, acceptance and optional SQL Server connectivity need local checks.

The existing suites cover source keys, balance, metrics, recursive leakage checks, holdout completeness, pack rounding, blocked recommendations, database integrity, HTTP and accounts. They require their documented dependencies and local results. The standalone submission audit recomputes evidence without model fitting:

```powershell
python tools/submission_audit.py
python -m unittest discover -s tests -p 'test_submission*.py' -v
```

Optional direct browser checks for a normal local environment:

```powershell
python -m pip install playwright
python -m playwright install chromium
python tools/browser_checks.py
```

The direct browser runner uses disposable accounts. Earlier environment-limited browser runs used a bridge/injected service, not direct loopback navigation. [VALIDATION](VALIDATION.md) distinguishes these releases and the current audit. No load, penetration, formal usability test or team-machine three-second response result is implied.

## Remaining review and next semester

Complete and record team acceptance, actual contributions, official deadlines and supervisor review of selected use cases, database choice, in-transit discrepancies, promotion availability and simulation assumptions. Potential later work includes censored demand, expiry batches, uncertainty, delayed supplies and usability.

AI assistance was used. Team members must understand, verify and defend the code, reported evidence and limitations. The submission materials do not replace presentations, attendance or supervisor approval.
