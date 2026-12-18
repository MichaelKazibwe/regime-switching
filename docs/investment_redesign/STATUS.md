# Implementation status

The redesign is research-only and feature-gated. The recorded research checkpoints did not authorize trades, broker operations, strategy promotion or production deployment.

## Implemented

- **P0.** Added a versioned institutional policy assessment, seven explicit illustrative strategic policies, a per-currency liability and reserve ledger, and research selection of whole quoted maturities that minimizes required opening cash. Dated cash rates use an explicit day-count convention, currency and evidence cutoff. The legacy Treasury proxy remains unchanged.
- **P0 validation.** Added a purged chronological partition receipt and a weighted committee scorecard. Missing gates stay unknown. The worksheet cannot grant approval even when supplied ratings and evidence reach the proposed thresholds.
- **P0 presentation.** The existing weekly dashboard, JSON and tagged PDF show strategic allocation hypotheses, mandate/funding status, objective and constraint diagnostics, and one-year funding sensitivity to dated cash carry. No incumbent weights are updated by these diagnostics.
- **P1 research slice.** Added an opt-in Growth & Resilience reconstruction and matched historical comparisons, explicit cost and carry sensitivity, realized real returns when reviewed CPI inputs exist, and reconciled carry, risky P&L and costs. The archived reference remains intact. Added a sourced assumptions contract and correlated-view Black–Litterman diagnostic. No tactical views were inferred or activated.

## Sealed-input quantitative findings

The supplied weekly PDF matched the original published report byte for byte. The baseline and revised research rebuilds reproduced all four incumbent portfolio allocations exactly. The baseline also reproduced the published dated-cash tables.

| Horizon | Legacy cash | Legacy equity | Equity without shrinkage | Equity with dated cash priced in the objective |
| --- | ---: | ---: | ---: | ---: |
| Short | 56.54% | 0.00% | 11.88% | 0.00% |
| Medium | 54.12% | 0.00% | 20.91% | 0.00% |
| Long | 53.54% | 0.00% | 36.05% | 0.00% |

All three incumbents hit the 20% position cap on SGOV and SHY. The equity upper caps and minimum cash floors had slack. Relative equity composition constraints were equalities at zero equity without requiring positive equity. Variance aversion distinguished the mandates but was smaller than the concentration penalty on all three observed solutions. For long term, the annual risky-return reward was about 66.63 bps of portfolio capital-equivalent utility, the variance penalty 0.59 bps, concentration penalty 8.16 bps, weekly-tail penalty 0.95 bps and historical path-drawdown penalty 0.85 bps. The objective combines different horizons. These terms describe the existing score rather than a calibrated utility or realized return. The 4.38% dated cash opportunity sensitivity selected all cash under the same weak return model. This diagnoses the existing objective; it does not prescribe a live allocation.

On identical 52-week sampled medium-liability paths with 40 bps costs and a one-week delay, the incumbent's modeled gap frequency was 99.40% with zero cash yield, 0.10% with the dated quote held flat, and 33.80% after a 200 bps reduction. The unshrunk medium comparator showed 13.20% in that down-rate sensitivity, with materially higher modeled volatility and no independent holdout. The all-cash comparator showed a 2.40% median return and a 100% sampled gap after the rate cut because the proposed target was 3%. These are conditional frequencies, not calibrated funding probabilities. The separately entered illustrative cash obligation schedule requires USD 65,000 including reserve.

| 15 bps dated-cash comparison, 2 June 2020 to 11 December 2026 | CAGR | Max drawdown |
| --- | ---: | ---: |
| Reconstructed Growth & Resilience | 8.86% | −18.34% |
| Archived Growth & Resilience, recomputed on the common sample | 10.28% | −18.27% |
| Global balanced proxy | 7.20% | −23.31% |
| Global equity proxy | 13.42% | −25.77% |

The latest annualized comparisons use matching cash and cost assumptions and end at the completed weekly close. The source PDF's original reference extended to 14 December and used its archived convention. The new comparison does not establish prospective benefit. The aggregate hurdle remains unchanged and blocked.

## Reproduce

- Full baseline and candidate regression command is `.venv/bin/python -m pytest -q`. Run with access to disposable loopback HTTP listeners.
- Focused checkpoint uses the investment foundations, Growth policy, weekly portfolio, benchmark, strategy challenge, Growth reference and portfolio workspace tests.
- Run `weekly_portfolios.py --bundle <verified-bundle> --output <new-directory> --strategic-research` for the integrated report. The scheduler uses `PILOT_STRATEGIC_RESEARCH=1` to opt in. When stateful forecasting is unwanted, use the Python function's explicit `now` for reproducible archival generation.
- `--shadow-policy` or `PILOT_INVESTMENT_SHADOW_POLICY` reads the explicit `mandate`, `as_of`, `cash_accounts`, `maturity_quotes` and `settlement_buffer_days` envelope. Omit it for an explicit incomplete mandate. No actual cash quotes or account details were supplied for this run.

## Open work in dependency order

1. Obtain actual approved mandate inputs, client liquidity currencies, account net yields and executable custody-settled quotes. Freeze eligible instrument mappings, policy bands and sourced factors. Use these inputs and qualified asset paths to validate the mandate-specific surplus solver and compare it with the no-change and strategic controls.
2. Acquire verified dated constituent factors, investable net cash rates, capital-market component estimates and independent total-return reference series. Extend the existing ledger and attribution with factor, allocation, selection and FX attribution and dependent paired confidence intervals. Sector, issuer and overlap claims remain gated.
3. Extend the macro inventory with licensed point-in-time series. Freeze challenger trials and registers before a genuinely untouched validation window. Published evidence does not justify new live regime probabilities, portfolio promotion or claims of alpha.
4. Proceed with institutional ALM, capacity, tax/eligibility and drift extensions after the mandate and evidence dependencies. No legal or investment approval can be inferred from these engineering results.

