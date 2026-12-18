# Codex master implementation brief
## Institutional Multi-Asset Investment and Economic Intelligence Platform

**Task:** Implement the investment committee redesign in the existing Python repository, not a new unrelated application.
**Source documents:** `Investment_Committee_Portfolio_and_Strategy_Review.pdf` (23 pages, 15 December 2026) and `weekly-portfolio-research.pdf` (17 pages, completed market week ending 11 December 2026). If available in the workspace, read both; the following is a self-contained implementation brief. The committee review is a research proposal, not authorization to trade.
**Instruction to Codex:** Act as a senior quantitative developer, portfolio manager, investment analyst, institutional risk officer and independent model-validation engineer. Make actual repository changes and execute tests; do not merely return a design proposal. Apply the phases in order and record evidence as you proceed. Treat proposed class names, file paths, policy weights and thresholds as configurable design suggestions, not assertions about the current repository or approved investment mandates.

## 0. Non-negotiable engineering and investment rules

- Inspect the repository, local `AGENTS.md` instructions, configuration, dependency manifests, Git status, module registry, test suite, dashboards, data contracts, portfolio optimizers, strategy controls, research outputs, execution authorization, accounting and recovery code before editing. Discover equivalent components and extend them; do not create duplicate engines.
- Record the initial commit, dirty files, environment, commands, test counts, existing failures and current research/approval statuses. Preserve uncommitted user work. Never use destructive Git commands or overwrite existing historical evidence. Do not commit or push unless explicitly authorized.
- Use the existing Python environment and project conventions. Prefer existing libraries; document and justify new dependencies. Avoid unrelated refactors. Maintain backward compatibility through versioned schemas/adapters and feature flags, defaulting new strategies to shadow/research mode.
- Keep research and live execution separate. Never place orders, connect a real broker for execution, use credentials, change the authorization policy, mark a strategy approved, or bypass independent risk/compliance/human approval. Preserve existing fail-closed gates, kill switches, accounting invariants and restart recovery. Paper trading only through an explicitly isolated simulator if supported.
- No look-ahead, survivorship concealment, fabricated market data, synthetic pre-inception executable prices, invented fills, unverified factor exposures, or false test results. Missing/stale data must be visible and may block a candidate. Do not treat forecasts or bootstrap quantiles as guarantees.
- Distinguish observed, estimated, simulated, hypothetical, planning-prior and approved data in schemas and UI. Units, currency, dates, source IDs, vintages, cost assumptions, seeds, method/version and warnings must travel with results.
- Use full precision in calculations; round only for display. Ensure time-consistent cash flows, calendars and self-financing accounting. Research recommendations must not silently overwrite incumbent policies or current weekly targets.
- Use staged implementation: baseline audit, P0 economic foundations, P1 construction/risk, model research, P2 institutional extensions, independent validation and reporting. At each checkpoint run relevant tests and the regression suite. Continue only when dependencies and safety requirements are satisfied; leave a specific blocker and runnable next task if not. Never claim an unexecuted test passed.

## 1. Baseline audit and evidence fixtures (start here)

Create a repository-appropriate implementation/evidence directory, e.g. `docs/investment_redesign/`. Write `BASELINE_AUDIT.md`, `IMPLEMENTATION_PLAN.md`, `EVIDENCE_REGISTER.md` and `STATUS.md`. Map existing classes, modules, entry points and tests to the requirements below, marking REUSE / EXTEND / NEW / BLOCKED. Locate the cause of defensive convergence through reproducible diagnostics, not assumptions. Report objective term magnitudes and units, return shrinkage, risk penalty scaling, binding constraints, solver feasibility/tolerances, active bounds, eligible universe, cash assumptions and changes under controlled ablations. Compare alternative feasible portfolios and report the marginal trade-off in return, risk and funding. Do not change policy constants just to make holdings look attractive.

Use the source report as a **dated historical regression fixture**, not a live forecast or a hard-coded allocation target. Preserve the legacy result under the original data/configuration if the inputs are available. If absent, use these values only to test parsing, calculations and reporting; do not claim independent reproduction.

