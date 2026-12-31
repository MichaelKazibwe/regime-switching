# Approved Sovereign Intelligence v1 adoption

Isolated branch integration/sovereign-prototype-v1 from 9d5b159. Pre-existing untracked files were the two private PDFs. The original archive remains in Downloads. The extracted reference is under design_reference/sovereign_intelligence_v1. All three SHA-256 checks and the ZIP CRC passed. The previous checkpoint passed 1,735 tests and the local authenticated browser suite in three engines (var/sovereign/evidence). See docs/frontend-v2 for the pre-change inventory and release limitations.

The app is the authenticated pilot_server.py with a JavaScript shell and separate Python research services. Preserve the existing authentication database, saved work, weekly and daily seals and all original routes. No Streamlit migration is needed. The dedicated view uses the same session and requests research evidence from existing APIs. No data migration or model deployment is authorised.

## Gates

- [x] Archive, original source, baseline and isolation
- [x] Golden capture and live comparison
- [x] Authenticated bindings and interaction checks
- [x] Regression and automated browser review
- [ ] Owner visual acceptance, assistive technology and browser qualification

## Architecture and route coverage

The reference is never an application data source. The login redirect returns to /sovereign, which uses the original session, a script digest in CSP and same-origin APIs. pilot/sovereign.html and pilot/sovereign.css retain the prototype shell and stylesheet. The light theme overrides improve text contrast. pilot/sovereign.js owns routing, charts and local UI state. pilot/sovereign-data.js validates units, dates and status before display. The date strip distinguishes weekly prices from the daily session. Refresh on tab visibility re-reads the source snapshots. A browser bookmark stores a page identifier on this device only.

| Hash | Connected service or local method | Evidence boundary |
|---|---|---|
| home | weekly, macro-monitor and shadow forecast | Market pulse covers proposal positions |
| markets | weekly aggregate | Adjusted 26-week momentum |
| atlas | macro-monitor | US observations only, other regions explicitly unavailable |
| compass | macro-alpha, macro-monitor | Shadow probabilities and unconditional baseline, no trading |
| portfolio | weekly mandate_benchmarks | Matched cash and policy diagnostics, no funded NAV |
| allocation | weekly allocations | Capital and signed risk shares, no inferred flows |
| strategies | dashboard.training | Frozen history, not future performance |
| asset | weekly allocations | Instrument details for published positions |
| forecast | weekly projections | Discrete percentile intervals instead of invented continuous paths |
| risk | weekly replay and declared shocks | Historical and hypothetical results kept separate |
| scenario | macro-monitor, weekly | Past observations, published shocks and simulations. Continuous shock controls disabled pending a validated response function |
| quant | weekly proposal and policy | Actual allocations replace unsupported frontier. Diagnostics link to engine |
| performance | dashboard.training | Retrospective strategies and controls over aligned dates |
| wealth | local wealthPath | Hypothetical effective annual rate converted to monthly, deposits at month end, USD before tax and costs |
| reports | weekly and authenticated PDF | Existing publication only |
| operations | weekly, original workspaces | Existing approval and review controls retained |
| workspace | browser storage | Bookmarks and preferences, no portfolio overrides |
| universe | local conceptual relationship diagram | Not measured correlations |
| models | macro-alpha and monitor | Evidence and governance links, no automatic promotion |

## Running and restoring

From project root with the pre-existing local development snapshots and virtual environment, start the reference in a separate terminal if needed.

```sh
.venv/bin/python -m http.server 8765 --bind 127.0.0.1 --directory design_reference/sovereign_intelligence_v1/approved-reference
```

For the authenticated preview use the following command only when port 8501 is free.

```sh
export PILOT_DAILY_ROOT="$PWD/var/development-preview/daily-current" PILOT_WEEKLY_ROOT="$PWD/var/development-preview/weekly-current" PILOT_TELEMETRY_ROOT="$PWD/var/pilot-telemetry"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1; 
snap="$(.venv/bin/python -c 'from pilot_daily import revision_directory; import os; print(revision_directory(os.environ["PILOT_DAILY_ROOT"])[1])')" || exit 1
exec .venv/bin/python pilot_server.py --snapshot "$snap/launch.json" --benchmark "$snap/benchmark.json" --state "$PWD/var/development-preview/state" --origin http://localhost:8501 --port 8501 --bind 127.0.0.1 --insecure-local --live-ui
```

Open http://localhost:8501/sovereign. The original interface remains at http://localhost:8501/. Neither server should be exposed externally. To roll back the view immediately, use / and close the new tab. To roll back the server, stop the preview gracefully and switch to the prior branch at 9d5b159 after saving changes. Relaunch with the same snapshot and state paths. No database rollback is needed.

## Reproduction

Use the repository virtual environment with pytest, Playwright, Pillow, Chromium under var/v1-qa-webkit, and local axe-core 4.10.3 at var/sovereign/evidence/axe.min.js (SHA-256 pinned in the runner). Use the existing loopback development account only. The runner reads the local preview login file. Do not share that file, authenticated captures or source JSON publicly.

```sh
(cd design_reference/sovereign_intelligence_v1 && shasum -a 256 -c SHA256SUMS.txt)
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
mkdir -p var/adoption
.venv/bin/python -m pytest -q --junitxml=var/adoption/full.xml
.venv/bin/ruff check pilot_server.py test_sovereign.py sovereign_ui_verification.py
.venv/bin/python sovereign_ui_verification.py
```

