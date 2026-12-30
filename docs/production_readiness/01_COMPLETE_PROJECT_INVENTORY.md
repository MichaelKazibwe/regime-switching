# 01 — Complete Project Inventory

Audit date: 2026-12-30 (UTC) · Auditor: independent institutional audit, non-destructive
Repository: `/Users/michaelkazibwe/Documents/regime switching`
Revision audited: `0bc55415e2ab7d758318ebb97b155f9f337db9b5` on `integration/sovereign-publications-v1`
Working tree at audit time: **28 dirty entries** — 10 modified, 18 untracked (see §7)

> Status vocabulary: **V** verified in this audit · **U** implemented but unverified here ·
> **D** implemented but disconnected · **M** mocked/simulated · **X** deprecated ·
> **B** broken at audit time · **N** not present.

---

## 1. Repository scale (measured)

| Measure | Value | Command |
|---|---:|---|
| Python files (excl. `.venv`, `var`) | **552** | `find . -name '*.py' -not -path './.venv/*' -not -path './var/*' \| wc -l` |
| Python LOC total | **219,937** | `xargs wc -l` |
| Top-level source modules (non-test) | 362 | `ls *.py \| grep -v '^test_' \| wc -l` |
| Top-level test modules | 181 | `ls test_*.py \| wc -l` |
| Git commits | 112 | `git log --oneline \| wc -l` |
| `docs/` files | 118 | `find docs -type f \| wc -l` |
| Frontend files (`pilot/`, `dashboard/`) | 25 + 6 | `ls` |
| Largest module | `regression_suite.py` — 5,689 lines | `wc -l` |

The codebase is a **single flat Python package root**. No `src/` layout, no `pyproject.toml`,
no installable package: modules import each other by bare name and the runtime starts from the
repository root. That is workable for a single-machine pilot and is the origin of the coupling
findings in 02 and 10.

## 2. Component families (functional inventory)

Each family name is a real set of modules on disk; representative file sizes are measured.

