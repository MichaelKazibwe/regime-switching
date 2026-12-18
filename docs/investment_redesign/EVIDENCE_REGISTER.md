# Evidence register

- Committee review, 15 December 2026, 23 pages. Preserved original PDF in the workspace.
- Weekly research, week ending 11 December 2026, 17 pages, underlying daily snapshot dated 14 December. Preserved original PDF in the workspace.
- AST inventory, test logs and numeric receipts are written under `var/investment-redesign`. Runtime paths remain private.
- Existing ARM64 verification and GitHub workflow evidence refer to the prior rehearsal release. This redesign does not replace that deployment or inherit its acceptance automatically.

| Workspace evidence path below `var/investment-redesign/` | Scope |
| --- | --- |
| `baseline-pytest.log` and `baseline-finance.json` | Baseline full regression and exact incumbent reproduction. |
| `baseline-source-inventory.json` | All tracked paths and AST import/symbol inventory. |
| `p0-focused-final.log`, `p0-full.log` | Focused P0 tests including the maturity subset regression, and full foundation checkpoint before that additional test. |
| `p0-weekly/` | Source-bound foundation report at its own checkpoint. |
| `candidate-weekly/` and `final-sealed.log` | Candidate JSON, tagged weekly report, source manifest and exact incumbent validation. |
| `convergence-common-paths.json` | Same-path funding and downside comparison for controlled feasible ablations. |
| `p1-focused-final.log` and `final-full.log` | Integrated test evidence. |

The supplied master brief SHA-256 is `5afc7ffb6c3c4e5c55f1b6c60aceb569ef8b193a332f50c5584e95a1bf12d2a8`. The committee and weekly source PDFs are respectively `46f6d3d007a411361d49c0f2dbb22dabff1a893cd7b596f3377a38685677133d` and `bf117661ec47e4929ad1fd40135348f51f3ee9394044711ad80fc068530b32f6`. The latter matches the verified weekly release artifact.

## 16 December funded-surplus checkpoint

- `risk-optimizer-focused.log` records tests for the funding gate, binding factor limit, infeasible constraints, signed hedge contribution and factor/residual reconciliation.
- `risk-optimizer-weekly/` is the sealed-input funded-surplus report. Its manifest verifies the new research modules and it reproduces all incumbent weights exactly. The discretionary sleeve remains blocked in this report because approved instruments, sourced assumptions and qualified portfolio paths were absent.
- `risk-optimizer-full.log` and `risk-optimizer-browser/` retain the regression and browser evidence on the updated candidate.
- `current-browser/acceptance.json` is the final rerun on a newly sealed 15 December synthetic session. All 14 Chromium views passed and the weekly download matched the generated file byte for byte. The preceding attempt used the 14 December synthetic fixture after the next session was complete and the scenario freshness guard rejected the request. The guard was preserved.

## 16 December paired-performance and institutional checkpoint

- `paired-institutional-weekly/` contains the verified market-input report, JSON and hash manifest. Research ID is `3176103471e70bbabafed1bcc076ea8b24e9258f2bc4982a608c34fab4982ead`. Every incumbent allocation matches the baseline. Institutional evidence remains unavailable.
- `paired-institutional-render/` contains visual review images for the new appendix, including the repeated table headers and report footers.
- `test_portfolio_attribution_research.py` covers the paired block calculation and exact FX and Brinson–Fachler reconciliation. `test_institutional_review.py` covers missing and stale quotes, settlement, stressed execution capacity, risk-limit breaches and unknown exposures.
- `paired-institutional-browser/acceptance.json` records all 14 Chromium views on the synthetic release fixture, with no page errors. The weekly download matches the fixture PDF byte for byte. The role and logout checks also passed.
- `paired-institutional-full.log` records the 1,589-test checkpoint before adding the independent Brinson–Fachler case.
- `roadmap-final-full.log` records 1,590 passing tests on the final source, including the Brinson–Fachler case. `roadmap-current-status.json` records the report ID, PDF hash, test and browser results, and remaining qualification gates.

## Institutional pre-authorization review

The [decision and acceptance criteria](PREAUTHORIZATION_REVIEW.md) distinguish current local engineering and shadow evidence from institutional approval. `preauthorization-evidence.json` records verified shadow-chain heads and trial scope. `preauthorization-full.log` records 1,592 passing tests after the receipt conflict fix.

