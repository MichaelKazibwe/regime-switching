# 07 — Data Infrastructure and Reliability Audit

Evidence: `marketdataloader.py`, `paperdata.py`, `global_market_panel.py`, `macrovintage.py`,
`market_quality.py`, `validators.py`, `researchdatastore.py`, `point_in_time_universe.py`,
`var/pilot-pipeline/heartbeat.json`, `var/pilot-daily/heartbeat.json` (read 2026-12-30),
`research/source_inventory.json`.

---

## 1. Sources, in fact

| Source | Provider | Data | Auth | Licence exposure |
|---|---|---|---|---|
| Equities / ETFs / FX proxies | **Yahoo Finance via `yfinance`** (`marketdataloader.py:91`) | Adjusted daily closes, 32 eligible symbols | none | **High** — unofficial endpoint; terms prohibit redistribution/commercial use |
| US macro | **FRED via `fredapi`** (`paperdata.py:16`) | CPI, unemployment, Treasury yields, industrial production | `FRED_API_KEY` | Medium — attribution required; derived-product redistribution to check |
| Exchange calendars | `pandas_market_calendars` (`global_market_panel.py:10`) | Session calendars | none | Low |
| Secondary macro feed | `investor_macro_feed.py:15` `urllib.request.urlopen` | World Bank-style series | none | Low/unspecified |
| News | `market_news.py` | Headlines | none | Unspecified — check before external display |
| IBKR | `ibkr_paper_probe.py`, `ibkr_paper_orders.py` | Paper account | broker credentials | **Not connected** |

**D-01 (P0 for any commercial launch) — data rights are unresolved.** Nothing in the repository
establishes a licence permitting redistribution of Yahoo-sourced prices or derived analytics to
paying third parties: no vendor agreement, no attribution file, no substitution path. This is an
automatic blocker for paid or public distribution, independent of software quality.

**D-02 (P1) — single provider, no failover.** No backup price provider exists. The consequence is
visible in state: at `16:15:00Z` on 2026-12-30 the heartbeat reads `status: WAITING`,
`waiting_stages: ["collection"]`, `stage: RESOURCE_CHECK`, `status: WAITING_FOR_RESOURCES`,
`expected_session: 2026-12-29`. The system fails **closed** (correct) but has been failing closed
since 2026-12-22 with no alternative route.

## 2. Data quality controls

| Control | Implementation | Verified |
|---|---|---|
| Schema validation | `validators.py:11 class DataValidator` | code |
| Gap/outlier review | `market_quality.py:11 read_capture`, `:35 review(current, previous, secondary)` | code |
| Content-addressed provenance | `researchdatastore.py:29 ResearchDataStore`, SHA-256 manifests | code |
| Point-in-time vintages | `macrovintage.py`; `point_in_time_universe.py` requires a 64-hex `source_sha256` per event | code |
| Pre-inception exclusion | `excluded_insufficient_history` in the published artefact (0 in the 2026-12-24 run) | **V** |
| Missing-data transparency | `limitations` and `macro_available` flags in the published artefact | **V** |
| Stale-data handling | `/readyz` 503 when stale; `stale` propagated into the publication snapshot | **V** code |
| Snapshot retention | `var/pilot-daily/snapshots/` — 65 retained revisions | **V** |
| Recovery after failure | `pilot_recovery.py` (232 L), `observation_recovery.py`, `managed_disaster_recovery.py` | code |
| Data quality view | `/api/observations`, `macro_monitor.py`, `investor_macro_feed.py` | code |

## 3. Observed failure state (verified 2026-12-30)

| Signal | Value | Interpretation |
|---|---|---|
| `var/pilot-pipeline/heartbeat.json` | `status: WAITING`, `stage: collection`, `expected_session: 2026-12-29`, finished `16:15:00Z` | Scheduler alive and ticking; collection cannot obtain resources |
| `var/pilot-daily/heartbeat.json` | `status: FAILED`, `error_type: CalledProcessError`, `checked_at: 15:41:09Z`, `retained_revision: 882d7dab…` | Daily publish raised; a prior revision is retained — fail-closed retention works |
| `var/weekly-portfolios/latest.json` | `status: COMPLETED_REVIEW_ONLY`, `market_session: 2026-12-24`, finished `12:51:17Z` | Weekly worker completes; review-gated by design |
| `var/pilot-daily/published/` | 3 content-addressed revisions | No fresh revision since the failure began |

The weekly path is healthy; the **daily** path is broken, and it fails closed rather than
publishing stale data — the correct failure mode, and one that must be preserved.

## 4. Hardcoded paths and developer-machine coupling

| Coupling | Evidence |
|---|---|
| Repository-relative root | `pilot_pipeline.run(root=Path.cwd())` |
| Absolute path inside published state | `var/weekly-portfolios/latest.json` stores `"directory":"/Users/michaelkazibwe/Documents/regime switching/var/weekly-portfolios/runs/…"` |
| launchd interpreter | installed plists invoke `/Library/Frameworks/Python.framework/Versions/3.14/bin/python3` |
| Log location | `~/Library/Logs/RegimePilot/pipeline.{stdout,stderr}.log` |
| Container paths | `/app/var/...` |

**D-03 (P1):** the absolute local path stored in `latest.json` means the state directory cannot be
relocated — or mounted at `/app/var` inside the image — without rewriting published records.
This is a portability defect that blocks the Linux/container deployment path.

## 5. Reliability design assessment

**Strengths:** content-addressed artefacts; hash verification on read; fail-closed readiness;
retained last-good revision; explicit stale flags that travel with the data; operator-visible
heartbeat.

**Weaknesses:** a single unofficial price provider; no retry/circuit breaker on the provider call;
no off-host replication of `var/`; daily collection unable to obtain resources for over a week
with no alert; licensing unresolved.

## 6. Verdict

Data infrastructure is **well engineered for provenance and staleness, and fragile in supply**.
It cannot be described as reliable while a single unofficial vendor is the only source and the
daily collection stage has been failing for eight days unnoticed. `D-01` (rights) and `D-02`
(single provider) are the gating items.

