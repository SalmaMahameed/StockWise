# Validation evidence by release

These are separate evidence sets. Do not sum them into a claim that the entire system was freshly retested, and do not treat them as supervisor approval, Windows certification or production-security assessment.

## Current submission synchronization — 24 December 2026

Executed in the assistant's working environment on the supplied local package:

- **9 artifact-audit checks passed:** source manifest; chronological validation coverage; overall, store, category and product metrics recomputed from saved predictions; holdout schema/keys/values; purchase guards/pack rounding; read-only SQLite integrity.
- **7 audit-unit tests passed:** weighted WAPE, wrong values, non-finite values, missing groups, source categories, zero-volume WAPE and empty holdout handling.
- **3 packaging tests passed** in disposable Git repositories: committed source and metadata only, preserving dirty tracked work, and rejecting tracked account/raw-data files. Untracked account data are not included.
- New Python modules compile. Forecasting and purchasing modules were not changed or retrained.
- Hebrew Word and slide outputs were rendered and visually reviewed. Figma account views use editable layers and verified navigation. These checks do not replace a real-user usability study.

```powershell
python tools/submission_audit.py
python -m unittest discover -s tests -p 'test_submission*.py' -v
```

The artifact report is local: `reports/submission_audit.json`. Unit tests use fixtures, not real accounts. The entire pre-existing application suite was not rerun in this synchronization.

## Previous authentication release

The release based on `2e55f2e23c3cf665228a405fa0085027de9f6d7d` recorded **94 tests**: 40 account, 32 project and 22 presentation/HTTP. It also recorded 16 browser interaction checks through a Python bridge to the local HTTP server because Chromium direct-loopback navigation was restricted. The bridge/browser checks are not a direct browser-network certification, and their workspace CSS scaffolding is not pixel-perfect visual evidence. See [AUTHENTICATION](AUTHENTICATION.md) for the complete qualifications.

## Earlier initialization and UI releases

Repository initialization recorded 32 project tests and seven browser checks with an injected data service. The initial Sky & Cloud update recorded 53 selected tests and 22 browser checks. These historical counts overlap with later suites and must not be added together. The existing installer tests were not rerun during this submission synchronization.

## Still pending on team machines

The complete registered-user acceptance scenario, response-time measurement against the proposed three-second target, and any optional SQL Server connection require local execution. GitHub Actions, penetration tests, load tests and formal user studies are not claimed. Fill in actual results and review decisions in [ACCEPTANCE_TEST](ACCEPTANCE_TEST.md).
