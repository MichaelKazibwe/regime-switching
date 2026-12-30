# 04 — Research Integrity and Backtest Validation

Evidence: static inspection of `step9_historical_backtest.py` (3,535 L), `macrovintage.py`,
`portfolio_recession_model.py`, `model_diagnostics.py`, `model_review_report.py`,
`integrated_strategy_comparison.py`, `economic_design_assessment.py`, `point_in_time_universe.py`,
`prospective_strategy_ledger.py`, `forward_cohort.py`, plus the published weekly artefact.
The historical backtests themselves were **not re-executed** (they require multi-year market
downloads; no outbound calls were made). That limitation is stated wherever it matters.

---

## 1. Protection against future-information leakage

| Mechanism | Evidence | Assessment |
|---|---|---|
| Point-in-time macro construction | `step9_historical_backtest.py:1054 build_point_in_time_macro_data`; `macrovintage.py` pins observations to publication dates | Present and used by the historical path |
| Point-in-time expected returns | `step9_historical_backtest.py:1110 build_point_in_time_expected_returns` | Present |
| Point-in-time universe | `point_in_time_universe.py` (accepts only SHA-256-documented events) | Present |
| Outcome embargo | `portfolio_recession_model.py:85` "Expanding validation with a 24-month outcome maturity embargo" | Correct: labels are only scored once matured |
| Explicit look-ahead statement | `step9_historical_backtest.py:10` "look-ahead bias" in the module contract | Declared intent, not proof |
| Walk-forward | `step9_historical_backtest.py:1612` "walk-forward backtesting" | Present |
| Prospective ledger | `prospective_strategy_ledger.py`, `forward_cohort.py`, `prospective_trial_planning.py` | Forward observations are recorded separately from backtests — the single strongest integrity feature in the repository |

## 2. Statistical machinery actually present

| Technique | Found | Location |
|---|---|---|
| Paired moving-block bootstrap | **Yes** | `model_diagnostics.py:138 paired(challenger, control, block=4, family=1, seed=20261230)` |
| Circular/block resampling with fixed seed | **Yes** | `model_review_report.py:140` "Four-week circular blocks, 4,000 paired resamples" |
| Family-wise adjustment | **Yes** | Bonferroni across four half-lives (`model_review_report.py:140`) |
| Monte Carlo / regime simulation | **Yes** | `regimesimulation.py`, `forwardriskanalyzer.py`, `drawdownrisk.py` |
| Deflated Sharpe / SPA test | **No** | not found anywhere |
| Purged K-fold / embargoed CV | **Partly** — embargo present for the recession model; no general purged-CV utility | `portfolio_recession_model.py` only |

**R-01 (P2):** the project already states the correct conclusion about its own statistics:
"intervals are not multiple-testing-adjusted evidence of alpha" (`integrated_strategy_comparison.py:105`)
and "No independent investment advantage can be inferred" (`model_review_report.py:140`).
Those sentences are the *defensible* research claims and must be reproduced verbatim in any
external material. Any stronger claim would be unsupported.

## 3. Bias classes and their treatment

| Bias | Status | Reasoning |
|---|---|---|
| Look-ahead | Mitigated by design (vintages, PIT expected returns, embargo) | Verification is code-level; not independently re-run |
| Survivorship | **Open (R-02, P1)** | The universe is built from **currently listed, currently tradable** tickers pulled via `yfinance` (`marketdataloader.py:91`). Delisted or closed funds are absent, so any multi-year backtest of the 32-symbol universe is survivorship-biased. No point-in-time constituent list was found for the ETF universe. |
| Selection / data snooping | Partly mitigated (bootstrap, Bonferroni) but explicitly exploratory | See R-01 |
| Overfitting / parameter sensitivity | `assess_return_engine_robustness.py`, `stress_budget_challenger*.json` (3 versions), `strategy_challenges.py` | Present |
| Transaction costs | `transactioncostmodel.py`, square-root impact | Present; coefficients declared "require independent validation" in the published limitations |
| Benchmark mismatch | **Controlled** — published metrics compare to a 60/40 US baseline and mandate benchmarks over the same window | Verified in artefact |
| Corporate actions | Adjusted closes via `yfinance`; no independent split/dividend reconciliation found | R-03 (P2) |

## 4. Metric correctness

The published artefact reports `max_drawdown` for four candidate horizons against a 60/40
baseline; e.g. `candidates/long/replay/max_drawdown = -0.012372`, baseline `-0.067124`.
Independent recomputation of drawdown requires the return series, which is not part of the
published JSON, so **the metric was not re-derived**. Unit-level coverage exists
(`quantitative_regression.py`, `regression_suite.py`, `test_drawdownrisk_r3d4.py`), and the
fresh suite run passed all 1,765 tests including those files.

| Metric | Independent recomputation in this audit |
|---|---|
| Weight normalisation (12 blocks) | **Verified — exact** |
| Concentration caps vs policy | **Verified — no breach** |
| Promotion / execution flags | **Verified — both false** |
| CAGR, Sharpe, Sortino, Calmar, VaR, ES, alpha, beta, IR, tracking error, turnover | **Not re-derived** (returns series not in the published artefact) |

## 5. Verdict

Research integrity is **structurally sound and unusually self-critical** for a solo-built
platform: point-in-time vintages, an outcome embargo, a forward cohort ledger, block bootstrap
with family-wise adjustment, and disclaimers that accurately state the limits of the evidence.
The material gaps are **survivorship bias in the tradable universe** (R-02), the absence of a
formal multiple-testing promotion test (R-01), and the fact that no external party has
replicated the return series. Nothing found supports a claim of demonstrated alpha; equally,
nothing found indicates a leakage bug in the code that was inspected.
