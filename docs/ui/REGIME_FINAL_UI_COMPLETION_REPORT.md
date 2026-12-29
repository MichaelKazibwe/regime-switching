# REGIME dashboard handover

Local research preview at [http://localhost:8501](http://localhost:8501). The redesign is present in the working tree. No public deployment, brokerage connection, data refresh override, change to a portfolio, or change to approved financial models was made.

## Source and design

| File | Change |
|---|---|
| dashboard/investor.css | Semantic light and dark colours, typography, controls, tables, financial and print styles |
| dashboard/investor.html | Allocated-first controls and full universe switch |
| dashboard/investor.js | Theme-aware canvases, allocation ordering, accessible sorting and theme handling |
| pilot/bootstrap.js | Load theme preference before authenticated data rendering |
| pilot/home.js | Line icons, rail, home navigation, dated regime label and keyboard-accessible historical comparator with CSV |
| pilot/decision-workspace.html | Executive ordering, calendar disclosure, review queue, currency utility and risk presentation |
| pilot/decision-workspace.css | Responsive metric grids, mobile navigation and density |
| pilot/decision-workspace.js | Proposal and shock summaries, financial signs, UTC labels, expandable evidence identifiers |
| pilot/login.html and pilot/login.js | Light and dark sign-in presentation using the same browser preference |
| pilot_ui_verification.py and test_pilot_ui_verification.py | Repeatable browser and independent export checks with deterministic tests |
| pilot_browser_test.py | Additional assertions for the new default, lazy research loading and holdings filter |

The navy sidebar, indigo analytical series, teal controls and silver references use Inter and IBM Plex Mono with system fallbacks. See REGIME_COLOUR_PALETTE.md and REGIME_DESIGN_SYSTEM.md for the tokens and REGIME_COMPONENT_GUIDELINES.md for calculation conventions.

## Verification

The 99-test baseline passed. The expanded serial suite passed 121 tests with zero failures. Two additional export verification tests passed separately, giving 123 passing tests across the two runs. The 14 views were navigated in both themes on Chromium, WebKit and Firefox. All 84 combinations loaded. All four workflow probes passed in every browser. They covered comparison and drawdown CSV, currency conversion and JSON, holdings filters and allocation CSV, portfolio selectors, audience and rail controls. The served digest matched the source in each browser. The dark default and saved light preference were verified. The masked evidence stays in artifacts/ui-redesign, including 56 before and after viewport captures, one comparison detail and 11 responsive captures.

The baseline and final browser captures used the same archived research snapshot. Daily model readouts and the proposal evidence text reconciled by SHA-256 across the three engines. A follow-up Chromium run reconciled both series for all 276 exported return dates and 44 drawdown dates using independent arithmetic at an absolute tolerance of 1e-12. No missing observations were replaced. The historical comparison is a separate reference. It is not a funded account. The checks do not constitute an independent validation of every financial model.

One Chromium timing sample moved from 1,869 to 1,576 ms. Shell size increased from 389,101 to 417,511 bytes. See REGIME_PERFORMANCE_COMPARISON.md for caveats. The scoped contrast screen found zero remaining flagged pairs. REGIME_ACCESSIBILITY_REPORT.md describes the exclusions. WCAG 2.2 AA certification is not claimed.

## Outstanding limitations

- The private preview retains the 22 December daily snapshot and 18 December weekly research. The later observation job rejected stale or missing latest core-instrument input and exhausted its retry budget. Freshly calculated scenarios require a new verified snapshot.
- The separate disposable-user acceptance run stopped at the stale-market guard during the scenario retry. The saved plan PDF, weekly PDF and benchmark downloads were reached. Scenario PDF, final viewer and isolation steps after the interruption cannot be counted from that run.
- The isolated synthetic training checkpoint was saved. The project resource guard subsequently stopped the fixture during the weekly build. This is separate from the 121 passing regressions.
- Browser automation verified the authenticated preview. The interactive browser host was unavailable during the handover attempt.
- No production readiness determination, general publication or independent authorization is implied. Sealed reports and archived dashboard templates remain unchanged.

## Restart the matched local preview

Run only when the current preview has stopped. If port 8501 is already occupied, use the existing preview and confirm its identity. Do not start a second listener. This command uses local paths on the current Mac and keeps the existing state and signed-in user store.

```sh
cd "$HOME/Documents/regime switching" || exit 1
base="$PWD"
snap="$base/var/pilot-daily/snapshots/547a2c7e7c0733e20998f6a9968baa4ef31558d75bfb48b418bcdbe3d2541d96"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export PILOT_WEEKLY_ROOT="$base/var/development-preview/weekly"
cd "$base/var/development-preview/verified-runtime-d16d20f" || exit 1
"$base/.venv/bin/python" pilot_server.py --snapshot "$snap/launch.json" \
  --benchmark "$snap/benchmark.json" --state "$base/var/development-preview/state" \
  --origin http://localhost:8501 --port 8501 --bind 127.0.0.1 --insecure-local --live-ui
```

## Rollback

Preserve later edits before reverting anything. From the repository root, use the following commands to create a private comparison directory without overwriting the workspace. Review the diff and apply only the inverse of the UI patch if there have been later edits.

```sh
prior=$(mktemp -d "$PWD/var/development-preview/ui-prior.XXXXXX")
tar -xf var/development-preview/ui-2faff25.tar -C "$prior"
git show 2faff25:pilot_browser_test.py > "$prior/pilot_browser_test.py"
git diff 2faff25 -- dashboard pilot pilot_browser_test.py
git apply --reverse --check var/development-preview/ui-redesign.patch
```

If the check succeeds and the diff confirms that only this redesign will be reversed, use `git apply --reverse var/development-preview/ui-redesign.patch`. Reload the local preview. Leave all accounts, evidence and snapshot directories in place. The patch can also be reapplied without --reverse after checking it.

## 28 December checkpoint

The authenticated Chromium rerun matched shell revision a319301fe024a6942cb2075c9e4ca084b9c66d0a0bd80f33a877ec797e1c522a. Its masked result is artifacts/ui-redesign/test-results/reconciliation-chromium.json. Both return series and both drawdown series reconciled independently with no failed observations. The two verifier unit tests are recorded in reconciliation.log.

The isolated training checkpoint remains under var/investment-redesign/v1-checkpoint/restart/ui-fixture-2812-b. A resumed synthetic build encountered a pre-existing generated benchmark directory. The old output was preserved under a fixture-prior timestamp. The next guarded attempt exited 75 when one-minute load reached 12.92, above the ceiling of 8. No completed synthetic acceptance receipt exists. Do not treat this synthetic checkpoint as verified financial evidence. The preview remains on its original signed research snapshot. No background retry was installed.

## 29 December market refresh

The authenticated local HTTP preview with --live-ui checks the latest usable NYSE session on overview entry, on return to a visible tab and every minute while visible. The server reuses complete adjusted reference closes for up to 15 minutes within a session and retries failures after one minute. SPY, IEF and GLD must all be present for that session. An older complete set keeps its observation date and retrieval time. A cold failure shows unavailable. No synthetic provider calls, trades or changes to portfolio NAV are authorized by this panel.

The training collector retries missing final closes separately, requiring agreement across the overlapping adjusted history. The December 28 scheduled capture rejected a conflict. An earlier reviewed run also lacked the product-preview reference path. That local path has been restored. Neither reference prices nor a successful collector unit test qualifies a new model snapshot. Changed training source requires independent review before continuing the existing prospective ledger. Keep the last validated snapshot and stale-data controls until then.

Run the market checks with a single numerical thread per library using
` .venv/bin/python -m pytest -q test_live_strategy_training.py test_local_observation_scheduler.py test_pilot_daily.py test_pilot_ui_verification.py `
and inspect the authenticated panel with
` .venv/bin/python pilot_ui_verification.py chromium `.

The guarded sequential regression run passed 133 tests in 55.20 seconds (artifacts/ui-redesign/test-results/freshness-regression.log). Ruff passed on changed Python files. After local snapshot validation and preview restart, Chromium matched the served revision and displayed the 2026-12-28 market close for all three symbols. The 28 view checks returned empty error lists. This verifies the local preview only.

## Observation monitor · 29 December

For the isolated local preview, set `export PILOT_TELEMETRY_ROOT="$PWD/var/pilot-telemetry"` from the repository root before changing into the reviewed runtime and launching pilot_server.py. The scheduler writes current.json there. Keep this absolute path in the preview launch environment. Without it this isolated build can fall back to dated snapshot evidence. A recent heartbeat can accompany a failed collection. Check the pipeline stage and cohort review before interpreting freshness.

Chromium verified both themes and 28 views. The 22 December historical gate had 152 matured predictions, model Brier 0.7275 versus frequency baseline 0.7249. Lower is better. The 20 registered prospective forecasts had zero matured outcomes at verification. Their scores stay separate. No portfolio promotion or ledger reset was performed.