| Metric | Short | Medium | Long | Aggregate |
|---|---:|---:|---:|---:|
| USD cash % | 56.54 | 54.12 | 53.54 | 54.12 |
| SGOV % | 20 | 20 | 20 | 20 |
| SHY % | 20 | 20 | 20 | 20 |
| DBMF % | 2.33 | 2.82 | 2.96 | 2.82 |
| IEF % | 0 | 1.96 | 2.34 | 1.96 |
| DBC % | 1.12 | 1.10 | 1.16 | 1.10 |
| Equities % | 0 | 0 | 0 | 0 |
| Annual model volatility % | 0.36 | 0.42 | 0.44 | 0.42 |
| Dated-cash net historical return % | 3.21 | 2.79 | 2.78 | 3.52 |
| Median conditional 1-year return % (zero cash carry) | 1.94 | 2.02 | 2.05 | 2.02 |
| Inflation/rate shock % | -5.89 | -6.18 | -6.24 | -6.18 |

Source: weekly report pp. 1–10. All four underperformed the 3.93% dated USD cash proxy by 0.72, 1.14, 1.15 and 0.41 percentage points respectively. Do not compare zero-carry projections with carry-inclusive backtests as if they shared assumptions. Aggregate sleeve mix: short 0%, medium 99.27%, long 0.73%, separate cash 0%. Aggregate DBMF and DBC contribute 35% and 19.18% of signed portfolio variance on 2.82% and 1.10% capital weights. The adaptive strategy's historical net advantage over equal sleeves is +0.07 percentage points; its paired simulated median advantage is -0.0066 percentage points at both 15 and 40 bps costs; zero sampled paths clear the proposed +0.50 pp hurdle. Factor match unverified. Keep the aggregate in research only.

The weekly engine describes 156 weekly returns, 104-week covariance with 30% diagonal shrinkage, 52-week causal replay, 1,000 four-week observed block paths, 15 bps risky turnover costs and a 35% maximum positive signed asset variance share. Preserve legacy configuration; new parameters must be explicit, versioned and validated. Never infer that a low model volatility eliminates stress loss.

## 2. Phase I / P0 — mandate, cash and funding foundations

### 2.1 InvestmentPolicyEngine

Create or extend a typed investment policy schema: mandate ID/version, investor type, base and liability currency, time horizon, objectives, nominal/real target, liability schedule, minimum liquidity, funding reserve, risk capacity and tolerance, maximum drawdown/tail risk budgets, approved asset classes and instruments, strategic policy and permitted bands, concentration/factor limits, leverage/short permissions, turnover and cost budget, rebalancing rule, tax/eligibility status and approval provenance. Keep risk tolerance separate from time horizon. Missing mandatory fields => incomplete mandate, not guessed defaults. Do not change an approved mandate as part of optimization. Validate weights, budgets and feasibility before solving. Preserve explicit cash vs bill distinctions.

### 2.2 LiabilityMatchingEngine

Build a dated liability calendar, opening liquidity and reserve ledger; support cash prefunding, matched maturity securities with executable net quotes, payment dates, settlement buffers, holidays, fees and currency. Produce minimum required opening capital, per-date funding gap, first unfunded payment, funded ratio, residual discretionary capital, and remedies (additional contribution, lower target or longer deadline). Do not count assets both as reserved and available for investment. Flag unquoted bills as hypothetical; a Treasury ETF does not guarantee a dated payment. Fail closed if scheduled obligations are unfunded. Optimize committed capital separately from surplus.

Objective for near-term funding: minimize `E[max(L_T - V_T, 0)]`, with per-payment constraints, liquidity reserve and settlement checks. A deterministic commitment must be satisfied under the approved funding assumptions before considering risky surplus allocation.

Regression scenario from weekly report pp. 2–3: $100,000 opening capital, $5,000 reserve, liabilities $15,000 on 2026-12-25, $20,000 on 2027-01-22 and $25,000 on 2027-03-12. Cash prefunding requires $65,000. Source current cash gap $8,455.22; hypothetical 3% net bill ladder requires $64,741.21 and additional $8,196.43; both fail. The original source uses two NYSE sessions before payment as a settlement proxy, not a verified settlement calendar. Separate dates/assumptions from actual instruments. Use exact source inputs if reproduced; rounded chart weights need tolerances.

