# Forecast results by segment

Submission synchronization: 24 December 2026. These are saved **internal validation** results, not closed-holdout scores or new training results. Model: LightGBM, selected using folds 1 and 2 only. Evaluation window: 2 July–31 August 2026 (fold 3, 61 days).

MAE is in units per daily product-store observation. WAPE = 100 × sum(abs(prediction − actual)) / sum(actual). Bias = mean(prediction − actual); negative means underforecasting. WAPE is undefined when the denominator is zero. Group metrics are computed from observations, not an unweighted average of group WAPEs.

## By store

| Segment | MAE | WAPE | Bias | n |
|---|---:|---:|---:|---:|
| S001 — Tel Aviv | 6.603 | 32.87% | -1.170 | 2,928 |
| S002 — Haifa | 5.290 | 33.64% | -0.783 | 2,928 |
| S003 — Jerusalem | 5.495 | 33.21% | -0.923 | 2,928 |
| S004 — Beer Sheva | 4.506 | 35.31% | -0.512 | 2,928 |
| S005 — Petah Tikva | 5.699 | 33.02% | -1.034 | 2,928 |

Beer Sheva has the highest relative error (35.31%), while Tel Aviv has the highest absolute error (6.603 units). Relative and absolute error answer different questions; store volumes differ.

## By category

| Segment | MAE | WAPE | Bias | n |
|---|---:|---:|---:|---:|
| Personal care | 6.265 | 35.14% | -1.660 | 1,830 |
| Bakery | 6.336 | 32.40% | -0.773 | 1,830 |
| Dairy | 4.323 | 33.99% | +0.238 | 1,830 |
| Dry groceries | 4.902 | 31.96% | -0.058 | 1,830 |
| Beverages | 5.731 | 33.50% | -0.662 | 1,830 |
| Cleaning | 5.442 | 34.02% | -1.527 | 1,830 |
| Fruit and vegetables | 5.703 | 33.44% | -1.101 | 1,830 |
| Frozen food | 5.448 | 33.60% | -1.533 | 1,830 |

Category WAPE ranges from 31.96% (dry groceries) to 35.14% (personal care). Dairy shows positive bias, unlike most categories. These descriptive results do not establish causes or statistical significance.

## Five most difficult products by fold-3 WAPE

| Segment | MAE | WAPE | Bias | n |
|---|---:|---:|---:|---:|
| P010 — Sparkling water 1 L | 1.961 | 45.90% | +0.272 | 305 |
| P027 — Toilet paper, 12 rolls | 3.097 | 43.40% | -0.826 | 305 |
| P030 — Trash bags, 30 units | 3.157 | 42.95% | -0.447 | 305 |
| P033 — Toothpaste 100 ml | 3.684 | 42.10% | -0.656 | 305 |
| P018 — Yellow cheese 200 g | 2.164 | 42.01% | +0.186 | 305 |

Each product combines five stores (305 observations). Products were ranked by WAPE, not MAE, using the frozen third-window results. This is a diagnostic after model selection, not a tuning set. Low-volume series can have high WAPE despite small absolute errors.

## Overall comparison

| Model | MAE | WAPE | Bias |
|---|---:|---:|---:|
| seasonal_naive | 7.618 | 46.23% | -0.405 |
| weekday_mean4 | 6.078 | 36.89% | -0.034 |
| lightgbm | 5.519 | 33.50% | -0.885 |
| xgboost | 5.677 | 34.45% | -1.243 |

The relative WAPE improvement is 27.55% versus seasonal naive and 9.20% versus the stronger four-week weekday mean. The proposed 10% improvement target is therefore met against one baseline, not both. Confidence intervals and significance tests were not calculated.

## Evidence and reproduction

Sources: `reports/metrics_by_store.csv`, `reports/metrics_by_category.csv`, `reports/metrics_by_product.csv`, `reports/validation_metrics.csv`, `outputs/validation_predictions.csv`, and the original product catalog. Display translations in this note do not alter source labels or files.

Run `python tools/submission_audit.py` after installing the existing data package. It recomputes and checks these metrics from saved predictions without fitting any model. Its JSON report remains local in `reports/submission_audit.json`.