| # | Family | Representative modules | Runtime role | Status |
|---|---|---|---|---|
| 1 | Data ingestion | `marketdataloader.py` (1,432 L), `global_market_panel.py`, `global_market_calendar.py`, `tradingcalendar.py`, `validators.py`, `market_quality.py`, `researchdatastore.py` | `yfinance` equity/ETF closes, FRED macro, calendars, content-addressed snapshots | U |
| 2 | Macro intelligence | `macroregime.py`, `macrovintage.py`, `macro_alpha.py`, `macro_forecast_store.py`, `macro_feature_contract.py`, `macro_monitor.py`, `macro_allocation_lab.py`, `investor_macro_feed.py` | Four-quadrant regime classification, forecast ledger, macro feed | U |
| 3 | Expected returns | `expectedreturnforecaster.py`, `expectedreturncalibrator.py`, `capital_market_assumptions.py`, `forecastmodels.py`, `forecast_calibration.py` | Forward return/risk estimates with calibration | U |
| 4 | Covariance | `covarianceengine.py`, `regimecovariance.py`, `ensemblecovariance.py`, `factorcovariance.py`, `basecovariancemodel.py` (+ Ledoit-Wolf in 8 modules) | Shrinkage covariance estimation | U |
| 5 | Portfolio construction | `portfoliooptimizer.py` (**4,137 L**), `constraints.py`, `riskgovernor.py` (1,977 L), `blacklitterman.py` (1,699 L), `positionsizing.py`, `transactioncostmodel.py`, `rebalanceengine.py` | Optimisation, constraints, BL tilt, risk governor, vol targeting, ATR sizing | U |
| 6 | Strategy family | `fourregimestrategies.py`, `fourstrategysimulation.py`, `weekly_portfolios.py`, `smartregimeportfolio.py`, `hybridportfoliopolicy.py`, `diversifiedregimepolicy.py`, `goalportfolio.py`, `growth_resilience.py`, `dynamic_portfolio.py`, `strategy_promotion.py`, `strategy_eligibility.py`, `strategy_integrity.py` | Strategy archetypes and promotion gating | U |
| 7 | Risk controls | `killswitch.py` (738 L), `circuitbreaker.py`, `pretraderiskgate.py` (1,293 L), `productionexecutiongate.py` (1,991 L), `productionriskvalidation.py` (2,599 L), `riskbudgetengine.py`, `drawdownrisk.py`, `stresstailrisk.py`, `scenarioengine.py`, `volatilitycorrelationstress.py`, `optionsriskgovernor.py`, `tailaggregation.py` | Enforced in backend (see 06) | **V** wiring / U runtime |
| 8 | Execution / OMS | `order.py`, `orderbook.py`, `oms.py` (2,356 L), `executionengine.py`, `paperbroker.py` (2,058 L), `livebroker.py` (2,396 L), `brokerexecutionengine.py` (2,731 L), `brokerrouter.py`, `ibkr_paper_probe.py`, `authorizedorder.py`, `posttradeexecutionmonitor.py`, `reconciliationengine.py` | Paper only; live paths exist behind disabled gates | U / **M** |
| 9 | Accounting & mandates | `portfolioaccount.py`, `paperstore.py`, `managed_accounts.py`, `managed_positions.py`, `managed_execution.py`, `pilot_funding.py`, `pilot_history.py`, `portfolio_mandate_checks.py`, `institutional_alm.py` | Ledger, NAV, mandate checks, funding ledger | U |
| 10 | Publishing | `publication_design.py` (1,345 L), `sovereign_publications.py` (486 L), `publication_service.py` (230 L), `publication_schedule.py`, `publication_batch.py`, `publication_analytics.py`, `publication_evidence.py`, `publication_equations.py`, `investor_pdf.py`, `tagged_pdf.py`, `macro_lab_pdf.py`, `monthlyreport.py`, `weekly_portfolio_report.py` | ReportLab PDFs, content-addressed archive | U / **B** scheduled channel |
| 11 | Pilot platform | `pilot_server.py` (1,196 L), `pilot_auth.py` (195 L), `pilot_admin.py` (96 L), `pilot_daily.py` (252 L), `pilot_pipeline.py` (219 L), `pilot_release.py` (299 L), `pilot_snapshot.py`, `pilot_recovery.py`, `pilot_preflight.py`, `research_publisher.py` | The only runtime entry point | **V** static / **B** not running |
| 12 | Scheduling | `local_observation_scheduler.py` (156 L), `scheduled_weekly_portfolios.py` (205 L), `scheduled_p1_research.py`, `scheduled_model_review.py`, `observation_process.py`, `observation_watchdog.py`, `live_observation_cycle.py` | launchd jobs | **B** 5 of 8 agents |
| 13 | Ops & audit | `operationalhealth.py`, `operational_metrics.py`, `operational_recovery.py`, `alertengine.py` (1,441 L), `audittrail.py`, `structuredlogging.py`, `secretredaction.py`, `restartrecovery.py`, `paper_backup.py`, `managed_disaster_recovery.py`, `writer_fencing.py` | Health, alerting, backup, recovery | U |
| 14 | Research harness | `regression_suite.py` (5,689 L), `final_regression.py` (3,307 L), `quantitative_regression.py`, `e2e_proof_runner.py` (3,302 L), `step7/8/9_*.py`, `evaluate_*.py`, `benchmark_*.py`, `completion_*.py`, `release_acceptance.py`, `local_v1_check.py` | Offline validation evidence | U |
| 15 | Frontend | `pilot/sovereign.html` (27 L) + `sovereign.js` (381 L), `decision-workspace.js` (1,404 L), `weekly.js` (825 L), `home.js` (737 L), `publication-studio.js` (147 L), `sovereign-services.js` (172 L), `login.html/js`; `dashboard/investor.js` (436 L) | Authenticated research UI | U |
| 16 | Machine learning | `LogisticRegression` in `fourregimestrategies.py`, `macro_alpha.py`, `live_strategy_training.py`; `GaussianNB` in `macro_challenger_review.py`; `portfolio_recession_model.py`; `daily_alpha_training.py` | Small statistical models only | U |
| 17 | Reinforcement learning | none | — | **N** |

