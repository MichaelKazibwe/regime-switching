# 03 — Quantitative and Economic Engine Audit

Evidence: code inspection, plus **independent numeric checks run against the latest published
recommendations** (`var/weekly-portfolios/runs/2026-12-24-fdb1d0630026-1/recommendations.json`,
session `2026-12-24`) with scripts written for this audit (`/tmp/audit/check.py`, `check2.py`,
`check3.py`). No engine output was modified.

---

## 1. Macroeconomic intelligence

| Component | Implementation | Finding |
|---|---|---|
| Regime model | `macroregime.py`, `macro_alpha.py`: `make_pipeline(StandardScaler(), LogisticRegression(C=settings['regularization_C'], max_iter=1000))`, multinomial quadrants | Economically traditional. `report_four_macro_strategies.py:209`: "Economic states are rules derived from released conditions, not independently verified recession labels" — honest labelling |
| Point-in-time discipline | `macrovintage.py`; `step9_historical_backtest.py:1054 build_point_in_time_macro_data` | Vintage pinning exists and is used by the historical pipeline (**V** code) |
| Forecast ledger | `macro_forecast_store.py`, `forecast_coverage.py`, `forecast_calibration.py` | Maturity-tracked forecasts with calibration scoring (U, not re-run) |
| Recession model | `portfolio_recession_model.py:85` "Expanding validation with a 24-month outcome maturity embargo"; ridge logistic; `:140` documents the design | Correct direction: embargo prevents immature-label leakage |
| Publication lag | Month-end "as-known" Treasury spread and unemployment change (`:140`) | Lag structure explicit, not assumed |

**Does macro influence allocation?** Yes. Regime probabilities gate the four-regime strategies
and feed risk governance and volatility targeting; the published recommendation carries
`macro_alpha_monitor`, `macro_available` and `benchmark_cash_observations` blocks. The macro
engine is not decorative.

## 2. Asset universe (measured from the published artefact)

| Measure | Value |
|---|---|
| Eligible symbols, 2026-12-24 weekly run | **32** |
| Excluded for insufficient history | **0** |
| Instruments referenced per published plan | 27–28 |
| Universe policy | `GLOBAL_ASSET_UNIVERSE.md`, `research/global_asset_registry.json` |

**Q-01 (P2):** the platform's own limitation text states "28 US-listed instruments do not
establish global legal access or suitable currency exposure". The global multi-asset ambition
(25+ countries, UCITS, sovereigns, frontier markets) is **registry-level, not data-level**: the
delivered universe is US-listed ETFs. That is the honest description and must be the only one
used in commercial material.

## 3. Portfolio construction

| Method | Location | Verified |
|---|---|---|
| Risk-budget / regime allocation with constraints | `portfoliooptimizer.py`: `optimize` `:2705`, `_apply_constraints` `:1383`, `_resolve_target_budgets` `:891` | **V** code |
| Black-Litterman tilt | `blacklitterman.py` (1,699 L); `_apply_black_litterman_tilt` `:1154` | **V** code |
| Volatility targeting | `_apply_volatility_targeting` `:1508`, `volatilitytargeting.py` | **V** code |
| ATR position sizing | `_apply_atr_position_sizing` `:1713`, `atr.py` | **V** code |
| Leverage backstop | `_enforce_leverage_backstop` `:2035` | **V** code |
| Risk governor | `riskgovernor.py` (1,977 L); `_apply_risk_governor` `:1925` | **V** code |
| Covariance | `covarianceengine.py` + `LedoitWolf` in 8 modules | **V** code |
| Transaction costs | `transactioncostmodel.py`; square-root impact coefficients | U |
| Mean-variance / max-Sharpe / HRP / CVaR / robust / RL optimisers | **absent** as named solvers | **N** |

**Q-02 (P3):** `V1_REQUIREMENTS.csv` (V1-11) lists mean-variance, minimum-variance,
maximum-Sharpe, HRP, maximum-diversification, robust, CVaR and downside-risk optimisation as
items to "evaluate". The code implements a **risk-budget + constraints + BL tilt +
vol-target** architecture instead. That is a defensible design, but any claim of an "MVO/HRP/
CVaR optimiser" would be false.

### Independent numeric verification (performed in this audit)

On the latest published weekly recommendations:

