# Sky & Cloud interface

## Design source and scope

The interface follows the team's **StockWise – Sky & Cloud | Soft Modern UI** Figma design:
https://www.figma.com/design/9ziUOEYLdXyLJgZ0bIth3M

The five existing screens were preserved in Figma. Additional editable screens reuse the existing primary button, navigation, metric and table-row components, with Inter typography. Sidebar destinations and relevant recovery links are connected as native prototype interactions.

| Figma frame | Node | Runtime destination |
|---|---|---|
| Website home | `4:29` | `#home` |
| Prototype access | `4:120` | `#signin` |
| Dashboard | `4:195` | `#overview` |
| Inventory | `4:356` | `#inventory` |
| Forecasting | `4:478` | `#forecast` |
| Purchase plan — added | `12:159` | `#purchase` |
| Reports & data quality — added | `12:314` | `#performance` |
| Branches — added | `12:475` | `#branches` |
| Settings & prototype scope — added | `12:641` | `#settings` |
| Loading / Empty / Error / Blocked — added | `12:801` | Contextual application states |

Figma version before integration: `2436482763727193053`.
Figma version after additions and navigation: `2436499716491581101`.

Static Figma values are design examples, not experiment results. The implementation reads the existing synthetic-data outputs. The seven workspace routes do not imply seven independent backend modules.

## Visual implementation

`web/index.html`, `web/styles.css` and `web/app.js` use the existing vanilla HTML/CSS/JavaScript stack. No React, Tailwind, Streamlit or build step was introduced. The local Python server serves only explicitly allowlisted application assets and the existing read-only API routes.

Core tokens come from the inspected design: background `#F2F7FD`, primary blue `#387AC8`, ink `#162B50`, muted text `#60738F`, border `#DDE7F3`, sky `#DCEBFC`, mint `#E1F5EE`, peach `#FFF0E6`, and lavender `#ECEBFC`. The desktop sidebar is 244px wide and cards use rounded corners and the original spacing language. Mobile layouts adapt the composition and provide a toggleable sidebar and horizontally scrollable tables.

The original cloud icon and navigation marker were exported as local SVG assets. Their source dimensions remain 32×32 and 8×8. No temporary Figma asset URL is used at runtime. Inter is requested through an optional Google Fonts stylesheet, with a system fallback; font files are not bundled. Offline rendering may use the fallback unless Inter is already installed.

## Working behavior

- Overview counts are computed from loaded records; the preview chart is explicitly a representative product–store series, not a network total.
- Inventory supports branch, product, category, status and text filters, with pagination across all matching rows.
- Forecasting separates observed history from the closed-holdout forecast, validates date ranges and exports the selected pair's 61-day prediction file.
- Purchase planning shows positive, zero-order and blocked results distinctly. A details dialog explains the saved quantities, lead time, safety stock, dates and warnings. CSV export does not send an order.
- Reports show four models across three chronological validation windows, the existing simulation results, exclusions and data-quality checks.
- Branches drill down to filtered inventory. Settings expose read-only configuration and a browser-local display-density preference.
- Empty results, loading, missing data and request failures have explicit recovery actions. No default metric is presented as a successful result when data loading fails.

The read-only presentation service adds category labels from the source catalog and first-seven-day totals from saved predictions. It does not retrain models or recompute the purchasing policy.

Display status rules are transparent: a discrepancy between in-transit units and open orders is **Data review** and overrides other labels. Otherwise coverage below nominal lead time is **Low stock**, and inventory position above the saved target is **Above target**. Other rows are labelled **Within plan**. These are presentation rules, not a new validated stock-risk model.

## Deliberate limitations

The account screen is a **visual prototype only**: email and password inputs are disabled and no credentials are sent or stored. There is no registration, password recovery, production authentication, role-based authorization, live supplier integration or product-editing workflow. The original design's add-product action is not misrepresented as implemented; the runtime provides a working inventory export instead. The server remains bound to `127.0.0.1`.

Source product and branch names, explanatory texts from older local outputs and original `_he` field names are preserved. Maintained UI labels, comments and repository documentation are English. Academic submission documents remain Hebrew and are not committed.

The snapshot is **2026-08-31**, not live inventory. Closed-holdout truth is unavailable. Simulated cost savings are scenario results, not proof of commercial savings.

## Validation performed for this update

On the supplied demonstration package, the following selected suite passed **53 tests**: 32 project checks and 21 presentation/HTTP checks.

```powershell
python -m pytest -q tests/test_project.py tests/test_sky_cloud.py
```

The two existing language-sensitive tests now verify the same data safeguards with both original Hebrew outputs and regenerated English outputs. The separate demo-installer test file was not rerun as part of this design update.

The browser script passed **22 checks**, covering navigation, real counts, source SVG dimensions, pagination, filters, a details dialog, forecast/date handling, CSV exports, all 22 blocked pairs, model comparisons, branch drill-down, settings, the no-credentials access screen, mobile layout, error recovery and absence of JavaScript exceptions. The actual local `DashboardData` service was injected into Chromium because browser loopback access was restricted in the validation environment. HTTP routes were tested separately with pytest; this is not a claim that a browser-to-server live session was tested there.

```powershell
python -m pip install playwright
python -m playwright install chromium
python tools/browser_checks.py
```

`python tools/browser_checks.py --live` is provided for environments that permit browser loopback access. This optional mode requires separate local verification. Generated screenshots and `reports/sky_cloud_browser_tests.json` are kept outside Git. The report explicitly records the selected execution mode.

Checksums confirmed that `outputs/recommendations.csv`, `outputs/holdout_predictions.csv` and `database/stockwise.db` were unchanged by the tested UI flows. No forecasting model was retrained for this update. Tests are not a substitute for team-machine validation, usability testing, load testing or a security assessment.

## Update an existing local checkout

Stop the running dashboard with `Ctrl+C`, then use the repository root:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe run_dashboard.py
```

Open `http://127.0.0.1:8765` and use a hard refresh if an older interface remains visible. Existing local data do not need to be copied again or retrained. If Git reports conflicting local changes, preserve them and resolve the conflict rather than using a destructive reset. If the demo outputs have not been installed, follow `docs/DEMO_SETUP.md` first.