## 3. Entry points and how the application is actually launched

There is exactly **one** long-running application process and it is `pilot_server.py`.

| Entry point | Invocation | Verified |
|---|---|---|
| HTTP application | `python pilot_server.py --snapshot var/pilot-input/launch.json --bind 0.0.0.0 --benchmark var/pilot-input/benchmark.json` (image `CMD`, `Dockerfile.pilot:67`) | **V** (file) / **B** (no listener at audit time) |
| Container health | `HEALTHCHECK ... /healthz` every 30 s (`Dockerfile.pilot:65`) | **V** |
| Daily pipeline | `python pilot_pipeline.py` (compose `validation` service entrypoint) | **V** |
| Daily refresh job | launchd `com.regime.pilot-daily-refresh` → `pilot_daily.py` | **B** (exit `1`, last tick `15:57:55Z`) |
| Weekly portfolios | launchd `com.regime.weekly-portfolios` → `scheduled_weekly_portfolios.py` | **B** (exit `78`) |
| Observation scheduler | `local_observation_scheduler.py` via `com.regime.live-observations` | **B** (exit `78`) |
| Account administration | `python pilot_admin.py --database var/pilot/auth.sqlite3 {add-user,revoke-user,reset-password,list-users,init-paper-history,backup}` | **V** (`pilot_admin.py:51-92`) |
| Research scripts | `step7_production_test.py`, `step8_historical_data_test.py`, `step9_historical_backtest.py`, `e2e_proof_runner.py`, `regression_suite.py`, `final_regression.py` | U (not invoked in this audit) |

`pilot_server.py` is **not** a framework application: it is a `ThreadingHTTPServer`
(`pilot_server.py:13`) with a hand-written `BaseHTTPRequestHandler`. Every route is an
`if self.path == ...` branch inside `do_GET`/`do_POST`. There are **no** `/api/*` groups,
no router table, no OpenAPI schema, and no versioned API surface.

Route inventory (counted from `pilot_server.py`):

| Method | Routes | Notes |
|---|---|---|
| `GET` unauthenticated | `/healthz`, `/favicon.ico`, `/login`, `/password` | `:732-740` |
| `GET` authenticated | `/classic`, `/api/session`, `/api/ui-revision`, `/api/reference-close`, `/api/news`, `/api/resilience-outlook`, `/api/paper-history`, `/api/review`, `/api/workspace`, `/api/uganda-fx`, `/api/reporting`, `/api/observations`, `/api/publications`, `/api/benchmark`, `/api/forecast-calibration`, `/api/instrument-capabilities`, `/api/macro-alpha`, `/api/macro-monitor`, `/api/dashboard`, `/readyz` | `:751-935` — **19** |
| `POST` | `/api/login`, `/api/logout`, `/api/password`, `/api/publications`, `/api/funding`, `/api/uganda-fx`, `/api/resilience-review`, `/api/review`, `/api/reallocate`, `/api/scenario-pdf` | `:955-1100` — **10** |

Total **31** routes. The server logs on start: `"Invited research pilot listening; no trading
or public recommendation routes"` (`:1187`).

## 4. Storage, databases and persistent state

There is no PostgreSQL or other RDBMS. All persistence is **SQLite or JSON files under `var/`**.

| Store | Path (default) | Engine | Notes |
|---|---|---|---|
| Authentication | `var/pilot/auth.sqlite3` | SQLite | tables `users`, `sessions`, `failures`, `audit`; `PRAGMA synchronous=FULL`; chmod `0600`; `pilot_auth.py:35-51` |
| Paper ledger | `var/pilot/paper-history/ledger.sqlite3` | SQLite | per-actor account binding, `writer_fencing.initialize` |
| Managed accounts | `ManagedPaperStore` | SQLite | tenant/account scope, `managed_accounts.py` |
| Self-audit | `var/investment-redesign/v1-checkpoint/restart/database.jsonl` | JSONL | V1 evidence |
| Snapshots | `var/pilot-daily/snapshots/` (65 entries) | directory | retained daily revisions |
| Publications | `var/sovereign-scheduled/`, `var/pilot/publications/<digest(user_id)>/<sha256>/` | content-addressed JSON+PDF | `publication_service.py:34-55` |
| Pipeline state | `var/pilot-pipeline/heartbeat.json`, `var/pilot-daily/heartbeat.json`, `pipeline.lock`, `publish.lock` | JSON + lockfiles | rewritten each tick |
| Releases | `var/deployment/20261114/local.env` etc. | env files | image identity pins |

