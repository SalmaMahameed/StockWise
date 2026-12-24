# Team acceptance and presentation rehearsal

Status: **not executed or signed off on the team's computers by this document**. Fill in real observations after testing; do not replace the pending state with assumptions.

Record date, operating system, Python version, Git commit, tester and pass/fail evidence. Use a unique project-only password. Never put passwords, cookies or users.db in screenshots, issues or the hand-in archive.

| Step | Action | Expected result | Actual result |
|---|---|---|---|
| 1 | Open the local root in a signed-out/private window | Sign-in form; no inventory data | Pending |
| 2 | Request `/api/inventory` without a session | HTTP 401; no records returned | Pending |
| 3 | Register a new local account with matching 15–128 character password | Registration confirmation, then sign-in; no automatic session | Pending |
| 4 | Try incorrect credentials, then correct credentials | Incorrect login refused; correct login opens workspace | Pending |
| 5 | Filter inventory to S001/P001 and inspect a forecast | Original product/branch data and 61-day saved forecast | Pending |
| 6 | Inspect one positive recommendation and one in-transit mismatch | Explained quantity versus explicit blocked state | Pending |
| 7 | Compare fold-3 models; inspect the segment tables in the report | Metrics agree with saved CSVs; no holdout accuracy claim | Pending |
| 8 | Export filtered recommendations | Correct file and selected scope; no submitted supplier order | Pending |
| 9 | Sign out, request protected API and try browser Back | Session invalid; data access remains blocked | Pending |
| 10 | Restart server and sign in to the same account | Account persists; source files and results unchanged | Pending |
| 11 | Measure filtering after data load on the team machine | Record actual timing against proposed 3-second target | Pending |

## Supervisor review record

| Topic | Current documented treatment | Decision / date |
|---|---|---|
| SQLite rather than originally proposed SQL Server | Portable relational local prototype; optional SQL Server schema retained | Pending |
| 22 August in-transit discrepancies | Do not alter source; block automatic recommendation | Pending |
| 23 simulation-opening discrepancies | Exclude, disclose 217-series evaluation scope | Pending |
| Future promotion availability | Explicit feature-availability assumption | Pending |
| Inventory cost and service assumptions | Scenario parameters, not guarantees | Pending |
| Five primary use cases and account extension | UC01/04/06/07/08 plus UC11–13 | Pending |
| Team responsibilities and individual contributions | Record actual work; no invented allocations | Pending |

## Final hand-in

Use the current committed source archive, the separately shared Hebrew report and Hebrew presentation, and the approved original data/results package. Confirm official course deadlines and submission format. The public Internet is not the deployment target; the local prototype must not be exposed through a tunnel merely to share the demo.