One-year case from pp. 4–5: $100,000 opening, $103,000 due 2027-12-10, 52 weeks. Original sample shortfall frequency 98.10% (15 bps immediate), 98.90% (40 bps immediate), 99.40% (40 bps one-week delay); reject for illustrated mandate. Report expected shortfall both unconditional and conditional on shortfall, funding ratios, nominal and real terminal wealth and P5/P50/P95. Zero observed shortfalls for a bill fund proxy is not guaranteed funding. Preserve original results as dated evidence, not required outputs after changing assumptions.

### 2.3 CashCarryEngine

Support dated, currency-specific and instrument-specific net cash yields using available prior-observation data, day count and actual calendar intervals. Distinguish idle brokerage cash, insured/eligible deposit, government bill, fund yield/total return, fees and FX. No double-counting ETF distributions/carry already embedded in adjusted prices. No future rates in historical decisions. Explicit stale-data policy; reproduce source's prior-close DGS3MO ACT/365 proxy with maximum seven-day carry-forward in legacy mode. New forward scenarios need documented cash-rate paths (flat, falling, rising, stressed). Use one common assumption set within comparisons, expected returns, scenarios, Sharpe/excess returns, liabilities, attribution and portfolio decisions. Label any zero-yield sensitivity. Reconcile cash accrual, costs and NAV. Test weekends, rate changes, negative rates, missing/stale rates and non-USD currency.

### 2.4 StrategicAssetAllocationEngine

Create versioned strategic policies and permitted ranges by mandate. The following **illustrative policy candidates**, not approved allocations, come from committee review §6. The system should simulate, validate and permit rejection of these anchors; never force them into live holdings.

| Policy | Equity | Nominal bonds | Inflation-linked bonds | Diversifiers | Cash/bills |
|---|---:|---:|---:|---:|---:|
| Treasury & Liquidity | 0 | 0 | 0 | 0 | 100 |
| Capital Preservation | 10 | 30 | 5 | 5 | 50 |
| Income & Stability | 25 | 40 | 10 | 5 | 20 |
| Economic Balance | 40 | 30 | 10 | 10 | 10 |
| Growth & Resilience | 55 | 20 | 5 | 15 | 5 |
| Dynamic Global Growth | 75 | 10 | 5 | 5 | 5 |
| Inflation Resilience | 30 | 15 | 25 | 25 | 5 |

Suggested research horizons: Treasury 0–12 months, Preservation 1–3 years, Income 3–5, Balance 5+, Resilience 7+, Global Growth 10+, Inflation Resilience flexible. Institutional Reserve, Sovereign Wealth (15+), Adaptive Multi-Strategy are separate configurable mandates. Three-year spending goals are not automatically equity mandates. Fund commitments first. Strategic policy bands and tactical risk budget require separate approval; do not invent approved bands. Build transparent no-forecast control. Test sum-to-one, eligibility, exposure bands, reserve protection, infeasible policies, strategy differentiation and missing policy data. Do not enforce distinct holdings solely for visual differentiation.

## 3. Phase II / P1 — portfolio construction and strategic core

Prioritize Growth & Resilience as a research candidate, not an incumbent replacement. Original reference (2020-06-02 to 2026-12-14): CAGR 9.98%, annual vol 10.62%, max drawdown -18.31%, cumulative return 85.96%; US equity 14.89%/17.05%/-24.50%; US 60/40 8.27%/10.76%/-21.33%; All Weather-style proxy 3.62%/9.46%/-23.71%. Source weekly report pp. 13–15; retrospective selection, common inception history, no verified taxes or future alpha. Add global equity and global balanced benchmarks. Compute Calmar and CAGR/vol separately from Sharpe. Do not assume the reference is optimized or prospective.

Research alternative core-satellite structure (distinct from asset-class weights; do not add them together): 70% strategic core, 15% diversifiers, 10% tactical satellite, 5% liquidity. Map sleeves to actual exposures without double counting. Broad global core, high-quality bonds, inflation-linked bonds; separate gold, managed futures, commodity exposure. Audit SPY/QQQ/MSFT/sector ETF and VEA/EWJ overlaps; compare simpler portfolios on identical data, mandate, factors and costs. Preserve archived Growth & Resilience reference.

