# Semester A implementation

## Scope and provenance

This repository is an English-language adaptation of the code in `StockWise_Semester_A_Full_Package.zip`. It is an academic prototype, not a production inventory system. The academic submission remains in Hebrew and is maintained separately; no submission chapters or personal identifiers are included here.

The experimental results below were recorded in the supplied implementation package. They are not claims that models were retrained during repository initialization. The repository preserves the forecasting and purchasing calculations while translating documentation, comments, user-facing messages, and quality-report labels. Legacy `_he` column names remain for source and output compatibility; generated explanations in those output columns now use English.

## Data and database

The supplied synthetic dataset describes 5 stores, 48 products, and 8 suppliers. Training and internal validation cover 2024-01-01 through 2026-08-31. The 61-day closed holdout covers 2026-09-01 through 2026-10-31 and contains 14,640 product-store-date keys.

The executed local implementation imports 11 source tables into SQLite with keys, relationships, constraints, and indexes. The dashboard reads sales history from SQLite and experiment outputs from files. The database holdout table preserves the original blank targets; generated forecasts are stored separately.

SQL Server schema and loader files are supplied, but the team's SQL Server connection still needs verification. Use a dedicated empty database. Either inspect/create the schema manually or run the loader; do not create the tables manually and then run a loader that requires an empty database. Credentials belong in `STOCKWISE_DATABASE_URL`, not source control.

## Forecasting experiment

Four models are compared: weekly seasonal naive, the matching weekday mean over four previous weeks, LightGBM, and XGBoost. Forecast origins are 2026-02-28, 2026-04-30, and 2026-07-01; each validation window is 61 days across 240 series.

Hyperparameters are prespecified. Model selection minimizes pooled WAPE over the first two windows only and is frozen before the third. The third window is additional internal validation, not the closed holdout.

| Model | Recorded fold-3 WAPE |
|---|---:|
| Seasonal naive | 46.2346% |
| Four-week weekday mean | 36.8902% |
| LightGBM | 33.4954% |
| XGBoost | 34.4539% |

LightGBM's relative improvement is 27.55% against seasonal naive but 9.20% against the stronger weekday-average baseline. Both comparisons must be reported. Its mean bias remains approximately -0.885 units per observation.

Features include product, store, and category codes; calendar information; list price; planned discounts; past sales; and shifted rolling summaries. Future closing inventory, actual future prices, stockout flags, actual post-origin sales, and the simulation demand multiplier are excluded.

**Promotion availability is an assumption:** the implementation treats the supplied promotion calendar as known in advance. No promotion creation timestamp verifies this. Confirm it with the supervisor or run a sensitivity experiment without future promotions.

Forecasts are recursive: after the origin, predictions rather than actual future sales extend the history. Errors may accumulate over the horizon. Expected sales forecasts can be fractional; purchasing quantities are rounded to pack-size multiples.

No holdout accuracy is calculated because its truth labels are unavailable. The 14,640 submitted predictions must not be presented as observations or test results.

## Data quality finding

The original run recorded 107 checks: 102 passed, four expected missing-value cases, and one reconciliation warning. On 2026-08-31, 22 product-store pairs have in-transit quantities that differ from summed open purchase orders. The source is not automatically repaired. Purchase recommendations for those pairs are blocked and include both quantities and an explanation.

At the simulation origin, 23 inconsistent pairs were excluded, leaving 217 series. This is a different date and a different count from the final recommendation snapshot. Exclusions are recorded in `reports/simulation_excluded_pairs.csv`.

## Purchasing policy and simulation

The prototype combines a reorder point and target-stock rule with nominal lead time, safety stock, physical stock, in-transit stock, and pack sizes. The 95% service target is a planning parameter under a normal approximation, not a guaranteed achieved service level. Daily forecast-error variability is estimated using folds 1 and 2 only; the formula assumes independent daily errors.

Both simulated policies start from the same stock and pipeline. The baseline uses the 28-day pre-origin sales mean; the proposed policy uses the frozen forecast. Other policy parameters are shared. Observed sales proxy demand and therefore retain historical stockout censoring.

The scenario assumes fixed nominal lead times and daily waste rates estimated from past data. Overdue initial orders are assumed to arrive on the first simulation day, without using actual future arrival dates. There is no batch-age model, latent-demand recovery, causal identification, or random supplier-delay experiment.

Scenario costs are ILS 20 per order and 0.05% of unit cost per holding day. Operating cost includes holding, ordering, waste, and a lost-margin proxy. Purchasing outlay and ending inventories are reported separately. A lower simulated cost is not proven real-world savings. Full budget and quantity optimization is not implemented.

## Running and checking

See the root README for setup. The complete pipeline creates local reports, models, outputs, and a SQLite database. Existing generated files at those paths are replaced. `--rebuild-db` backs up an existing database first; `--skip-charts` skips plots. Raw data are not altered.

```powershell
python run_pipeline.py
python -m pytest -q --junitxml=reports/test_results.xml
python run_dashboard.py
```

The original experiment environment was Python 3.13.5 on Linux. Package versions are pinned in `requirements.txt`; the original environment metadata is available in the separately shared package. Local Windows and team SQL Server compatibility still require verification.

The project tests cover keys, inventory balance, metrics, recursive forecasts, invariance to future actual sales, holdout completeness, pack rounding, blocked recommendations, SQLite integrity, filtering, and HTTP responses. They require local source data and generated results.

Browser checks are optional:

```powershell
python -m pip install playwright
python -m playwright install chromium
python tools/browser_checks.py
```

An existing Chromium executable can be selected using `STOCKWISE_CHROMIUM_PATH`. Browser checks inject the local service into the page; HTTP is tested separately. These are not load, security, or real-user usability tests. The proposed three-second response target on team hardware is not established by this import.

## Dashboard and limitations

The local dashboard has inventory, forecast, purchasing, and performance views. It binds to loopback, is read-only, has no production authentication, and does not send orders. Do not expose it to the public internet as a secure service.

Repository interface labels are English. Original dataset product and location names remain as supplied. Older demonstration artifacts can retain Hebrew report text; regenerate outputs to use the updated report labels and explanations.

## Remaining work

Run the project on team machines, verify SQL Server, investigate pipeline discrepancies, confirm promotion availability and cost assumptions, and review the code and text with the supervisor. Later work includes censored demand, expiry batches, uncertainty, delayed supplies, usability, and security.

The implementation was developed with AI assistance. Team members must understand, verify, adapt, and be able to defend the work. Repository initialization does not replace submission, presentations, attendance, or supervisor approval.
