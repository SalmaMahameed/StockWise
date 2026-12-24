# Registration and account access

StockWise now requires a registered account and a valid server-side session before the workspace or any data endpoint can be accessed. This replaces the former visual-only sign-in prototype. The Sky & Cloud workspace styling remains unchanged; the new account forms follow its palette and rounded components.

## Existing Windows checkout

Stop the existing server with Ctrl+C, then run from the StockWise directory:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe run_dashboard.py
```

Open `http://127.0.0.1:8765`. An anonymous visit redirects to `/login`. Choose **Create an account**, enter your name, email, a unique 15–128 character password/passphrase and matching confirmation. Successful registration returns to sign-in; it does not grant a session automatically. Sign in with those credentials. **Sign out** invalidates the server session.

No new dependencies, data installation or model training is needed for this change. Do not open `web/index.html` directly. If Git refuses the pull due to local changes, preserve those changes instead of resetting or deleting them.

## Data sources and account persistence

The authenticated workspace continues reading the supplied project artifacts:

- `data/raw/products.csv`: original product/category information.
- `database/stockwise.db`: original historical sales, read-only queries.
- `outputs/recommendations.csv` and `outputs/holdout_predictions.csv`: existing saved outputs.
- `reports/`: existing validation, quality, model-selection and simulation reports.

Registration does not import, modify, fabricate or retrain any retail data. Missing artifacts produce an explicit data-unavailable message rather than replacement demo values. Source product names remain in their original language. The source dataset is synthetic; the displayed calculations are the saved project experiment outputs, not live retail transactions.

`database/users.db` is created automatically for account records and sessions. It is separate from `stockwise.db` and excluded by the existing `*.db` gitignore rule. Accounts survive server restarts. Do not delete or upload this database, including through the GitHub web uploader.

All accounts on one installation access the **same shared project dataset**, with no per-user retail workspace or administrative role distinction. Accounts are local to that installation. Pulling code on another computer does not transfer accounts or passwords. No account is pre-created for the owner or teammates.

## Implemented controls

- Passwords use salted scrypt hashes (`N=2^17`, `r=8`, `p=1`); plaintext passwords are never stored.
- Random session identifiers are kept in HttpOnly, SameSite=Strict cookies. Only hashes of session tokens are stored in the account database.
- Server-side idle timeout is 30 minutes; absolute lifetime is 8 hours. Background session checks do not extend the idle deadline.
- Logout invalidates the session in the database. Usernames and emails are rendered as text, not HTML.
- Registration and login validate their inputs on the server; duplicate accounts cannot bypass the unique-email constraint.
- Login failures use a common message. Account/IP attempts are throttled in process memory. This throttling resets when the local server restarts.
- All mutating requests require JSON, an exact same origin, a validated Host and a signed CSRF token. Request sizes are bounded.
- Every data endpoint, including CSV export, checks the session before reading the supplied artifacts. Hiding a browser link is not the access-control boundary.
- The application only serves an explicit set of static assets; neither account databases nor original data files are directly downloadable.
- Browser passwords and session tokens are not placed in localStorage or sessionStorage. Display-density preferences are unrelated to credentials.

## Explicit limitations

This is real account verification for the **local academic prototype**, not a production identity service. The server remains bound to `127.0.0.1` and uses local HTTP. Cookies intentionally omit `Secure` on this HTTP-only loopback server. Do not expose it publicly or use a tunnel as a substitute for a production deployment.

Email is an account identifier, not a verified identity: no verification email or recovery message is sent. Password reset, MFA, invitation-only registration, administrator approval, user management and role-based or tenant-specific access are not implemented. Anyone who can use this local installation can self-register. Use a unique project password, not a GitHub, email or other reused password.

An Internet deployment requires a separately reviewed design: HTTPS, Secure cookies, a production server/framework, persistent/distributed throttling, account recovery and verification, authorization rules, operational logging and security testing. People with filesystem access to the computer still have filesystem access to local data; website login does not encrypt or isolate the computer's files.

Earlier design/implementation notes describing visual-only access document the previous version; this guide and the current server code supersede those statements. Figma mockups and the Hebrew academic document were not edited by this authentication change.

## Validation performed for this update

Executed in the assistant's Linux working environment with temporary test accounts, using the supplied dataset where applicable:

- `tests/test_auth.py`: 40 passed.
- `tests/test_project.py`: 32 passed.
- `tests/test_sky_cloud.py`: 22 passed.
- Python compilation and JavaScript syntax checks passed.
- SHA-256 comparison of 69 pre-existing source/data/result artifacts found no changes.
- 16 browser DOM/interaction checks passed through a Python request bridge to the real local HTTP server, including registration, login, wrong credentials, data filtering, forecast display, blocked recommendations, logout and narrow-screen registration.

The environment blocked Chromium's direct navigation to loopback addresses. Consequently, those 16 browser checks were not a direct browser-to-server network run. HTTP authorization was independently exercised by the Python tests. Workspace browser tests used local CSS scaffolding, so they do not establish new pixel-perfect fidelity; the original repository workspace stylesheet was not changed.

`tools/browser_checks.py` provides direct loopback HTTP browser checks for a normal local environment. This direct runner still needs execution on the team's computers. It uses a disposable account database, never a real user account. The ten existing installer tests were not rerun as part of this authentication change. No GitHub Actions run, Windows compatibility certification, penetration test or load test is implied by the local results.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_auth.py tests/test_project.py tests/test_sky_cloud.py -q
```

The last two modules require the installed data package and full testing/model dependencies. The first module can run without that dataset; its dataset-specific test then skips. Playwright and its browser must be installed separately to run `python tools/browser_checks.py`.