### 3.1 CapitalMarketAssumptionsEngine and optimizer

Use forward-looking return components: equity earnings yield, growth and valuation changes with uncertainty; bonds yield/carry, roll-down, duration and credit loss; cash carry; inflation and currency assumptions; long-run risk premiums. Do not imply precision or fill missing estimates with fictitious data. Use shrinkage and conservative priors; report provenance and intervals. Keep legacy mean/momentum as a challenger.

Implement a configurable objective in a consistent horizon and units (maximize):

```
J(w) = w' mu - lambda_var * (w' Sigma w)
       - lambda_tail * ES_alpha(loss(w))
       - lambda_cost * TC(w, w_previous)
       - lambda_policy * D(w, w_policy)
       - lambda_funding * E[max(L_T - V_T(w), 0)]
```

`w` = capital weights including cash; `mu` = expected return incl. cash carry; `Sigma` = covariance; `ES` = upper-tail expected loss (positive loss convention); `TC` = implementation cost; `D` = policy deviation; funding shortfall terms must be scaled to consistent wealth/return units. Nonnegative mandate-specific lambda values, calibrated without holdout leakage; avoid duplicate cost or risk penalties. Funding hard gates override objective. For long-term capital also research `maximize E[log(V_T / P_T)]` with positive real wealth and approved downside constraints. Define inflation index base consistently. Report objective components, active constraints, solver status, feasibility and sensitivity. Verify using an independent post-solve checker. Keep a safe, explicit no-change/blocked fallback; never silently relax constraints. Use PSD checks and covariance regularization; reproduce historical constraints in legacy mode. Test analytic examples, singular matrices, cost units, no feasible solution, concentrated assets, cash-only mandates, turnover and risk limits.

Black–Litterman posterior:

```
mu_BL = inv(inv(tau*Sigma) + P' inv(Omega) P)
        * (inv(tau*Sigma) pi + P' inv(Omega) Q)
```

`pi` = strategic equilibrium/prior returns, `tau` = prior uncertainty scale, `P` = view exposure matrix, `Q` = view returns, `Omega` = view-error covariance. Prefer stable linear solves to explicit inverse; validate dimensions, PSD, units, prior consistency. No validated views => return prior; uncertain views => shrink tactical departure. Test no views, high uncertainty, correlated views and malformed inputs. Reuse existing BL implementation if present.

### 3.2 BenchmarkFactory and attribution

Build dated cash, liability-matched, T-bill fund proxy, global equity, global balanced, US 60/40, strategic policy, equal sleeves and risk-capped policy controls. Enforce common eligible assets, timestamps, realistic fills, costs, initial cash, cash carry, rebalancing bands and factor exposure matching appropriate to each question. Volatility matching is not factor matching; report tolerances and missing evidence explicitly. Measure net active return, tracking error, factor-adjusted alpha with uncertainty, and allocation/selection/interaction/carry/FX/cost attribution with reconciliation. Compare complexity against simple controls. A lower return can be acceptable for a different mandate, but cannot be called alpha.

### 3.3 Adaptive aggregate redesign

Set sleeve allocations from client liabilities and strategic risk budget, with explicitly approved tactical bands. Distinguish separate reserve sleeve and cash inside sleeves. Look through overlapping holdings; never treat highly correlated sleeves as independent. Compare adaptive vs static mandate mix and equal sleeves with matched cash/risk/factors/turnover, paired same-path scenarios and 15/40 bps sensitivity. Report net hurdle, paired advantage distribution, hurdle pass rate and confidence interval, incremental drawdown/tail risk and turnover. Source proposed hurdle +0.50 pp is illustrative, requiring formal approval. Do not promote if source-matched factors or independent evidence are absent; retain incumbent and shadow candidate. No mandatory diversification across sleeves where mandate makes it inappropriate.

## 4. Phase III — economic intelligence and strategy research