## Changed-file map

- Policy and configuration: `investment_policy.py`, `clientmandate.py`, `research/strategic_policy_families.json`, `research/growth_resilience_research_v1.json`.
- Research and validation: `investment_research_p0.py`, `portfolio_mandate_checks.py`, `portfolio_benchmarks.py`, `growth_policy_research.py`, `capital_market_assumptions.py`, `strategy_arm_protocol.py`.
- Dashboard and report: `weekly_portfolios.py`, `scheduled_weekly_portfolios.py`, `pilot/weekly.js`, `weekly_portfolio_report.py`.
- Verification: `test_investment_foundations.py`, `test_growth_policy_research.py`, `pilot_browser_test.py`.

No dependencies were added. The existing linear solver, mixed-integer solver, data frames, reporting and browser tools were reused.

## Funded-surplus and risk checkpoint · 16 December 2026

`research_surplus.py` adds a separate research fit for discretionary capital after the base-currency funding ledger releases a surplus. It checks the strategic instrument mix against the policy anchor and applies the entered policy bands, position, factor and concentration limits, turnover, implementation cost, scenario loss, tail loss and path drawdown. It uses the existing self-financing fee solver and independently checks the returned weights and constraints. The terminal wealth paths must reconcile to their scenarios. The objective uses either the supplied return prior or expected log real wealth. The latter already reflects the entry fee. Both return research-only status.

`portfolio_exposures.variance_attribution` reports signed, absolute and positive asset shares separately and reconciles optional correlated factor and residual variance when a complete supplied model reconstructs the asset covariance. Cash-only zero variance returns unavailable shares. This calculation does not validate the underlying factor source.

For the optional shadow envelope, `surplus_research` accepts `funding_method` (`cash_only` or `matched`), `objective` (`return_utility` or `expected_log_real_wealth`) and `inputs`. Inputs require aligned instrument IDs, asset classes, exact strategic and previous weights, expected returns and covariance, cumulative asset wealth paths and matching terminal returns, fee and penalty assumptions, a residual terminal wealth target, factor loadings and concentration loadings. Instrument-axis order follows `instruments`. Positive cumulative scenario inflation factors are required for expected log real wealth. See the [incomplete policy template](shadow_policy_envelope.example.json) and the deterministic solver test for the schema. Actual executable quotes, asset paths, exposure sources and approvals were not supplied.

Prior integrated verification was 1,582 full regression tests, 62 focused tests and all 14 Chromium views. The browser-downloaded synthetic PDF matched the fixture export. The research-only sleeve test used explicitly synthetic inputs and recovered the binding 55% equity factor limit. The candidate report leaves the discretionary sleeve blocked because actual sourced inputs were absent.

The 16 December checkpoint passed 67 focused tests and all 1,584 tests in the full suite. Ruff passed on the changed Python modules. The sealed-input rebuild reproduced all four incumbent allocations exactly and produced an inspected 20-page tagged PDF. The original source reports and deployed dashboard were preserved.

## Paired performance and institutional review · 16 December 2026

Growth & Resilience now compares dated net returns with the archived strategy and global balanced policy under both cash bases and both cost assumptions. Each interval uses 2,000 paired circular moving-block resamples with 5-, 21- and 63-session blocks. The unit is the difference of 252-session annualized net returns. The test stops at fewer than ten observed block lengths. This assumes dependence is comparable across the historical sample. It uses no new holdout and cannot support promotion.

On the sealed 1,642-session replay at 15 bps with dated cash, the reconstruction trailed the archived strategy by 1.42 percentage points annualized and beat the global balanced proxy by 1.66 percentage points. At 21-session blocks, the 95% historical intervals were −2.92 to −0.04 and −0.25 to +3.54 percentage points respectively. All three global balanced intervals span zero. The shortest-block archived interval also spans zero. The verified rebuild reproduced all four incumbent allocations exactly.

`portfolio_attribution_research.py` also provides exact local, FX translation, interaction and fee/hedge attribution linked through prior closing wealth. It requires aligned local return, FX and initial-weight series. The observed ETF replay had no verified underlying-currency paths for this decomposition. The existing `PerformanceAttribution` class now computes Brinson–Fachler allocation, selection and interaction and links them to cumulative portfolio-minus-benchmark wealth. Observed attribution by sleeve still requires comparable group weights and net returns. The new attribution routines are covered by deterministic reconciliation tests.

`institutional_review.py` adds stressed days to execute and settle, stressed capacity, baseline spread and impact cost, and signed risk-budget breaches. Limits and observations are inputs. It cannot grant an override or execution permission. The optional shadow envelope field `institutional_review` accepts `capacity` and `risk_budget`. Capacity inputs include signed trade notionals by symbol, a common currency, sourced dated daily notional, spread, impact at stated participation, settlement lag, stressed volume fraction, evidence age and deadline. Risk budget inputs are named exposures and corresponding lower/upper limits. These are entered research values and this contract does not authenticate market-data providers. No such institutional input record was supplied for the sealed build, so it displays unavailable.

The weekly JSON, UI and tagged PDF use the existing report paths. The artifact is under `var/investment-redesign/paired-institutional-weekly`. Focused regression passed 45 tests. The institutional and currency examples use deterministic synthetic inputs. The updated exit-criteria table tracks engineering work and externally gated evidence.