| Check | Result |
|---|---|
| Weight blocks located | **12** |
| Blocks summing to 1.0 within 1e-10 | **12 / 12** — every block exactly `1.0000000000` |
| Largest asset weight, Growth plan | `SPY` **0.1995** |
| Largest non-cash weight, growth sleeve | **0.130909** |
| Policy cap `research/hybrid_portfolio.json` → `maximum_asset_weight` | **0.25** |
| Cap breaches | **none** |
| Published status / flags | `REVIEW_REQUIRED`, `execution_enabled=false`, `promotion_enabled=false` |

Weight normalisation, concentration caps and promotion gating hold on the real published
artefact, not only in unit tests.

**Q-03 (P2) — defensive collapse is real and measurable.** The four published plans:

| Plan | E[return] | Volatility | Top holdings |
|---|---:|---:|---|
| Preservation | 0.00891 | 0.00104 | USD_CASH **0.70**, SGOV 0.24, SHY 0.06 |
| Balanced | 0.04106 | 0.06264 | SGOV 0.1805, VEA 0.1368, IEF 0.1140 |
| Growth | 0.04939 | 0.09029 | SPY 0.1995, VEA 0.1938, SGOV 0.1577 |
| "Original goal" | 0.00891 | 0.00104 | identical to Preservation to 16 decimal places |

Two of four plans (including the goal plan) collapse to a 94% cash-and-bills portfolio, and the
goal plan is **bit-identical** to Preservation. `docs/completion/DEFENSIVE_CONVERGENCE_REPORT.md`
already names this. The outputs are internally consistent — this is a design/presentation defect,
not a mathematical error — but a client choosing "Original goal" receives the most conservative
allocation without any explicit explanation. It must be explained in-product before any external
user sees it.

## 4. Strategy engine

Four regime strategies (`fourregimestrategies.py`, `fourstrategysimulation.py`), the named policy
family (`smartregimeportfolio.py`, `hybridportfoliopolicy.py`, `diversifiedregimepolicy.py`,
`goalportfolio.py`, `growth_resilience.py`, `dynamic_portfolio.py`), weekly candidates
(`weekly_portfolios.py`) and macro alpha (`macro_alpha.py`, `macro_alpha_research.py`).

| Aspect | Status |
|---|---|
| Economic rationale per strategy | U — partially in `WEEKLY_PORTFOLIOS.md`, `FOUR_MACRO_STRATEGIES_ASSESSMENT.md` |
| Out-of-sample / walk-forward | U — `step9_historical_backtest.py:1612` walk-forward; embargoed expanding validation in the recession model |
| Benchmark comparison | **V** — published artefact carries `candidates/*/baseline_60_40/max_drawdown` and `mandate_benchmarks` rows (e.g. 60/40 max drawdown `-0.0671`) |
| Multiple-testing control | **not found** — no deflated Sharpe, no SPA test, no bootstrap p-values in the runtime path |
| Promotion control | **V** — `strategy_promotion.py`, `promotion_enabled=false`, `status=REVIEW_REQUIRED` |
| Performance claims | **none asserted**; a `limitations` array travels with every published plan |

**Q-04 (P2, corrected during this audit):** multiple-testing is *acknowledged and partly
addressed*, not ignored — `model_diagnostics.py:138 paired(challenger, control, block=4,
family=1, seed=20261230)`, `model_review_report.py:140` "Four-week circular blocks, 4,000 paired
resamples and a Bonferroni adjustment across four half-lives. The one-sided lower bound is
exploratory... No independent investment advantage can be inferred.", and explicit disclaimers in
`integrated_strategy_comparison.py:105` and `economic_design_assessment.py:363`. The residual gap
is that there is no deflated-Sharpe / SPA test and no promotion gate consumes those bounds, so
**strategy rankings remain exploratory by the project's own admission** and must be labelled as
such wherever exposed.

**Q-05 (P2):** the baseline comparison (60/40 US, All Weather proxy, Growth & Resilience)
is published alongside the platform's own metrics. That is a genuine strength.

## 5. Verdict

The quantitative stack is **implemented, internally consistent, and free of detectable
mathematical error in the paths checked**. Independent arithmetic verification passed on all 12
weight blocks and the concentration caps. Open gaps: defensive convergence / goal-plan collapse,
no multiple-testing control, a narrower universe than the registry implies, and optimisers listed
in the requirement inventory that the code does not implement. **No material calculation error
was found in the verified path.**