Keep existing macro monitor separate from allocation activation. The 2026-12-14 source monitor: inflationary growth 40.82% vs baseline 37.24%; disinflationary growth 32.40% vs 31.05%; deflationary slowdown 19.91% vs 23.14%; stagflation 6.87% vs 8.57%. Inputs: inflation change, industrial production growth, unemployment change, yield curve. These are experimental and not proof of predictive power. Do not hard-code regime probabilities or convert the highest probability into a trading rule.

Expand point-in-time macro input registry with release timestamp, as-of vintage, source, transformation, region, frequency, revision policy, missingness and staleness: GDP/IP/PMI/retail, CPI/PCE/core/wages, policy rates/monetary surprises/real yields, employment/claims, central-bank balance sheet/money, credit spreads/lending standards, VIX/MOVE/financial conditions, USD/REER, fiscal balances/debt issuance, trade/China/Europe, earnings yields/valuations and market momentum/breadth/volatility. Only integrate actually accessible and licensed data; otherwise report unavailable. Use as-of joins and release calendars; test leakage and revision sensitivity.

Research logistic/frequency baselines first, then HMM, dynamic factor models, Bayesian VAR, gradient boosting, EWMA/GARCH volatility, robust optimization and validated ensembles as separate challengers. Estimate probabilities and conditional expected returns with uncertainty: `E[R_i] = sum_k p_k E[R_i | S=k]`, `sum(p_k)=1`. Calibrate using Brier/log loss, reliability and proper out-of-sample comparisons; overlapping 63-session labels require purging/embargo. Regime sensitivity heatmap is an economic hypothesis only; derive empirical estimates with uncertainty and show missing evidence. Gold, duration, inflation-linked bonds and managed futures have conditional, not universal responses. Do not force ML model complexity or automatic activation.

Strategy contracts (reuse existing engine IDs):

| Strategy | Control / hypothesis | Primary evaluation |
|---|---|---|
| Economic Balance | no-forecast strategic policy | net real return, matched factors |
| Defensive Growth | same defensive policy without trend exit | completed paired exit/re-entry episodes, net upside cost and drawdown |
| Inflation Resilience | Economic Balance control | worst real advantage across both inflation shocks after transition costs |
| Tail Aware Ensemble | simple volatility overlay | lower expected shortfall with matched risk/cash/factors and capped turnover |
| Global Macro | no-forecast control | independent incremental net alpha |
| Risk Parity | transparent risk policy | factor risk diversification and robustness |
| Dynamic Factor | broad policy / matched factors | net factor-adjusted returns, value/quality/momentum/profitability |
| Crisis Protection | transparent baseline | crisis performance net of ongoing hedge costs |
| Strategic Growth | global strategic policy | compounded real wealth |
| Liability Matching | maturity/cash control | funding adequacy |

Tail Aware Ensemble is a risk overlay, not an autonomous full-capital allocator. Each strategy requires a declared benchmark, economic rationale, input availability, horizon, cost and risk assumptions, acceptance gate, rollback and status. Original source reported source-matched evidence unavailable for the four named challengers; preserve that status unless new verified evidence changes it through the authorized process.

## 5. Phase IV — institutional risk and exposure intelligence