`var/` is git-ignored; the README states a clone contains no passwords, snapshots, auth
databases or trained artefacts (verified: `git status` shows no `var/` entries).

## 5. External dependencies, integrations and services

| Dependency | Where imported | Type | Auth | Licence / terms risk |
|---|---|---|---|---|
| `yfinance` | `marketdataloader.py:91` | Equity/ETF/FX price history | none | **High** — client for an undocumented Yahoo endpoint; Yahoo terms prohibit redistribution and commercial use |
| `fredapi` | `paperdata.py:16` | US macro series (CPI, unemployment, yields, INDPRO) | `FRED_API_KEY` | Medium — FRED permits reuse with attribution; redistribution of *computed* products needs care |
| `pandas_market_calendars` | `global_market_panel.py:10` | Exchange calendars | none | Low |
| `pandas`, `numpy` | throughout | Computation | — | Low |
| `scikit-learn` | covariance + logistic models | `LedoitWolf`, `LogisticRegression`, `GaussianNB` | — | Low |
| `reportlab` | `publication_design.py:11`, `investor_pdf.py`, `tagged_pdf.py`, `macro_lab_pdf.py` | PDF generation | — | Low (BSD) |
| `urllib.request` | `investor_macro_feed.py:15`, `market_news.py`, `pilot_verify.py`, `publication_batch.py` | Macro feed / news / self-verification | none | Unspecified upstream |
| IBKR (`ibkr_paper_probe.py`, `ibkr_paper_orders.py`) | standalone scripts | Paper brokerage probe | broker credentials | **Not connected**; no credential file present |
| Playwright (browser acceptance) | `pilot_browser_test.py`, `sovereign_ui_verification.py` | UI verification | — | Low |
| Docker / Colima | `deploy/pilot/local-vm.sh` | Local VM runtime | — | Low |

No outbound call was made during this audit. No credential file was read or printed.

## 6. Test suites and how they are run

| Suite | Files | How invoked | Notes |
|---|---:|---|---|
| Unit/integration pytest | 181 files | `./.venv/bin/python -m pytest -q` | `pytest.ini` excludes `var output archive .venv`; executed in this audit (see 14) |
| Lint | — | `python -m ruff check .` | **171 findings**, see 14 |
| Whitespace | — | `git diff --check` | part of the documented pre-commit checklist |
| Browser acceptance | `pilot_browser_test.py` | Playwright Chromium/WebKit/Firefox | Firefox historically `BLOCKED_PROFILE_CREATION`, later `MATCHED_BROWSER_RUNS` in `V1_PROGRESS.json` |
| End-to-end proof | `e2e_proof_runner.py`, `generate_e2e_proof_matrix.py` | script | produces `E2E_PROOF_MATRIX.{md,json,csv}` |
| Quantitative regression | `quantitative_regression.py`, `regression_suite.py`, `final_regression.py` | script | 5,689 + 3,307 + 1,799 lines of assertions |
| Release acceptance | `release_acceptance.py`, `test_release_acceptance.py` | pytest | |
| Local V1 check | `local_v1_check.py` | script | produces `var/investment-redesign/v1-checkpoint` |

There is **no CI**: `.github/` does not exist (verified: `ls -a .github` returned nothing).
Every gate is manual or launchd-driven.

## 7. Uncommitted work at audit time

`git status --porcelain` — 10 modified, 18 untracked. Diffstat: `184 insertions(+), 16 deletions(-)`.

