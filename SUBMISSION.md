# Semester A submission edition

**Synchronized on 24 December 2026.** Scope: academic report chapters **2–6**, initial implementation, results and summary presentation. This edition does not imply completion of the annual project or supervisor approval.

## Start here

| Deliverable | Authoritative location | Language |
|---|---|---|
| Application and source | This repository, current `main`; authentication baseline `2e55f2e23c3cf665228a405fa0085027de9f6d7d` | English |
| Account behavior and security boundaries | [AUTHENTICATION](docs/AUTHENTICATION.md) | English |
| Requirement-to-evidence mapping | [Traceability](docs/REQUIREMENTS_TRACEABILITY.md) | English |
| Overall and segment forecasting results | [Segment results](docs/RESULTS_BY_SEGMENT.md) | English |
| Rehearsal and sign-off | [Acceptance checklist](docs/ACCEPTANCE_TEST.md) | English |
| Academic report | `StockWise_Semester_A_Submission_HE.docx`, shared separately | Hebrew |
| Summary presentation | [Updated Canva submission edition](https://www.canva.com/design/DAHepKwSV7E/edit); `StockWise_Semester_A_Submission_HE.pptx` shared separately | Hebrew |
| Editable design | [StockWise Sky & Cloud](https://www.figma.com/design/9ziUOEYLdXyLJgZ0bIth3M) | English |

Submission documents containing personal identifiers are intentionally not committed. The previous demonstration ZIP is a **data and saved-results source**, not a current source-code release. Do not overwrite current source with it.

## What is implemented

Python processing and forecasting; relational SQLite retail data; seven Sky & Cloud workspace destinations; registered local access; server-protected data endpoints and export. Accounts are in `database/users.db`, not the retail database. All accounts on one installation share the same dataset. Operator workflows (import, training, simulation) run through command-line scripts, not fictitious web buttons.

A baseline and advanced models, three chronological evaluation windows, 14,640 holdout forecasts, initial purchasing rules and simulation are implemented. The 22 inconsistent August product-store pairs remain blocked. The simulation includes 217 consistent pairs and excludes 23 at its different opening date. Retail source data and forecasts were not changed in this submission synchronization.

## Update and demonstrate

Stop the server with Ctrl+C, then from the repository root:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe run_dashboard.py
```

Open `http://127.0.0.1:8765`, register once, sign in, and follow the acceptance checklist. Do not open `web/index.html` as a file. Existing demo data and accounts do not need to be reinstalled. Preserve local changes if Git refuses the update.

## Independent submission audit

```powershell
.\.venv\Scripts\python.exe tools/submission_audit.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_submission*.py' -v
```

The standard-library audit checks the source manifest, saved validation predictions and all metric cuts, holdout keys, purchasing safeguards and retail database integrity. It writes only its report, does not touch accounts, and does not train models. Nine audit checks, seven audit-unit tests and three source-packaging tests passed against the supplied package during this synchronization. This does **not** mean the entire application suite was rerun.

The previous authentication release recorded 40 account + 32 core + 22 presentation/HTTP tests. Its browser limitations remain documented in AUTHENTICATION.md. Previous test runs, current artifact audits and the team's Windows acceptance are separate evidence sets; do not add them up into a claim of one complete new test run.

## Source snapshot for hand-in

```powershell
.\.venv\Scripts\python.exe tools/build_submission.py
```

This packages the current **committed** source using Git, records the commit, and refuses a dirty tracked working tree. It includes no untracked data, user accounts, virtual environments or documents. Provide the original approved data package separately through the course's submission channel. Do not publish it or account records.

## Gates that require people, not generated evidence

- Run and record the complete registered-user scenario on the team's Windows computers. Installation/startup was observed; full authenticated acceptance and the proposed three-second response target remain unverified.
- Confirm the chosen use cases, promotion-availability assumption, in-transit discrepancies, inventory assumptions and SQLite rationale with the supervisor.
- Record actual team contributions, responsibilities and official deadlines. No names, approvals, signatures or successful results have been invented.
- Review the Hebrew report, presentation and code together before uploading them to the course system.

Public hosting, verified email, password recovery, MFA, role-based access, multi-tenant data and real supplier orders are outside this local Semester A implementation. They must not be implied by a polished UI or a Figma click-through.