- `FactorExposureEngine`: signed asset variance share `RC_i = w_i * (Sigma w)_i / (w' Sigma w)` for nonzero variance; contributions sum to one within tolerance, may be negative. Handle zero variance with undefined/not applicable, not arbitrary 0/0. Keep absolute and positive signed shares distinct. Report factor beta/covariance contributions, residual and overlapping exposures; add duration/DV01/key-rate duration, credit spread duration, inflation surprise/breakeven sensitivity, commodity betas, liquidity, counterparty and issuer concentrations. Never infer exposure from listing country. Verify factor parity before alpha claims.
- `HoldingsLookThroughEngine`: dated constituents, identifiers, weights, overlap, issuer/sector/country/currency/factor totals; aggregate duplicated holdings across instruments and sleeves, distinguish fund mandate from verified look-through, report coverage/unresolved weights and block applicable approvals when coverage insufficient. Avoid double counting fund vs underlying.
- `RealReturnEngine`: exact real return `(1+nominal)/(1+inflation)-1`, align currency, geography, date and CPI vintage; real wealth, recovery and purchasing-power shortfall. Legacy source used CPI three months before endpoints; keep distinct from new as-of method. Source long-term replay real return -0.87%, policy -1.69%.
- `CurrencyRiskEngine`: report asset, liability, reporting and underlying currencies, hedged share and hedge cost; convert total returns with consistent quote direction, avoid double counting translation. Stress FX jointly with equity/rates/credit. USD listing does not establish USD economic exposure.
- `EconomicScenarioEngine`: historical and hypothetical growth slowdown, inflation/rate shock, liquidity crisis, equity/bond simultaneous loss, FX shock and recession; scenario provenance, horizon, shock units, assumptions and contribution breakdown. Compare weekly-close and intraday/daily risk only when valid data exists. Original long combined stress -6.76% and weekly longest below peak 23 weeks; do not present as loss limits.
- `DynamicRiskBudgetEngine`: monitor asset and factor budgets, approved overrides and tactical deviation; caps must be independently checked, not silently waived.
- `LiquidityAndCapacityEngine`: executable market liquidity, spreads, impact, days to liquidate, settlement, size/capacity, stressed liquidation; missing data blocks capacity claim. Test 15/40 bps cost assumptions and additional realistic sensitivities without inventing calibrated costs.
- `TaxAwareOptimizationEngine` and eligibility: jurisdiction/account-specific, sourced and versioned rules; distinguish research availability from investment access, PRIIPs/KID, UCITS alternatives, taxes, custody and broker restrictions. No hard-coded legal advice or claim of current compliance. Unknown => review required; no false approval. Add test doubles only as explicitly labelled fixtures.

## 6. Phase V — independent validation and model governance

Implement or extend `IndependentModelValidator` and `ModelDriftMonitor`. Chronological train/validation/untouched test partitions; committee suggested 60/20/20 only as illustrative, adjust with adequate sample size and regime representation, never consume holdout repeatedly. Nested walk-forward, causal next-close fills, prior-known information only, purging/embargo for overlapping labels, transaction cost and one-week-delay sensitivity, paired scenarios and dependence-aware confidence intervals. Freeze data, strategy definitions, hyperparameters and promotion rules before final test. Register every challenger and trial to assess multiple-testing/selection bias. Report insufficient power, do not manufacture a pass. Four-week block bootstrap with 1,000 paths is a legacy diagnostic; test block lengths and sensitivity, distinguish simulated paths from independent observations and do not infer zero future risk from zero sampled losses. Reproduce existing 104-week covariance and 52-week replay only when data permits.

Research historical stresses (2000–02 tech collapse, 2007–09 GFC, 2010–12 euro crisis, 2013 repricing, 2015–16 commodity slowdown, 2018 tightening, 2020 liquidity disruption, 2022 inflation/stock-bond shock, 2023 banking stress). Use separate labelled asset-class proxies when instruments did not exist; keep actual executable history separate. Report missing coverage.

Metrics: cumulative/CAGR/real/excess return; arithmetic excess-return Sharpe with matching periodic risk-free rate; Sortino, Calmar, information ratio, tracking error; beta/alpha and uncertainty; volatility, VaR/ES with loss sign convention, downside deviation, skew/kurtosis, max drawdown and time underwater/recovery; rolling metrics; turnover, slippage, ownership cost; funding ratio, shortfall probability/frequency and expected shortfall; regime calibration/Brier/log loss, drift and forecast skill. Distinguish current fixed-weight estimated volatility vs realized dynamic replay volatility. Report raw units and sample dates; not applicable metrics must remain null/reasoned.

Strategy approval scorecard (research proposal): objective achievement 20%, OOS risk-adjusted performance 20%, tail resilience 15%, economic rationale 10%, robustness 10%, diversification 10%, costs/liquidity 5%, governance/compliance 5%, transparency 5%. `score=sum(weight_percentage_points * rating_0_to_10/10)`. Reference subjective ratings `[5,4,7,7,4,5,6,7,8]` => 55/100; never treat as audited. Suggested bands <60 research, 60–<85 further validation, >=85 eligible for formal review only if all hard gates pass. Mandatory gates: mandate/funding; independent OOS validation; risk/compliance; explicit human committee authorization. Unknown/missing/failed any gate => block irrespective of score. Existing approval controls have precedence. Do not create mock approvals in production configuration. Log the independent reviewer and immutable evidence identifiers.