| File | Change | Interpretation |
|---|---|---|
| `.dockerignore` | +1 line allowing font licence files into the image | publication font packaging |
| `Dockerfile.pilot` | +3 lines: install `requirements-ops.hashed.lock`; copy Publication Studio fonts | new runtime dependency for publishing |
| `pilot/sovereign-services.js` | 1 line | UI wiring |
| `pilot/sovereign.css` | +22 | Publication Studio styling |
| `pilot/sovereign.js` | +33 | Publication Studio view |
| `pilot_pipeline.py` | +20 | new `sovereign_publications` stage |
| `pilot_release.py` | +8 | stage fonts + ops lock into the release |
| `pilot_server.py` | +47 | publication endpoints/permissions |
| `test_pilot.py`, `test_sovereign.py` | +35 / +29 | tests for the above |
| `publication_*.py`, `sovereign_publications.py`, `test_publication_extensions.py`, `test_sovereign_publications.py` | **untracked** | the entire Publication Studio feature is **not committed** |
| `docs/publications/` | untracked | prior inspection/operations documents |
| `design_reference/publications/` | untracked | fonts + design reference |
| `conftest.py` | untracked | **pytest session configuration not in Git** — a clean clone cannot run the suite identically |
| `*.pdf` (2 files at root) | untracked | investor PDFs containing research output |

**Finding (inventory-level):** the working tree carries an entire uncommitted feature plus the
uncommitted `conftest.py`. Any reproduction from `HEAD` would not include the Publication
Studio and would run pytest without the shared fixtures. This is a release-integrity
blocker for a reproducible build (see 16, `PR-006`).

## 8. Orphans, duplication and dead code

| Observation | Evidence | Assessment |
|---|---|---|
| Two frontends coexist | `pilot/` (Sovereign) and `dashboard/` (investor v1/v2) both served (`/classic`) | Intentional dual surface; `dashboard/` is legacy but reachable |
| Two release gates | `pilot_release.py`, `paper_release.py`, `managed_release.py`, `productrelease.py` | Overlapping responsibilities; `productrelease.py` / `product*.py` appear unused by the pilot path |
| Multiple investor PDF builders | `investor_pdf.py`, `macro_lab_pdf.py`, `publication_design.py`, `monthlydelivery.py` | 4 parallel PDF stacks; only `publication_design.py` implements Sovereign Hybrid |
| Legacy phase scripts | `step7_production_test.py` (1,421 L), `step8_historical_data_test.py` (2,085 L), `step9_historical_backtest.py` (3,535 L) | Historical phases retained by design; not imported by the runtime |
| `archive/` | `archive/README.md` only | Older reconstructions excluded from production boundary |
| Dead entry-point risk | `productstate.py`, `productionintegration.py` (1,767 L) reference gates not reachable from `pilot_server.py` | Implemented but **D** (disconnected from the served runtime) |
| Duplicate `test_*` families | e.g. `test_killswitch.py` + `test_killswitch_5j4.py`, `test_circuitbreaker.py` + `test_circuitbreaker_5j4.py` | Canonical plus phase-tagged variants; README claims obsolete copies were removed |

## 9. Deployment configuration inventory

| Artefact | Purpose | Evidence |
|---|---|---|
| `Dockerfile.pilot` | Multi-stage: `python:3.12-slim-trixie` build → Chainguard Wolfi base (`cgr.dev/chainguard/wolfi-base@sha256:2784fca8…`, glibc 2.44) → `scratch`; SQLite 3.54.1 and OpenSSL built from source; the C library and ten companions are supplied by the base and no longer copied out of the build image (updated 2026-12-30 — `LOCAL_EXECUTION_2026-12-30.md` §W1) | **V** |
| `compose.pilot.yaml` | `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges`, `pids_limit: 128`, `mem_limit: 2g`, `cpus: 2`, `tmpfs /tmp 256m`, Caddy TLS front | **V** |
| `compose.paper.yaml`, `compose.strategy.yaml`, `compose.economic-shadow.yaml` | Additional job topologies | U |
| `deploy/pilot/local-vm.sh` | Colima VM lifecycle and `status` | **V** file / **B** VM stopped |
| `deploy/pilot/Caddyfile` | Reverse proxy + TLS | **V** |
| `deploy/pilot/image-acceptance.py` | Image acceptance gate | U |
| `deploy/systemd/*.service` / `*.timer` | Linux equivalents: `economic-shadow`, `monthly-report`, `paper-worker`, `strategy-validation`, `strategy-watchdog` | **V** (10 unit files) |
| `deploy/com.regime.*.plist` (5) + `deploy/pilot/com.regime.*.plist` (3) | launchd job templates | **V**; installed copies in `~/Library/LaunchAgents` use the **system** Python 3.14 |
| `deploy/render_launch_agent.py` | Renders a plist for review without installing | **V** |
| `requirements-{dev,paper,ops,browser}.lock` + `.hashed.lock` | Hash-pinned lock sets (4 sets, 8 files) | **V** |
| `ruff.toml`, `pytest.ini` | Tool configuration | **V** |

