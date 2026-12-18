# Implementation and traceability

| Dependency order | Requirement | Existing component and planned disposition |
| --- | --- | --- |
| P0 | Versioned investment policy and strategic allocations | Extend `clientmandate.py` with a separate research policy contract. NEW archetype configuration, actual policy identifiers and ranges required for a complete mandate. |
| P0 | Liability matching and cash carry | EXTEND `portfolio_mandate_checks.py` with explicit funding receipts and `ClientMandate.CashRate` with dated net accrual. REUSE legacy `funding_ladder` and `portfolio_benchmarks.cash_accruals`. |
| P0 | Independent hard gates | EXTEND `strategy_arm_protocol.py` with an evidence-required scorecard. Existing risk authorization and broker boundaries retain precedence. |
| P0 | Defensive convergence and UI | EXTEND allocation diagnostics and weekly JSON, dashboard and PDF. Preserving legacy sizing is an acceptance requirement. |
| P1 | Expected return, optimization, attribution and strategic reconstruction | REUSE `weekly_portfolios`, `blacklitterman`, `institutionalportfolio`, `growth_resilience`, `portfolio_benchmarks`, `performanceattribution` and `compare_portfolio_models`. BLOCKED for investment conclusions without completed mandates and qualified resampling, market assumptions and data. |
| P1 | Factor exposures, holdings, currency and purchasing power | EXTEND `portfolio_exposures`, `portfolio_holdings_diagnostics`, `global_market_panel` and as-of CPI methods. Full factor parity requires reviewed inputs. |
| Phase III | Macro and strategy challengers | REUSE `macrovintage`, `macro_alpha`, `macro_feature_contract`, `strategy_challenges` and `strategy_arm_protocol`. Independent trials need qualifying data and frozen definitions. |
| P2 | Institutional mandates, dynamic budgets, risk scenarios, tax and operations | EXTEND `institutionalportfolio`, `riskbudgetengine`, `global_asset_registry`, `scenarioengine`, `portfolio_workspace` and operational review. External mandates, capacity inputs and current jurisdiction determinations remain evidence dependencies. |
| Phase V | Independent validation and drift | EXTEND chronological training, purged evaluation, prospective ledger, `forecast_calibration` and `strategy_degradation`. A historical diagnostic cannot serve as a new independent holdout. |

## Remaining exit criteria

| Roadmap stage | Latest credible evidence | Exit evidence still required |
| --- | --- | --- |
| I · Foundations | Versioned policies, maturity cash ledger, cash carry and hard gates | An approved mandate, valid currency accounts and custody-settled quotes |
| II · Strategic reconstruction | Common-session Growth replay, strategic control, independent constraint checks on synthetic inputs, retrospective block intervals | Qualified group-level observations for allocation and selection attribution, full sourced inputs for the funded sleeve and independently evaluated, frozen strategic controls |
| III · Macro research | Existing point-in-time controls, dated cash/CPI and strategy contracts | Rights-cleared source expansion, release/vintage audits, frozen challenger definitions and prospective calibration evidence |
| IV · Institutional risk | Signed variance and factor decomposition, existing look-through, exact FX attribution primitive and capacity/budget reviews | Reviewed holdings, aligned local returns and FX paths, executable liquidity assumptions and dated duration/credit/counterparty exposure sources |
| V · Independent validation | Purged chronological contract, historical paired diagnostics and fail-closed scorecard | Registered trials and evaluation window, multiplicity review, adequately powered untouched results, signed independent findings |
| VI · Shadow/paper | Existing isolated execution and accounting path and research-only weekly results | Frozen candidate and shadow approval, evidenced reconciliation over the agreed monitoring window and recorded drift/recovery exercises |
| VII · Institutional readiness | Illustrative policies and versioned mandate checks | Full institution-specific ALM and spending rules, jurisdiction and eligibility evidence, operational sign-off and named committee approval |

Bootstrap intervals address serial dependence in a common, observed replay. The existing sampled-path aggregate hurdle is a separate diagnostic and retains its previous evidence gate.

## Independent validator checkpoint

- **P0.** The 11 December source-bound weekly build verifies locally. It still reports an incomplete mandate and blocked discretionary sleeve. Approved currency accounts, actual liabilities, custody dates and executable quotes remain required.
- **P1.** The adaptive aggregate still has unverified factor matching and has not cleared its paired hurdle. End-to-end funded optimization, observed selection/FX attribution and factor-matched comparison need qualified inputs and frozen reference portfolios.
- **Phase III and IV.** The four named strategy comparisons still await source-matched challenge evidence. The expanded point-in-time registry and additional challenger studies are uncompleted. Reviewed holdings, economic currency exposures, executable liquidity and complete institutional ALM are outstanding.
- **Phase V.** The local protocol power calculator reproduced the 12-window design. It has no declared dependence blocks. Assuming all 12 windows are independent and an 80% underlying win probability, 11 wins are required and power is 27.49%. Under that same illustrative alternative, 24 independent blocks is the first sample size reaching 80% power. This planning calculation is not an empirical power estimate. Obtain a defensible block plan and have independent model risk and a distinct, delegated external timestamp witness bind the design before the first eligible session. The signed-packet verifier now enforces both roles, scope, validity and the configured committee quorum.
- **Phase VI and VII.** A complete operational observation cohort, signed institutional packet, actual counsel and committee decisions, and exact-image qualification remain open. Local verification cannot confer release authority.
- **Dashboard.** Added a local research allocation editor with allocation total, available bands and illustrative cash-and-bills floor checks. Committee evidence gates are visible in the same weekly section. The editor does not quantify dated funding. The institutional dashboard, remaining charts, report expansions and exact target-image checks in the master specification remain open.