## 7. P2 / Institutional mandates and operations

Extend `InstitutionalMandateEngine` through composable policy contracts: central-bank reserves (currency adequacy/liquidity), Ministry of Finance (dated expenditure), public pension (asset-liability funding and duration), sovereign wealth (intergenerational real wealth), stabilization fund (countercyclical fiscal/commodity reserve), development institution (return and development impact), insurance (claims capacity), endowment (sustainable distributions). Sovereign ALM includes debt, FX reserves, contingent liabilities, revenues and commodity-export sensitivity. Model spending rules, liabilities and risk budgets explicitly; never impose a universal portfolio. Require verified legal mandate, data, and governance before approval. Label institutional examples illustrative.

Retain current execution and accounting interfaces; only connect candidates to isolated research/paper-trading paths. Verify position/cash/NAV reconciliation, fees, settlement, idempotency, rejected orders, restart recovery, and research/live isolation. Shadow results must not automatically modify production weights. Define versioned drift signals, review workflow and safe rollback; avoid auto-retraining or promotion without authorization. No broker or legal deployment in this task.

## 8. Dashboard, reporting and user experience

Integrate into existing dashboard (do not create a duplicate app). Use its established navigation and design system. Show policy, candidate, incumbent and benchmark distinctly; clearly label cash yield, costs, base currency, observed dates, simulation assumptions and approval status. Include exportable tables/charts with source IDs and accessible labels:

1. Executive committee decision: failed gates, blocker reasons, data freshness, historical vs prospective evidence, baseline/current comparison.
2. Capital allocation stacked bars, effective holdings, equity/FX/duration/factor concentrations, risk contribution vs capital weights; look-through coverage.
3. Short/medium/long and adaptive mandate tabs: liability timeline, cash and bill prefunding gap, terminal wealth quantile/target chart, funding ratios, real wealth, stresses, recovery, sleeve overlap, aggregate mix and paired advantage.
4. Return/benchmark comparison including dated carry and cash-relative net returns; historical Growth & Resilience vs US/global equity and balanced controls, CAGR, volatility and max drawdown, rolling performance, attribution.
5. Strategic policy family allocation bars; core/satellite decomposition; interactive research-only allocation/tilt editor (enforce 100%, nonnegative weights, policy bounds and reserves; no direct execution). Scenario settings explicitly separate from policy approval.
6. Macro regime probabilities vs frequency baseline, input/vintage freshness, model calibration, regime sensitivity heatmap labelled hypothetical where applicable, approved/no-forecast vs shadow signals.
7. Strategy challenger evidence matrix and paired results, tail/stress and cost sensitivity charts, validation periods, sample and source warnings.
8. Institutional governance architecture: policy -> strategic allocation/economic intelligence -> portfolio construction -> risk/validation -> independent approval -> isolated execution/accounting & attribution -> reporting and monitored feedback.
9. Committee scorecard and hard gates, roadmap/status and evidence links. UI may collect illustrative ratings but must not authorize orders or self-approve a strategy.
10. Weekly PDF report should include equations with parameter definitions, reproducible charts, methodology, clear conditional forecasts, dated cash assumptions, cost sensitivities, funding and risk checks, mandate-specific decisions, limitations, sources, research IDs, configuration hashes and validation results. Retain archived report schemas or provide migration/read compatibility. Provide CSV/JSON exports if existing infrastructure supports them.

When raw data are unavailable, display unavailable with reasons rather than inventing chart points. Produce sample output using actual available data or explicitly labelled deterministic fixtures; never represent fixtures as new market evidence.

## 9. Priority and delivery sequence

