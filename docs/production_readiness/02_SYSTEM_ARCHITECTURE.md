# 02 — System Architecture

Revision `0bc55415` · 2026-12-30 · Evidence: file reads, import grep, `Dockerfile.pilot`,
`compose.pilot.yaml`, `docs/release_v1/V1_ARCHITECTURE.md`

---

## 1. Deployed topology (what actually runs)

```
                 ┌──────────────────────── operator Mac (macOS, CET) ──────────────────────┐
  launchd jobs   │  com.regime.pilot-daily-refresh   → pilot_daily.py              exit 1  │
  (8 installed)  │  com.regime.weekly-portfolios     → scheduled_weekly_portfolios.py  78  │
                 │  com.regime.live-observations     → local_observation_scheduler.py 78  │
                 │  com.regime.p1-research           → scheduled_p1_research.py       78  │
                 │  com.regime.daily-alpha-training  → daily_alpha_training.py        78  │
                 │  com.regime.live-p1-monitor       → live_p1_service.py             78  │
                 │  com.regime.observation-watchdog  → observation_watchdog.py          0  │
                 │  com.regime.investor-dashboard    → not loaded                          │
                 │                                                                         │
                 │  ┌── Colima VM: regime-pilot ──────────────────────────────────────┐  │
                 │  │  Caddy (TLS, :80/:443) → pilot_server.py:8780 (read-only rootfs)│  │
                 │  │  volumes: ./runtime:/app/var (ro), ./runtime/pilot (rw), tmpfs  │  │
                 │  │  jobs profile: pilot_pipeline.py (validation)                   │  │
                 │  └─────────────────────────────────────────────────────────────────┘  │
                 └───────────────────────────────────────────────────────────────────────┘
                                    │ outbound only, at pipeline time
                                    ▼
                 yfinance (Yahoo)   FRED (fredapi key)   World Bank / news feeds
```

**At the moment of this audit the VM is stopped** (`colima is not running`), `docker ps` fails,
no listener exists on 8780/8781/8782/8501, and 5 of 8 launch agents exited `78`
(`launchctl list`). The picture below is therefore the *designed* runtime, verified by
reading the code, not an observed running system.

## 2. Logical data flow (verified from imports and pipeline stages)

```mermaid
flowchart TD
  A[Market captures<br/>marketdataloader.py / global_market_panel.py] --> B[Point-in-time macro vintages<br/>macrovintage.py + FRED]
  B --> C[Regime classification<br/>macroregime.py / macro_alpha.py]
  A --> D[Covariance<br/>covarianceengine.py Ledoit-Wolf]
  C --> E[Expected returns<br/>expectedreturnforecaster.py + calibrator]
  D --> F[Portfolio optimisation<br/>portfoliooptimizer.py 4,137 L]
  E --> F
  F --> G[Risk governor + constraints<br/>riskgovernor.py, constraints.py]
  G --> H[Rebalance + costs<br/>rebalanceengine.py, transactioncostmodel.py]
  H --> I[Weekly portfolios<br/>weekly_portfolios.py → published JSON + PDF]
  A --> J[Daily snapshot<br/>pilot_daily.py → var/pilot-daily/published]
  I --> K[Publication Studio<br/>sovereign_publications.py → publication_design.py]
  J --> K
  K --> L[Authenticated server<br/>pilot_server.py]
  J --> L
  L --> M[Sovereign UI<br/>pilot/sovereign.html + js]
  L --> N[Legacy investor UI<br/>dashboard/]
  M --> O[Funding/review actions<br/>/api/funding → pilot_funding.py → ledger]
  F --> P[Paper execution path<br/>oms.py → pretraderiskgate.py → productionexecutiongate.py]
  P -. execution_enabled=False .-> Q[[Broker — not connected]]
```

Text rendering of the same chain, raw inputs to delivered artefacts:

1. **Ingest** — `marketdataloader.py` pulls adjusted daily closes through `yfinance` for the
   global registry; `paperdata.py` pulls FRED series through `fredapi`; `global_market_panel.py`
   aligns them to exchange calendars from `pandas_market_calendars`.
2. **Vintage & validate** — `macrovintage.py` pins macro observations to publication dates;
   `validators.py` / `market_quality.py` enforce schema and gap rules; `researchdatastore.py`
   writes content-addressed snapshots (SHA-256 + manifest).
3. **Classify regime** — `macroregime.py` and `macro_alpha.py` produce four-quadrant
   probabilities (standardised logistic model on macro + market features).
