# Implementation progress

- Read the recommendations in dependency order and verified the weekly duplicate.
- Reused the sealed weekly and Cycle pipelines without changing approved source-bound calculations.
- Added mandate policy validation and authenticated weekly display.
- Added exact Cycle reconciliation, a bills-plus-balanced comparison and daily quarantine P&L checks.
- Produced offline committee PDFs and the current registry export.
- Resume with verified institutional balances, dated quotes and issuer holdings, then run each funded mandate without substituting proxy data for missing evidence.
- Register the next forward protocol independently before opening new observations. Preserve the incumbent controls and no-execution gates.

- Added funded_research_plan using the existing priced funding ledger. Tested reserve deduction, cross-currency gaps, unsupported mandates and private-only horizon sizing. Real account qualification remains pending.

## 22 December 2026 · master specification checkpoint

Read REGIME_Master_Codex_Instruction.md (103 lines). The two original CSVs remain intact. The preliminary inventory under var/investment-redesign/global-master/funding-qa/legacy-inventory.json distinguishes 65 records by source, digest and ID. Forty-seven rows across both files lack a test field. Legacy labels require revalidation before inclusion in a reviewed canonical crosswalk.

The weekly tester view now supports entered cash accounts, reserves and dated payments, per-currency funding gaps, surplus-only policy amounts, saving and reopening by immutable revision, and JSON export. The API uses the existing authenticated POST and CSRF controls. The receipt is scoped to the current user in the private pilot state. Reopening requires retaining the revision from the form or export. Cash-only previews exclude conversions and maturity quotes. The existing offline priced ledger supports separate reviewed maturity research. No approval or broker permission follows from a saved plan.

Reproduce with the repository virtual environment and disposable loopback permissions.

```sh
.venv/bin/python -m pytest -q test_pilot.py::test_private_funding_receipt
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
PLAYWRIGHT_BROWSERS_PATH=/private/tmp/regime-perf-55306fe/browsers PILOT_REQUIRE_WEEKLY=1 PILOT_WEEKLY_ROOT=var/development-preview/weekly .venv/bin/python pilot_browser_test.py --snapshot var/pilot-daily/snapshots/ea055*/launch.json --benchmark var/pilot-daily/snapshots/ea055*/benchmark.json --origin http://127.0.0.1:8796 --browsers chromium --output /private/tmp/regime-master-funding-2
```

Choose a fresh output directory for each rerun. Browser verification used disposable users against an archived research snapshot. Release qualification still needs the pinned Python 3.12 environment. Rollback removes the funding handler and weekly controls together while retaining private receipts.

Remaining engineering includes the reviewed evidence crosswalk, bound proposal and funding revisions, quote and restriction entry, additional accounting and quantitative work, multi-engine responsive browser verification and operational recovery tests. Data owners must provide dated holdings, access and custody evidence. Independent reviewers must register and observe prospective trials. Institutional authorisation remains withheld.
