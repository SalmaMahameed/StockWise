# Semester A requirements and evidence

This is the current mapping for the Hebrew report chapters 2–6. FR-01–13 retain their previous identifiers. FR-14–16 capture the user's implemented account-access extension; they are not presented as newly invented mandatory syllabus requirements. Logical operator/manager actors are **not** implemented authorization roles.

| ID | Requirement | Evidence / execution path | Status |
|---|---|---|---|
| FR-01 | Relational import | `database.py`, SQLite retail DB, optional SQL Server schema | Implemented locally |
| FR-02 | Data quality | `quality.py`, 107-check report | Implemented; in-transit discrepancy retained |
| FR-03 | At least five EDA findings | `eda.py`, eight documented findings and charts | Descriptive analysis |
| FR-04 | Baseline and advanced forecasting | `forecast.py`, two baselines and two advanced models | Three 61-day validation windows |
| FR-05 | MAE, WAPE, Bias and cuts | Overall + store/category/product reports; `RESULTS_BY_SEGMENT.md` | Recomputed by artifact audit |
| FR-06 | Holdout export | 14,640 keys, original schema/order, finite non-negative forecasts | Valid format; truth unavailable |
| FR-07 | Inventory filtering | Authenticated inventory page | Implemented |
| FR-08 | Shortage / excess alerts | Coverage and target-stock display rules | Implemented; alert accuracy not measured |
| FR-09 | Historical/forecast chart | Product, branch and date range | Implemented |
| FR-10 | Safety stock and reorder point | `inventory.py`, explicit normal-approximation assumptions | Initial heuristic |
| FR-11 | Explained purchase recommendation | Saved batch output; authenticated display/export | 5 positive, 22 blocked, 213 no order |
| FR-12 | Policy comparison | Simulation on 217 consistent series | Scenario result, not business savings |
| FR-13 | Performance view | Validation, quality and simulation reports | Implemented |
| FR-14 | Register local account | `auth.py`, `/api/auth/register`; UC11 | Implemented; no email ownership verification |
| FR-15 | Sign in and protect data | Server session checks; UC12 | Implemented for local shared workspace |
| FR-16 | Sign out | Session invalidation; UC13 | Implemented |

| Quality requirement | Evidence and boundary |
|---|---|
| NFR-01: no future leakage | Chronological cuts and recursive-lag tests; future promotion knowledge is an assumption requiring confirmation |
| NFR-02: reproducibility | Source manifest, seeds, parameters, requirements, README and saved results |
| NFR-03: response time | Proposed three-second team-machine target; not yet measured on the team machines |
| NFR-04: usability | Consistent responsive UI; no formal user study |
| NFR-05: security/configuration | Local binding, secrets outside Git; no penetration-test or production-security certification |
| NFR-06: original data | Source hashes preserved; output files separated |
| NFR-07: infrastructure | Python and relational SQLite selected for local prototype; SQL Server path remains optional and unverified |
| NFR-08: maintainability | Data, forecasting, purchasing, access and UI separated |
| NFR-09: failure behavior | Explicit unavailable/error states; inconsistent inputs block suggestions |
| NFR-10: credential/session storage | Salted password hashing, hashed server session identifiers, local users.db excluded from Git |
| NFR-11: server-side access boundary | Anonymous data/export requests rejected, even without JavaScript; no manager/operator role separation |

The five original detailed use cases are UC01, UC04, UC06, UC07 and UC08. UC11–13 add registration, sign-in and sign-out specifications. Web UC06–08 require an authenticated session; CLI UC01/UC04 depend on local operator access instead. Supervisor confirmation of the selected cases remains a sign-off item.
