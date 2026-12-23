# Repository initialization checks

The following checks were performed on the English-language adaptation before publication:

- 32 automated project tests passed.
- Seven browser checks passed using the local data service through an injected API; HTTP was tested separately.
- Source quality checks returned 102 passes, four expected missing-value cases, and one reconciliation warning.
- Recomputed purchasing recommendations matched the original package's numeric calculations within `rtol=1e-8` and `atol=1e-8`.
- Recomputed simulation results matched the original package within the same numerical tolerances.
- Published text files were checked for untranslated Hebrew prose and the known student identification numbers; none were present.

The supplied local data, forecasts, and SQLite database were used for these checks. Forecast models were not retrained during repository initialization. These results are not closed-holdout scores, production security certification, validation on team computers, or supervisor approval.

The separate Hebrew Word documents were not edited or uploaded.