4. **Estimate inputs** — `expectedreturnforecaster.py` / `expectedreturncalibrator.py` for
   expected returns; `covarianceengine.py` (Ledoit-Wolf shrinkage) and `regimecovariance.py`.
5. **Construct** — `portfoliooptimizer.py` composes risk budgets, an optional
   `blacklitterman.py` tilt, constraint application, volatility targeting and ATR sizing, all
   under `riskgovernor.py`.
6. **Cost and rebalance** — `rebalanceengine.py` with `transactioncostmodel.py`.
7. **Publish inputs** — `weekly_portfolios.py` writes dated portfolio JSON + archived PDF;
   `pilot_daily.py` writes the daily snapshot with a revision identifier.
8. **Serve** — `pilot_server.py` reads those published artefacts, verifies hashes
   (`pilot.verified_weekly`, daily revision verification) and serves 31 routes behind scrypt auth.
9. **Interact** — the Sovereign UI renders views (`home`, `markets`, `regime`, `alloc`,
   `scenario`, `perf`, `workspace`) and posts funding/review/publication requests.
10. **Execute** — a full OMS path exists (`oms.py` → `pretraderiskgate.py` →
    `productionexecutiongate.py` → `authorizedorder.py` → broker adapters) but every entry
    reports `execution_enabled=False` and no broker is configured.

## 3. Service boundaries (as implemented)

| Boundary | Implemented as | Enforcement |
|---|---|---|
| Presentation | static files under `pilot/`, `dashboard/` served by the same process | strict CSP `default-src 'none'; script-src 'sha256-…'` (`pilot/sovereign.html:3`) |
| Application | `pilot_server.py`, one process, `ThreadingHTTPServer` | `allowed_origin()`, per-peer throttle, session + CSRF |
| Domain | ~200 top-level modules imported directly | **no package boundary** |
| Persistence | SQLite + JSON under `var/` | symlink rejection, `0600`, `synchronous=FULL` |
| Scheduling | launchd / systemd / compose `jobs` profile | lockfiles (`pipeline.lock`, `publish.lock`) |
| Release | `pilot_release.py` staging + `image-acceptance.py` + Trivy evidence | source-hash manifests; `--allow-dirty` needed for a dirty tree |

The absence of a package boundary is the largest architectural weakness: there is no import
direction to enforce, so "which modules are runtime-reachable?" cannot be answered by static
tooling — only by hand.

## 4. Critical path to a served dashboard

```
Dockerfile.pilot build → image digest pinned in var/deployment/20261114/local.env
  → colima start regime-pilot
    → compose.pilot up (pilot + caddy + validation)
      → pilot_pipeline.py: macro → daily → weekly → strategy_experiment → sovereign_publications
        → daily snapshot + weekly published JSON must exist with matching hashes
          → pilot_server /readyz 200     (requires freshness AND readiness["ready"])
            → /api/dashboard 200 → UI renders
```

`/readyz` returns **503** when the snapshot is stale, `app.refresh_error` is set, or
`readiness["ready"]` is false (`pilot_server.py:935`). Readiness, not liveness, gates traffic —
correct design.

## 5. Architectural findings

| ID | Finding | Evidence | Severity |
|---|---|---|---|
| A-01 | Flat module root, no package boundaries; 362 source modules imported by bare name | `ls *.py`; `pilot_server.py` imports | Medium (maintainability) |
| A-02 | One process serves UI and API; no horizontal scale path | `ThreadingHTTPServer`; in-process `threading.Lock` per subsystem (`pilot_server.py:311-329`) | Medium — acceptable for a private pilot, blocks multi-tenant SaaS without rework |
| A-03 | In-memory caches/locks (`macro_monitor_lock`, `recession_lock`, `weekly_lock`, `experiment_lock`) mean **two server processes would diverge** | `pilot_server.py:321-329` | Medium — single-instance constraint must be documented |
| A-04 | `conftest.py` (untracked) is required by the test session | `git status` | High for reproducibility |
| A-05 | Publication Studio is uncommitted yet already wired into `pilot_server.py` and `pilot_pipeline.py` | diffstat | High for release integrity |
| A-06 | Four PDF stacks and four release-gate modules overlap | `investor_pdf.py` vs `publication_design.py`; `pilot_release.py` vs `productrelease.py` | Low |
| A-07 | Execution path is full-featured but unreachable; safety rests on many literal `execution_enabled=False` rather than one hard server gate | `grep`: 25+ literals | Low today, Medium if ever enabled |
| A-08 | No migration framework; schema via `CREATE TABLE IF NOT EXISTS` | `pilot_auth.py:35-50` | Medium — unsafe schema evolution post-launch |

