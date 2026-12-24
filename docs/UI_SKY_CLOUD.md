# Sky & Cloud interface — synchronized submission edition

Updated 24 December 2026. This document describes the current authenticated local application, replacing the earlier visual-only access description.

## Design and runtime mapping

[Editable Figma source](https://www.figma.com/design/9ziUOEYLdXyLJgZ0bIth3M)

| Figma frame | Node | Runtime interpretation |
|---|---|---|
| Website home concept | `4:29` | Historical design concept, not an anonymous retail-data page |
| Sign in | `4:120` | `/login`, real server authentication |
| Dashboard | `4:195` | Authenticated `#overview` |
| Inventory | `4:356` | Authenticated `#inventory` |
| Forecasting | `4:478` | Authenticated `#forecast` |
| Purchase plan | `12:159` | Authenticated `#purchase` |
| Reports and data quality | `12:314` | Authenticated `#performance` |
| Branches | `12:475` | Authenticated `#branches` |
| Account/settings | `12:641` | Authenticated `#settings` |
| Loading, empty, error and blocked | `12:801` | Contextual application states |
| Create an account | `29:391` | `/register`; successful registration still requires sign-in |
| Account success/error/session states | `29:436` | Design examples of actual access-state behavior |

Existing screens remain editable. New account views reuse the local primary-button component, original cloud and Inter typography. Registration links, return-to-sign-in actions and seven workspace sign-out controls are connected. Figma is a click-through specification, not an authentication system: it does not validate passwords or enforce server sessions.

The home concept is explicitly labeled as a design reference; the running application opens at sign-in. Unsupported remember-me, password-recovery and account-role claims must not be inferred from older designs.

## Visual implementation

The app retains vanilla HTML/CSS/JavaScript and a Python server. No React, Tailwind or Streamlit build step was introduced. Core design values are background `#F2F7FD`, primary `#387AC8`, ink `#162B50`, muted `#60738F`, border `#DDE7F3`, sky `#DCEBFC`, mint `#E1F5EE`, peach `#FFF0E6` and lavender `#ECEBFC`. The desktop sidebar is 244px; responsive layouts use a toggleable sidebar and scrollable tables.

Original cloud and menu-marker assets remain local SVGs, 32×32 and 8×8. No temporary Figma asset URL is used at runtime. The workspace requests Inter with a system fallback; offline typography can differ if the font is unavailable. Font files are not distributed.

`web/auth.html`, `auth.css` and `auth.js` implement the account forms; `account.css` supports authenticated account controls. See [AUTHENTICATION](AUTHENTICATION.md) for exact storage, session and security boundaries.

## Functional scope

Overview values come from saved records. Inventory filtering includes product, branch, category, status and search. Forecast charts separate observed sales from unlabeled holdout predictions. Purchase details display saved quantities, reasons and warnings. Data-review status overrides low-stock/excess labels when in-transit records disagree. Export is not a supplier order.

Reports display model windows, simulation and quality checks. Detailed store/category/product cuts are documented in [RESULTS_BY_SEGMENT](RESULTS_BY_SEGMENT.md) and the Hebrew submission; this update does not claim a new interactive segment-analysis page.

All data APIs and CSV export require a valid server session. Registration, sign-in and logout are real local features. Email verification, recovery, roles, multi-tenant workspaces, product editing and public deployment remain absent. Data come from the supplied synthetic project artifacts, not the static values in Figma.

## Verification and update

Account screens were checked for editable text/components, Inter fonts, wrapping and navigation. The Hebrew report and presentation use saved implementation screenshots with captions distinguishing them from team-machine acceptance.

Historical UI and authentication tests are recorded separately in [VALIDATION](VALIDATION.md). No claim is made that every browser check was rerun during document/design synchronization. Follow [ACCEPTANCE_TEST](ACCEPTANCE_TEST.md) on the team's computers.

Stop the server, run `git pull --ff-only`, then `python run_dashboard.py` in the project's environment. Existing data and accounts do not need reinstallation. Never overwrite current code with the older data package.