## Institutional qualification control implementation

The [operator handoff](INSTITUTIONAL_CONTROLS.md) records the signed-packet contract and remaining external dependencies. The offline implementation passed 39 focused tests and 1,595 full regression tests. An isolated end-to-end synthetic packet with 12 scheduled windows passed all six review gates and returned eligibility for an external decision with promotion and execution disabled. The current real-evidence status is `institutional-controls-status.json`.

## Independent validator execution checkpoint

- `independent-trial-planning.json` verifies the sealed calendar and reports exact planning power, with no registration or approval created.
- `independent-authenticator-fixture.json` records a synthetic three-vote quorum, separately signed timestamp-witness evidence and rejection of missing or late witness evidence.
- `independent-editor-browser.json` records the 390-pixel Chromium test and confirms the published candidate payload was unchanged.
- `independent-validation-decision.json` records the hold, funding and exposure blockers, and allocation reproduction. The original bundle reproduced all incumbent weights exactly. The active report uses a different bundle, with maximum per-instrument differences below 0.074 basis points.
- `independent-validator-full.log` records the completed 1,600-test regression.

## Institutional risk and ALM checkpoint

- The [risk and ALM workflow](INSTITUTIONAL_RISK_AND_ALM.md) records the inputs, units, qualification boundary and issuer references.
- `institutional-source-observations.json` contains partial issuer observations and independently reconciled rate illustrations for all four candidates. Its issuer dates are later than the weekly valuation and all complete portfolio durations are unavailable.
- `institutional-risk-synthetic-receipt.json` records a full six-check synthetic command-line run. External authorization remained required.
- `institutional-risk-acceptance.log` records 1,617 passing regression tests. The 29 focused tests covered missing and mismatched evidence, non-USD cash, account scope, spending, multicurrency funding and the signed downside gate.

## Observed allocation and selection checkpoint

- `observed-allocation-selection.json` contains compounded reporting-currency effects for the reconstructed Growth & Resilience replay versus the archived strategy and Global Balanced proxy. The comparisons use identical observations from 2 June 2020 through 11 December 2026, 21-session fills, dated Treasury cash accrual and both 15 and 40 bps costs. When only one arm owns a group, that group's difference is classified as allocation. Group assignments are policy classifications. The recorded effects sum to the sealed cumulative net wealth differences.
- `funding-and-allocation-evidence-check.json` records the missing signed funding and surplus inputs. The sealed equal-sleeve diagnostic matched initial cash and model volatility. Factor match remained unverified, the approved static mix was absent and no sampled paths cleared the hurdle at either cost. It is not a mandate-based validation or promotion case.
- A signed mandate and approved universe, timestamped custody balances, account-specific net yields, executable quotes and settlement records are needed for actual funded optimization. Underlying local returns, hedge positions, currency series and matched factor history are needed to separate observed FX and factor effects from adjusted fund-price returns.

## 17 December forecast and release review

- `macro-challenger-review-20261217.json` distinguishes historical tests against frequency and persistence controls from issued forecasts. The sealed feature cutoff is 15 December. No issued regime forecast had a scoreable horizon. `retrospective-logistic-review-20261217.json` records 18 historical outcomes and a failed challenger gate.
- `portfolio-matured-baseline-20261217.json` compares forecast median error with a zero-change baseline only on matured observations. There were no scoreable portfolio outcomes. Recession probabilities and conditional portfolio loss remain unavailable.
- `regime-sensitivity-retrospective-20261217.json` records 14 historical next-close comparisons based on currently specified weights. Regime cells have one to five observations. This evidence supports description only.
- `research/macro_input_candidates.json` inventories six potential sources and their vintage requirements. None entered the live model. Written use-rights and historical vintage review remain outstanding.
- `phase-completion-local-20261217.json` and `dashboard-audit/after.json` record local access isolation, exact weekly report reconciliation, all 14 views, and browser-fixture verification of the dated funding timeline. `dashboard-audit/phase-completion-recovery.json` records a disposable loopback publication fault and pointer recovery. These checks do not qualify an external operating route or a deployment image.
- Reviewed institutional holdings and signed account and custody evidence remain unavailable. Continue using the [risk and ALM packet workflow](INSTITUTIONAL_RISK_AND_ALM.md) before considering institutional approval.
