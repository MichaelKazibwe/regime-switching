# 14 — Testing and Quality Assurance Audit

Evidence: this audit's own execution of the full suite (`/tmp/audit/pytest.out`, 2026-12-30),
`pytest.ini`, `conftest.py`, the 181 `test_*.py` modules, `.github/workflows/*.yml`,
`pilot_ui_verification.py`, `sovereign_ui_verification.py`, `pilot_browser_test.py`,
`e2e_proof_runner.py`, `deploy/pilot/image-acceptance.py`, `build_ci_fixture.py`,
`docs/release_v1/V1_PROGRESS.json`, `var/investment-redesign/v1-checkpoint/V1_TEST_RESULTS.json`.

---

## 1. The suite as executed in this audit

```
$ ./.venv/bin/python -m pytest -q
1765 passed in 296.20s (0:04:56)
EXIT=0
```

After the runtime base change of 2026-12-30 the whole suite was re-run: **1780 passed in 300.14s,
EXIT=0** (`docs/production_readiness/LOCAL_EXECUTION_2026-12-30.md` §W1).

| Property | Value |
|---|---|
| Tests passed | **1,765** |
| Failures / errors | **0** |
| Skipped / xfail | **0** — nothing is silently disabled |
| Warnings | **0 lines** matched "warning" in the output |
| Wall time | 296.20 s ≈ 4 m 56 s |
| Interpreter | `.venv` Python **3.14.3** on macOS arm64 |
| Collection scope | `norecursedirs = .git .venv venv var output archive pre_rewrite_backup_* __pycache__ .pytest_cache .ruff_cache` (`pytest.ini`) — no `addopts`, no marker filters, no exclusions |

A zero-skip, zero-warning, zero-failure full run of 1,765 tests is strong evidence. It is also
reproducible in CI, which runs the same command on Python 3.12 with hashed-locked dependencies and
publishes `junitxml`.

**T-01 (P2) — the local interpreter differs from CI and from the shipped runtime.** Local runs use
Python **3.14.3**; CI uses 3.12; the container uses 3.12 (`python:3.12-slim-trixie`). The suite
passes in at least two of the three. A green local run therefore does not, by itself, certify the
image.

## 2. Historical test-count trajectory (recorded evidence)

| Source | Result |
|---|---|
| `implementation-status.json` baseline | 1,574 |
| `V1_TEST_RESULTS.json` | 1,649 passed in 139.01 s |
| `V1_TEST_RESULTS.json` accounting suite | 1,653 passed in 142.07 s |
| `V1_RESTART_RESULTS.json` full suite | 1,659 passed in 120.21 s |
| `V1_PROGRESS.json` qualification | 1,660 passed in 137.21 s |
| `V1_PROGRESS.json` `final_regression` (Linux candidate image `82ede712…`) | **1,676 passed in 129.35 s** |
| **This audit, 2026-12-30** | **1,765 passed in 296.20 s** |

The count grew monotonically with features. The jump from 1,676 (Linux candidate, 2026-12-2x) to
1,765 (+89) corresponds to the uncommitted Publication Studio tests. **Implication for Pub-02:
the newest 89 tests exist only in the working tree.**

## 3. QA layers above unit tests

| Layer | Tool | What it verifies |
|---|---|---|
| Financial regression | `final_regression.py`, `test_*accounting*` | Balance-sheet and P&L identities |
| Cross-engine browser acceptance | `pilot_browser_test.py`, `image-acceptance.py` | Chromium + WebKit + Firefox against the **exact application image**; digest of each engine's run recorded and compared (`MATCHED_BROWSER_RUNS`, identical SHA-256 per engine in `V1_PROGRESS.json:210-219`) |
| UI geometry | `pilot_ui_verification.py` | 6 viewports (1920→390 px), 200 % zoom, no overflow |
| End-to-end proof matrix | `e2e_proof_runner.py` → `E2E_PROOF_MATRIX.{md,json,csv}` | Route-by-route claim evidence |
| Synthetic fixtures | `build_ci_fixture.py`, `ui-fixture-2812*` | Tests run against synthetic data — **no real market or account data in the QA path** |
| Image identity | `verify_image_scan.py`, `paper_release.verify()`, `product_smoke.py` | The tested image is the shipped image |
| Replay determinism | `test_product_api_replay.py`, `product_smoke.py` | Byte-level replay of recommendation output |
| Restart durability | `restartrecovery.py`, `V1_RESTART_RESULTS.json` | Restart mid-run leaves a recoverable state |

## 4. Gaps

**T-02 (P2) — coverage is measured for five modules only, with no threshold.** CI runs
`coverage run --branch --source=global_market_panel,macro_alpha,pilot_readiness,
portfolio_exposures,review_workflow` and reports, but no `--fail-under` exists anywhere in the
repository (`grep fail-under` returns nothing). Coverage can therefore fall with no gate firing,
and the 357 other source modules have no coverage measurement at all.

**T-03 (P2) — no performance or load regression test.** The single p95 measurement (24 requests)
is a one-off; nothing fails if latency degrades. See API-05.

**T-04 (P2) — one test module is a named patch of another.**
`test_alertengine_corrected_fixed.py` (19,342 bytes) coexists with the alert engine tests it
corrects. A file named "corrected_fixed" indicates a regression was fixed by replacing the test
rather than repairing the assertion. It passes; the provenance of the divergence is undocumented.

**T-05 (P2) — `conftest.py` is untracked (A-04).** The suite in this audit passed only because
`conftest.py` exists in the working tree. It is not in git; neither are the publication tests that
depend on it.

**T-06 (P3) — no mutation testing, no property-based testing, no fuzzing of the HTTP surface.**
A hand-written HTTP server with 31 routes and exact-key payload validation would benefit from
property tests. None exist.

## 5. Verdict

**Testing is the strongest dimension of the platform.** 1,765 passing tests with no skips and no
warnings, three-engine browser acceptance against the exact shipped image, synthetic fixtures
only, replay determinism, restart durability evidence, a proof matrix, and a security gate in the
same pipeline. The gaps — coverage thresholds, performance regression, the two-test provenance
question, and the untracked fixture file — are hygiene, not weakness in the design.
