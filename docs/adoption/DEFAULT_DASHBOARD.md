# Sovereign default dashboard · 30 December 2026

The pilot serves Sovereign at / and /sovereign. Sign in at http://localhost:8501/ for the local preview. The previous shell is available at /classic through All research tools. My REGIME and the operations page link to 14 specialist workspaces. Open /classic#portfolio, /classic#risk and /classic#performance for the former views where route names overlap. Non-overlapping old workspace hashes redirect to /classic. Both shells use the same session and storage. The standalone public design reference contains illustrations and must never be treated as operational evidence.

## Reconciliation

No new database or investment ledger was created. Server-side records, review identity, revisions, PDFs and controls remain authoritative. The migration changes display and access. It does not import brokerage data. Specialist actions including approvals, funding edits and research decisions continue to run in the original authenticated workflows.

| View | Existing evidence | Controls |
|---|---|---|
| Capital Cockpit | /api/weekly and /api/workspace | Match weekly research ID, weekly price date, daily session and each proposal revision. Four sets of nonnegative weights must sum separately to one. Signed risk shares require positive volatility and a reconciled total. |
| Archived plans | /api/dashboard plans | Separate historical dates and expected metrics for unexecutable planning previews. |
| Market Pulse | /api/dashboard latest_market and catalogue | Require the dated historical adjusted close to equal the final history point. Show quote units. No forward fill. |
| Operations | /api/observations and /api/workspace | Scheduler, pipeline, prospective sessions and authenticated review history. |
| Reports | /api/reporting | Investor, firm and shareholder periods and objectives matched to the market session. |
| Currency | /api/uganda-fx | Reuses the existing form, controller and Decimal backend. Session CSRF is required for calculations. Portfolio accounting remains USD. |
| Atlas | pilot/atlas.json and /api/macro-monitor | Annual observations are descriptive only. US release-aware series remain distinct. |

At verification, daily evidence was dated 29 December 2026 and weekly evidence 24 December. Of 35 instruments, 31 had a matched close. ALLW, 7203.T, SHEL.L and XLV lacked usable history. The approved FX feed was unconfigured. Supply a reviewed PILOT_UGANDA_FX_RATES file to use observed rates. No earned account returns or issuer-level holdings appeared in the workspace. Do not equate reported country statistics with portfolio exposures.

## Atlas provenance

[Public-domain Natural Earth Admin 0 at 1:110m](https://www.naturalearthdata.com/downloads/110m-cultural-vectors/110m-admin-0-countries/) provides generalized boundaries. The equirectangular projection distorts area at higher latitudes. Zoom fits the largest polygon and retains surrounding geometry. Small islands and disputed boundaries require more detailed cartography. Do not use for legal determinations.

World Bank, World Development Indicators, [annual real GDP growth](https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG) and [consumer price inflation](https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG), dataset update 16 December 2026. Data are selected by economy code for the most recent non-null annual value in 2022–2025. Units are already percentage points. The profiles are an offline extraction, not an endorsement by the World Bank. Revised values do not enter any model, forecast or backtest. The 177 boundaries have 166 GDP and 156 CPI observations, including 162 and 147 respectively dated 2025.

The sources object in pilot/atlas.json records each URL and original SHA-256. To rebuild with the same files, place them in var/adoption as earth.json, NY.GDP.MKTP.KD.ZG.json and FP.CPI.TOTL.ZG.json. Run .venv/bin/python sovereign_atlas.py. Review hashes, vintages and changed coverage before accepting updates. Run the tests and browser procedure in ACCEPTANCE.md. For development startup use its existing local preview command. Historical acceptance measurements in that document describe the earlier alternate-shell milestone.

## Design protocol

The classic specialist workspace and sign-in page use the Sovereign Georgia display face, uppercase gold labels, 12px panels, 6px controls and a 2px focus outline with a 3px offset. The dark classic rail keeps its gold brand and focus outline. The classic topbar breadcrumb retains sentence case. Sign-in and password change share the same template. Use `--line-strong` for field boundaries and reserve `--line` for subtle separators.

The classic shell loads investor.css, pilot.css and decision-workspace.css in that order. The screen rules under `html body[data-atmosphere]` leave the separate Sovereign shell and print output alone. The scoped hero and intelligence-strip override takes precedence over the link colour without changing anchors or the 4px accent border. Atlas gold #c9aa72 measures 7.94:1 on #081b25 and 6.24:1 on #12303e. Ivory gold #7a5a22 measures 5.00:1 on #e5e5dc and 6.12:1 on the lighter #fcfbf7 sign-in panel.

The classic tables use 11px medium headers and generally 12px body text. Padding depends on the table and density setting. Ivory uses dark text on light surfaces. Horizontal scrolling stays inside wide table wrappers.

The pilot presentation files are outside the dashboard source seal. `dashboard_publication.py` also fingerprints viewer sources and calls `strategy_integrity.seal_dashboard` to bind the payload, HTML, source hashes and PDF evidence. Changes to sealed sources require separate review. A pilot restyle requires no republication.

## Rollback

For immediate access use /classic. To undo the default change, use the previous checkpoint e208e94 in an isolated worktree with the same authenticated pilot configuration, after stopping the current process. No research state or credentials need to be rewritten. Do not run two servers against the same state simultaneously.

## Local verification

The 30 December run used one Chromium instance. The active root and return link from specialist tools passed. The browser selected Uganda using map coordinates, checked the annual value, toggled country zoom, loaded all mandate tables and the archived panel, exercised the converter, and verified the weekly PDF, keyboard search, bookmarking and recovery from missing weekly data. With an explicitly entered test rate of 4,000 UGX per USD, 400,000 UGX returned USD 100.00. This is a calculation test only.

The local API captures matched on weekly research ID. An independent comparison by symbol found the same 26 weights across both endpoints (short 6, medium 6, long 7, aggregate 7). Decimal sums of weights and signed risk shares in each mandate deviated from one by less than 1e-15. No values were rescaled.

The visual runner recorded 101 connected screenshots, 19 additional shared-fixture comparisons and 95 route/theme axe scans. It reported no document overflow, browser errors or automated accessibility violations. The observed login-to-grid time was 3.12 seconds, not a load test. Private artifacts are in var/adoption including review.log, chromium-results.json, accessibility.json, pairs/, uganda.png and uganda-zoom.png. The prior comparison images will differ because of the revised geography and evidence. These checks cover one engine and do not establish WCAG conformance, institutional approval or readiness to deploy.

Final repository regression run: 1,738 passed in 135.48 seconds. Ruff, the assembled JavaScript syntax check and all three untouched reference digests passed. See var/adoption/full.xml and full.log.
