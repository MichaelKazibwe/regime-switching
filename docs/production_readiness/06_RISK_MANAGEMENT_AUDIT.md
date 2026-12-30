# 06 — Institutional Risk Management Audit

Evidence: import-graph `grep` of the risk modules, inspection of `pilot_server.py` route
handlers, `pilot_auth.py`, `pilot_admin.py`, and the published weekly artefact. No order was
placed; execution is disabled by construction.

---

## 1. Risk engine inventory

| Layer | Module | Size | Enforced where |
|---|---|---:|---|
| Kill switch | `killswitch.py` | 738 L | imported by `productionexecutiongate.py:124` |
| Circuit breaker | `circuitbreaker.py` | — | imported by `productionexecutiongate.py:123` |
| Pre-trade gate | `pretraderiskgate.py` | 1,293 L | imported by `oms.py:92` (`PreTradeRiskGate`, `RiskDecision`) |
| Execution gate | `productionexecutiongate.py` | 1,991 L | imported by `productionpipelineintegration.py:114`, `authorizedorder.py:46`, `authorizedorderintent.py:63` |
| Risk validation | `productionriskvalidation.py` | 2,599 L | imported by `productionpipelineintegration.py:115` |
| Portfolio risk governor | `riskgovernor.py` | 1,977 L | imported by `portfoliooptimizer.py:118` (`PortfolioRiskGovernor`, `RiskGovernorAction`) |
| Risk budgets | `riskbudgetengine.py` | 2,054 L | consumed by the optimisation path |
| Drawdown / tail / stress | `drawdownrisk.py`, `drawdownforecast.py`, `stresstailrisk.py`, `stress_test_models.py`, `volatilitycorrelationstress.py`, `tailaggregation.py`, `optionsrisk.py`, `optionsriskgovernor.py`, `optionstailrisk.py`, `factorstressrisk.py`, `scenarioengine.py` | — | analysis + governor inputs |
| Audit trail | `audittrail.py` | — | `alertengine.py`, `paper_backup.py`, `paper_runtime.py`, `restartrecovery.py` |
| Emergency controls | `killswitch.py` state + `circuitbreaker.py` | — | gate inputs |

## 2. Are controls enforced by the backend or merely displayed?

**Enforced.** The evidence is structural:

1. `oms.py:92` imports `PreTradeRiskGate, RiskDecision` — the OMS cannot submit without a
   pre-trade decision object.
2. `productionexecutiongate.py:123-124` imports `CircuitBreaker` and `KillSwitch` — the gate is
   the kill-switch consumer, so a state change is not a dashboard flag.
3. `portfoliooptimizer.py:118` imports `PortfolioRiskGovernor, RiskGovernorAction` — risk
   governance sits inside the optimiser, not on the client.
4. `pilot_server.py` never constructs an order: no broker, order or execution client call appears
   in the server. Every `execution_enabled` occurrence is a literal `False` written into
   responses (`:123, :583, :733, :769, :822, :933`) or a guard that **rejects** changes:
   `:196` `or body["execution_enabled"] is not False or body["promotion_enabled"] is not False`;
   `:593` `or forecast["execution_enabled"] is not False or
   forecast["portfolio_activation_enabled"] is not False`.
5. No frontend request can raise privilege: writes are role-checked server-side
   (`/api/reallocate` rejected for `tester` at `:1088`; `/api/publications` requires `tester` for
   `generate`/`template` at `publication_service.py:117`; `/api/funding` requires `tester` at `:1015`).

**Risk-01 (P2):** "execution disabled" is expressed as *many literal `False` values* across 25+
files rather than one immutable server constant. It holds today because no path flips it.
Hardening it — a single module constant read by the gate plus a test asserting `False` — converts
an invariant-by-convention into one by construction.

## 3. Risk data controls that exist

| Control | Evidence |
|---|---|
| Data freshness gating | `/readyz` 503 when stale (`pilot_server.py:935`); stale flag propagates into publication (`publication_service.py:999-1002`) |
| Concentration caps | `maximum_asset_weight = 0.25` (`research/hybrid_portfolio.json`); **verified no breach** (max 0.1995) |
| Minimum cash | `minimum_normal_cash = 0.02` in policy |
| Drawdown control | `riskgovernor.py` + `drawdownrisk.py`; governance actions recorded |
| Pre-trade validation | `pretraderiskgate.py` (1,293 L) |
| Post-trade monitoring | `posttradeexecutionmonitor.py` (2,626 L), `reconciliationengine.py` (2,577 L) |
| Audit trail | `audittrail.py`; `audit` table in `pilot_auth.py:47-49` |
| Kill switch | `killswitch.py`; state persisted and consumed by the gate |
| Leverage limits | `_enforce_leverage_backstop` (`portfoliooptimizer.py:2035`) |
| Stress testing | `scenarioengine.py`, `stress_test_models.py`, `stresstailrisk.py`, `volatilitycorrelationstress.py` |
| Restart recovery | `restartrecovery.py`, `writer_fencing.py`, `pilot_recovery.py` |

## 4. Risk classes not covered

| Risk | Status |
|---|---|
| Counterparty / custody | **Out of scope by design** — no broker, no custody, no capital movement |
| Liquidity | Partial — square-root impact model; no depth or ADV data |
| Model risk | Covered: promotion gates, drift, challenger review, `model_review_report.py` |
| Operational risk | Partial — see Risk-02 |
| Systemic / correlation | `volatilitycorrelationstress.py`, `factorstressrisk.py` |
| FX risk | `uganda_fx.py`, `pilot/uganda-fx.js`, `/api/uganda-fx` — indicative quotes with source, timestamp, limitations |

**Risk-02 (P1) — silent operational failure is the live risk exposure today.** The dashboard is
risk-controlled, but the *operator* receives no alert when a job exits non-zero. Five launch
agents have been exiting `78` and the daily publication channel is stale; nothing surfaced that
to a human. For a platform whose outputs are gated on freshness, an unsupervised scheduler is the
dominant operational risk. `alertengine.py` (1,441 L) exists but is not wired to launchd exit
codes.

## 5. Verdict

Backend-enforced risk management is **materially stronger than typical at this maturity level**:
kill switch and circuit breaker are consumed by the execution gate, the pre-trade gate sits
inside the OMS, the risk governor sits inside the optimiser, and the server cannot place orders.
No risk control was found to be display-only. The remaining exposures are **operational**
(unsupervised jobs, stale publication) and **architectural** (the disabled-by-convention
execution constant).