Run sequentially with adequate memory and CPU headroom. The isolated browser first captures the unchanged reference, then signs into a separate context and captures connected views. The final control pass injects only the reference holdings, regimes, strategy rows and candidates into the disposable test page. Dates, publication metadata and other evidence remain real. No test fixture is shipped to the app. No masking. Comparison ratios count pixels with nonzero luminance of the absolute RGB difference. They measure visible change, including legitimate data changes, not correctness.

## Verification checkpoint · 30 December 2026

1,737 tests passed in 136.37 seconds, including test_sovereign_shell_matches_signed_script_and_design and test_sovereign_adapters. Ruff and Node syntax checks passed. Reference hashes rechecked. Local evidence lives in var/adoption/full.xml, full.log, review.log, chromium-results.json, accessibility.json and controlled.json.

Chromium rendered 19 routes at 1440×900, 1280×800, 768×1024 and 390×844 plus all 25 landing mode and palette pairs at 390×844. No document overflow, reported JS errors or HTTP failures. The observed login-to-grid interval was 2.06 seconds in one run, not a production latency estimate. The daily session was 2026-12-29 and weekly evidence 2026-12-24.

The first axe run caught light text contrast issues. Adjusted small labels and action text in the integrated HTML. The first combined browser check failed on Playwright string evaluation, so the runner polls the page without weakening CSP. The rerun passed. Zero automated violations across 95 desktop route and theme states under axe WCAG A/AA tags through 2.2. This does not establish WCAG conformance. Manual screen reader testing, full keyboard traversal, other browser engines on this revision and user visual acceptance remain open.

Verified login redirect, sign-out, route history, filters, tabs, scatter point, evidence drawer, search, focus, bookmark reload, theme and depth controls, zero and negative rate planning, disabled unsupported scenario sliders, authenticated PDF signature and recovery from an empty weekly response. At zero interest, USD 200 plus 24 monthly payments of USD 100 yielded USD 2,600. No changes to the engine, approval logic, databases or issued publications were required.

## Visual review

See var/adoption/comparison.png and pairs/ within that directory. Reference on left, connected view on right. The largest live difference was tablet Atlas (33.34%) where dated macro rows extend the profile and shift the next card. Other substantial changes include longer model and governance evidence, the actual publication, interval chart and constrained weights. These are visible departures from the illustration. Exact pixel parity is not claimed. A generic R replaces mock initials.

| 1440×900 route | Connected difference | Shared fixture difference |
|---|---:|---:|
| home | 1.71% | 1.47% |
| markets | 2.25% | 0.22% |
| atlas | 29.43% | 29.43% |
| compass | 1.20% | 1.20% |
| portfolio | 0.75% | 0.71% |
| allocation | 1.15% | 0.83% |
| strategies | 2.69% | 1.34% |
| asset | 1.34% | 0.96% |
| forecast | 14.90% | 14.90% |
| risk | 6.84% | 5.73% |
| scenario | 7.12% | 7.12% |
| quant | 19.92% | 19.96% |
| performance | 4.58% | 0.67% |
| wealth | 0.67% | 0.67% |
| reports | 13.97% | 13.97% |
| operations | 17.92% | 17.92% |
| workspace | 0.15% | 0.15% |
| universe | 0.35% | 0.35% |
| models | 24.17% | 24.17% |

## Design protocol checkpoint · 31 December 2026

Chromium 159 on the authenticated loopback preview covered sign-in, 19 Sovereign pages and 14 classic views including proposal analysis. The 34 captures and three metadata entries in the private report recorded no HTTP errors, page exceptions, console errors or document overflow. Navigating away during loading can cancel pending requests. The earlier 36-entry report omitted proposal analysis. Keep browser artifacts local under `var/`.

Across 19 widths from 320 to 1920px in Atlas and Ivory, the classic title measured 46px at 1440, 31px at 900 and 27px at 700. Sign-in measured 42px at 1440, 31px at 700 and 29px at 520. The context bar measured 55px at 1440, 198px at 520 and 245px at 320. It wraps before the 760px layout change. Narrow navigation uses less horizontal padding to keep labels intact.

The classic workspace contained 29 eyebrow nodes at initial measurement and 35 after more panels loaded, including hidden panels. They used 11px uppercase text at weight 600, 1.6px tracking and the palette gold. Count visible cells separately from cached tables. Decision home had nine visible cells, holdings 16, cycle lab 132, risk and evidence zero and macro 870 for this snapshot.

Login border contrast against panel and field rose from 1.52:1 against the Atlas panel to 4.14:1 against the panel and 4.97:1 against the field. Ivory rose from 1.40:1 against the panel to 3.77:1 and 3.18:1 respectively. Keyboard focus on the username field measured 7.75:1 in Atlas and 11.39:1 in Ivory against the panel. These checks do not establish WCAG conformance.

### Reading the macro monitor

For the 30 December 2026 market session, the fourth quarter had 42 valid US regime classifications across 63 sessions. The captured ALFRED CPIAUCSL record for October 2025 has an empty value. From 11 November through 10 December 2026 the latest available CPI month was October 2026, so its exact year-earlier comparison was missing. The monitor displayed 21 unavailable regimes and one additional occurrence of “Unavailable” in the explanatory text. The adjacent 0.64 and 0.67 are 10-year minus 3-month Treasury spreads in percentage points.

The daily monitor retains valid component observations. Invalid sessions are excluded from regime frequencies and eligible training pairs. The strategy code explicitly flags unavailable inputs and applies a defensive fallback, including a zero exposure factor in the simulation. The missing CPI observation is never recorded as a zero CPI level. Review historical vintage gaps separately before expanding coverage.