Runtime environment mismatch (verified): `README.md:30` requires **Python 3.12** for the release
environment; the local `.venv` is **Python 3.14.3** (`python -V`), `V1_PROGRESS.json` records
tests under both `3.14.3` and `3.12.16`, and the installed launch agents invoke
`/Library/Frameworks/Python.framework/Versions/3.14/bin/python3`. The container is 3.12. So
three different interpreters are in play. See 19 and `PR-011`.

## 10. Documentation inventory

| Location | Contents | Currency |
|---|---|---|
| Root (`*.md`, ~120 files) | Phase histories, acceptance guides, audits (`INSTITUTIONAL_FEATURE_AND_UX_AUDIT_20261119.md`, `ROADMAP_TO_DEPLOYMENT.md`, `SYSTEM_INVENTORY_AND_DEPLOYMENT_READINESS.md`, `OPERATIONAL_RUNBOOK.md`, …) | Mixed; README warns older counts are not current approvals |
| `docs/release_v1/` | Version 1.0 contract: `V1_REQUIREMENTS.csv` (33 requirements), `V1_PROGRESS.json`, `V1_ARCHITECTURE.md`, `V1_KNOWN_LIMITATIONS.md`, journey evidence CSVs; `wolfi_candidate/` holds the 2026-12-30 candidate's Trivy scan, SBOM, gate verdict, image probe and README | Current (class C, `verified_sections: 0`) |
| `docs/publications/` | `INSPECTION.md`, `OPERATIONS.md`, `PROGRESS.md`, `VALIDATION.md`, `LIVE_READINESS_RECOMMENDATIONS.md` (273 L), `PRESERVATION.csv` | Written 2026-12-30, untracked |
| `docs/completion/` | 22 final reports (investment mathematics, risk & stress, ML/RL validation, operating manual, known limitations) | Historical completion cycle |
| `docs/frontend-v2/` | 30 design/UX/performance/security documents and JSON manifests | Historical redesign |
| `docs/investment_redesign/` | Global implementation plan, institutional controls, traceability CSVs | Historical |
| `docs/adoption/`, `docs/ui/`, `docs/lifecycle/` | Adoption guides, UI references, champion/challenger report | Historical |
| `docs/production_readiness/` | **This audit** | New (2026-12-30) |

Per the mandate, this audit is written into a new directory so that existing historical audit
documentation is preserved untouched.

## 11. Declared (not asserted by this audit) platform scope

From `docs/release_v1/V1_REQUIREMENTS.csv` and `README.md`:

- **Declared scope:** research and paper-investment platform, invitation-only, local
  single-operator deployment. Order execution, broker connectivity and automatic strategy
  promotion are *disabled by construction*.
- **Declared exclusions:** no public publication, no capital movement, no live trading, no
  paid resources.
- **Declared classification:** `V1_PROGRESS.json` → `"classification": "C"`,
  `"verified_sections": 0` of 33, `"current": "Three-engine Linux candidate passed functional
  checks. Security gate failed. No deployment."`

Nothing in this audit contradicts the declared scope; several findings sharpen it.

---

*End of 01. All figures in this document were produced by commands run during this audit;
none are copied from project documentation except where explicitly attributed (`V1_PROGRESS.json`).*