P0: InvestmentPolicyEngine, LiabilityMatchingEngine, CashCarryEngine, StrategicAssetAllocationEngine, IndependentModelValidator (validation contracts and hard gates start immediately). P1: CapitalMarketAssumptionsEngine, FactorExposureEngine, HoldingsLookThroughEngine, RealReturnEngine, CurrencyRiskEngine, BenchmarkFactory, PortfolioAttributionEngine. P2: DynamicRiskBudgetEngine, InstitutionalMandateEngine, LiquidityAndCapacityEngine, TaxAwareOptimizationEngine, ModelDriftMonitor, EconomicScenarioEngine. Reuse equivalent existing modules. Establish dependency order by audit; do not create empty stubs and call a phase complete.

Committee indicative roadmap: I weeks 1–2 foundations; II weeks 3–4 strategic reconstruction; III weeks 5–7 macro/forecast research; IV weeks 8–9 institutional risk; V weeks 10–12 independent validation; VI evidence-driven shadow/paper research; VII conditional institutional readiness. These are planning milestones only; never infer that adequate validation takes a fixed number of weeks. In this coding session implement the highest-priority feasible phases and report exact status for remaining work.

## 10. Required tests and acceptance evidence

Use existing test runner and lint/type tools as configured. Suggested commands only if the repository uses them: `python -m pytest -q`, `python -m ruff check .`; verify environment and actual paths first. Run focused tests before full regression. Add tests for:

| Area | Acceptance requirement |
|---|---|
| Legacy baseline | original fixtures/schema retained; source-rounded numbers tested with tolerances, no false reproduction claims |
| Policy | missing/infeasible mandate blocks; weights sum to one; bounds, currency, and reserve enforced |
| Funding | $65k illustrated cash requirement; late or insufficient funds block; liabilities not double counted; actual settlement verified or unavailable |
| Cash carry | causal dated accrual; no double counting; consistent costs/carry within paired comparisons; stale input handling |
| Portfolio | feasible solver and independent checks; PSD; no unauthorized constraint relaxation; clear objective diagnostics |
| Risk | variance share sums to 1 if variance nonzero; negative signed contribution retained; zero variance handled; factor/holdings coverage |
| FX / inflation | correct compounded conversions and currency directions, as-of CPI, no double count |
| Strategies | control and challenger matched; hurdle fails on source fixture; research never promotes itself |
| Macro | release-time/vintage joins; calibrated probabilities valid; absent inputs block activation; no future leakage |
| Validation | untouched chronological holdout protected; purge/embargo tested; costs and delayed fills; seed/reproducibility; no fabricated data |
| Approval | each missing/failed gate blocks even at score 100; no direct UI or model route to live orders |
| Accounting | self-financing, cash/position/NAV reconciliation, reject/retry, restart and existing security regressions |
| Reporting | units, source dates, status, missing evidence, PDF/export compatibility; charts derived from actual results |

Use deterministic synthetic test cases only where clearly labelled; test edge cases, not just happy paths. Preserve existing tests, registry integrity, serialization, restart recovery and execution authorization. Run full suite; report exact commands, counts and failures, not blanket assurances. If data dependencies or platform dependencies prevent running tests, record why and what remains unverified.

## 11. Deliverables and final Codex response

Make concrete code/config/test/documentation changes in the existing repository. Produce versioned policy templates (research only), requirements-to-code/test traceability, baseline and post-change comparison, reproducible command entry points, generated research report if inputs permit, and machine-readable evidence/status artifacts with explicit unknowns. Keep source reports immutable. List files changed, modules reused/extended/created, migrations or flags, numerical findings, test/lint outcomes, baseline regressions, remaining blockers, unsupported features and next prioritized tasks. Explain why any proposal was adapted or deferred. Never present an illustrative policy as optimal, validated or approved.

**Committee release disposition:** short-term funding redesign; medium-term illustrated funding mandate rejected; long-term strategic reconstruction; adaptive aggregate research only; Preservation/Balanced/Growth saved plans remain preview/unvalidated; Growth & Resilience strategic research priority; macro monitor shadow only; dynamic challengers require independent evidence; live autonomous execution not authorized.

**Start now with repository inspection and baseline tests. Implement P0 first; proceed to dependent phases when prerequisites and tests permit. Do not wait for additional instructions to perform safe research-only implementation, but do not assume authority to trade, promote strategies, overwrite user work, change legal eligibility, or access unavailable data.**
