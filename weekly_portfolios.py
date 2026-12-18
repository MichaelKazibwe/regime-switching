"""Weekly, non-executable portfolio research from sealed adjusted closes."""

import argparse
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from investmentcatalog import catalogue
from portfolio_contract import extended_prices
from portfolio_benchmarks import POLICIES as REFERENCE_POLICIES, cash_accruals, cap_weights, load_cash_vintages, table_lines
from portfolio_mandate_checks import (
    aggregate_hurdle, cash_matched_reference, funding_constraint, funding_ladder, funding_options,
    joint_shock, policy_relative_recovery, purchasing_power, recovery_weeks, review_lines, sourced_joint_shock, validate_mandate_inputs,
)
from macrovintage import MacroVintageData
from strategy_arm_protocol import load_dashboard_review, strategy_status
from strategy_integrity import file_hash, fingerprint, strict_json
from strategy_receipts import atomic_json
from strategy_report import load_training_report
from strategy_training_data import usable_session
from global_market_calendar import schedule

POLICIES = {
    "short": dict(label="Short term · 3 months", weeks=13, aversion=12., equity=.35, cash=.15),
    "medium": dict(label="Medium term · 1 year", weeks=52, aversion=6., equity=.60, cash=.05),
    "long": dict(label="Long term · 3+ years", weeks=156, aversion=3., equity=.75, cash=.02),
    "aggregate": dict(label="Adaptive aggregate · multi-horizon", weeks=52, aversion=6., equity=.75, cash=.02, aggregate=True),
}
REGIONS = {"VEA": "Developed ex-US", "VWO": "Emerging markets", "EWJ": "Japan",
           "IGOV": "International government", "GLD": "Global real assets",
           "SLV": "Global real assets", "DBC": "Global real assets", "DBMF": "Global futures"}
SOURCES = ("weekly_portfolios.py", "weekly_portfolio_report.py", "tagged_pdf.py", "portfolio_mandate_checks.py", "portfolio_benchmarks.py", "investmentcatalog.py",
           "portfolio_exposures.py", "strategy_arm_protocol.py", "strategy_challenges.py", "strategy_promotion.py",
           "compare_portfolio_models.py", "research_surplus.py", "clientmandate.py", "investment_policy.py", "investment_research_p0.py", "institutional_review.py",
           "research/strategic_policy_families.json", "growth_policy_research.py", "portfolio_attribution_research.py", "growth_resilience.py",
           "research/growth_resilience_research_v1.json",
           "global_asset_registry.py", "research/global_asset_registry.json",
           "global_market_panel.py", "macro_alpha.py", "macro_feature_contract.py", "macrovintage.py",
           "portfolio_contract.py", "global_market_calendar.py", "strategy_training_data.py")


def weekly_session(now):
    """Latest fully closed trading week, including Friday holidays and early closes."""
    session = usable_session(now)
    monday = session - pd.Timedelta(days=session.weekday())
    days = schedule("XNYS", monday, monday + pd.Timedelta(days=6))
    if session != days.index[-1]:
        monday -= pd.Timedelta(days=7)
        days = schedule("XNYS", monday, monday + pd.Timedelta(days=6))
    return str(days.index[-1].date())


def observations(prices, session):
    if prices.index.has_duplicates or not prices.index.is_monotonic_increasing:
        raise ValueError("Unique sorted closes required")
    prices = prices.loc[:session]
    if (prices.empty or str(prices.index[-1].date()) != session
            or prices.index.has_duplicates or not prices.index.is_monotonic_increasing):
        raise ValueError("Unique sorted closes through the completed week required")
    cat = catalogue()
    prices = prices[[s for s in prices if s in cat and cat[s].research_enabled and not cat[s].benchmark_only]]
    if (prices.dropna() <= 0).any().any():
        raise ValueError("Positive adjusted prices required")
    # A week is labelled by its actual final observation, not a fictitious holiday close.
    ends = prices.groupby(prices.index.to_period("W-FRI")).tail(1)
    returns = ends.pct_change(fill_method=None).tail(156)
    symbols = [s for s in returns if returns[s].notna().all()]
    if len(returns) < 156 or len(symbols) < 8:
        raise ValueError("156 complete weekly returns for at least eight assets required")
    return returns[symbols], sorted(set(prices) - set(symbols))


def statistics(values):
    values = np.asarray(values)
    wealth = np.r_[1., np.cumprod(1 + values)]
    return dict(total_return=float(wealth[-1] - 1),
                annualized_volatility=float(values.std(ddof=1) * np.sqrt(52)),
                max_drawdown=float(np.min(wealth / np.maximum.accumulate(wealth) - 1)),
                worst_week=float(values.min()),
                weekly_expected_shortfall=max(0.,-float(values[values <= np.quantile(values, .05)].mean())),
                weekly_tail_mean_return=float(values[values <= np.quantile(values, .05)].mean()),
                tail_convention="Expected shortfall is a nonnegative loss; tail mean is a signed return")


def aggregate_fit(history):
    """Optimize current horizon sleeves; no designed sleeve percentages or asset count.

    The diagnostic uses today's fitted sleeves on past observations, not realized
    historical strategy returns. Causal replay refits this entire procedure at
    each origin. Cash is an explicit fourth sleeve and earns zero here.
    """
    keys = [k for k in POLICIES if k != "aggregate"]
    fitted = [allocate(history, POLICIES[k]) for k in keys]
    sleeves = np.column_stack([r[0] for r in fitted] + [np.zeros(history.shape[1])])
    cov, expected = fitted[0][1:]
    matrix = history.tail(104).to_numpy() @ sleeves
    projected_cov = sleeves.T @ cov @ sleeves
    projected_mean = sleeves.T @ expected
    def utility(mix):
        returns = matrix @ mix
        wealth = np.r_[1., np.cumprod(1 + returns)]
        loss = max(0., -float(np.sort(returns)[:max(1, int(len(returns)*.05))].mean()))
        drawdown = float(np.max(1 - wealth / np.maximum.accumulate(wealth)))
        return float(-projected_mean @ mix + 6 * mix @ projected_cov @ mix
                     + .10 * loss + .05 * drawdown + .001 * np.sum(mix**2))
    def risk_residual(mix):
        weights = sleeves @ mix
        # Normalize risky exposure so a near-cash portfolio cannot hide a
        # concentration violation inside an absolute numerical tolerance.
        weights = weights / max(float(weights.sum()), 1e-9)
        return (.35*(weights @ cov @ weights)-weights*(cov @ weights))/max(float(np.diag(cov).max()),1e-8)
    count = len(keys) + 1
    constraints = [{"type":"eq", "fun":lambda x:x.sum()-1},
                   {"type":"ineq", "fun":risk_residual}]
    initial = np.full(count, 1/count)
    # A nonsmooth objective can defeat SLSQP's line search even when the
    # individual sleeves provide feasible optimization starts.
    for seed in [initial, *np.eye(count)[:-1]]:
        fit = minimize(utility, seed, method="SLSQP",
                       bounds=[(0., 1.)]*count, constraints=constraints,
                       options=dict(maxiter=300, ftol=1e-10))
        if (fit.success and np.isfinite(fit.x).all() and abs(fit.x.sum()-1) <= 1e-7
                and min(risk_residual(fit.x)) >= -1e-9):
            break
    else:
        raise ValueError(f"Adaptive aggregate strategy solve failed: {fit.message}")
    mix = np.maximum(fit.x, 0.)
    mix /= mix.sum()
    if np.max(sleeves @ mix) < .0025:
        mix[:] = 0.
        mix[-1] = 1.
    verify_risk_concentration(sleeves @ mix, cov)
    return sleeves @ mix, cov, expected, dict(zip(keys + ["cash_reserve"], map(float, mix)))


def verify_risk_concentration(weights, covariance):
    """Independent signed Euler-share check; negative hedge shares stay signed."""
    variance = float(weights @ covariance @ weights)
    if variance > 1e-15 and np.max(weights*(covariance @ weights)/variance) > .35001:
        raise ValueError("Weekly asset risk contribution exceeds 35% safeguard")


def allocate(history, policy, *, return_estimator="uncertainty_shrink", previous_weights=None,
             turnover_penalty=.01, diagnostics=None, cash_opportunity_return=0.):
    """Constrained utility fit; momentum is a noisy estimate, not an alpha claim."""
    cat = catalogue()
    h = history.tail(104)
    if (len(h)<52 or h.shape[1]<1 or not np.isfinite(h.to_numpy()).all()
            or (h.to_numpy()<=-1).any() or h.columns.has_duplicates):
        raise ValueError("At least 52 finite weekly asset returns above -100% required")
    if not np.isfinite(cash_opportunity_return) or not -.20<=cash_opportunity_return<=.50:
        raise ValueError("Bounded annual cash opportunity rate required")
    if policy.get("aggregate"):
        if diagnostics is not None or cash_opportunity_return:
            raise ValueError("Sleeve diagnostics are defined for individual mandates")
        return aggregate_fit(history)[:3]
    cov = h.cov().to_numpy() * 52
    cov = .70 * cov + .30 * np.diag(np.diag(cov)) + np.eye(len(h.columns)) * 1e-8
    annual_mean = h.mean().to_numpy() * 52
    momentum = (1 + h.tail(26)).prod().to_numpy() ** 2 - 1
    expected = np.clip(.25 * annual_mean + .25 * momentum, -.08, .12)
    if return_estimator == 'uncertainty_shrink':
        sampling_variance=h.var(ddof=1).to_numpy()/len(h)*52**2
        expected=expected*(.03**2/(.03**2+sampling_variance))
    elif return_estimator != 'incumbent':
        raise ValueError('Declared return estimator required')
    reward=expected-cash_opportunity_return
    prior=np.zeros(len(h.columns)) if previous_weights is None else np.asarray(previous_weights,float)
    if prior.shape!=(len(h.columns),) or not np.isfinite(prior).all() or (prior<0).any() or not 0<=turnover_penalty<=.1:
        raise ValueError('Qualified prior weights and bounded turnover penalty required')
    groups = {g: np.array([cat[s].bucket == g for s in h], float)
              for g in ("equity", "credit", "real_assets", "alternative", "government")}
    caps = dict(equity=policy["equity"], credit=.15, real_assets=.25, alternative=.15, government=.80)
    registry = __import__("global_asset_registry").load_registry()
    sectors = np.array([cat[s].satellite for s in h], float)
    financials = np.array([any(k in registry.instruments[s].sector.lower() for k in ("financial", "insurance", "bank")) for s in h], float)
    international = np.array([registry.instruments[s].region not in {"us", "unknown"} and cat[s].bucket == "equity" for s in h], float)
    core = np.array([cat[s].bucket == "equity" and not cat[s].satellite for s in h], float)
    broad_floor = .50 if core.any() else 0.
    international_floor = .20 if international.any() else 0.
    satellite_cap = .25 if core.any() else policy["equity"]
    matrix=h.to_numpy()
    def utility(w):
        returns=matrix@w
        tail_ids=np.argsort(returns)[:max(1,int(len(matrix)*.05))]
        tail=float(returns[tail_ids].mean())
        wealth=np.r_[1.,np.cumprod(1+returns)]
        peaks=np.maximum.accumulate(wealth)
        worst=int(np.argmax(1-wealth/peaks))
        peak=int(np.argmax(wealth[:worst+1]))
        drawdown=float(1-wealth[worst]/wealth[peak])
        value=float(-reward@w+policy['aversion']*(w@cov@w)+.10*max(0.,-tail)
                    +.05*drawdown+.01*np.sum(w**2)
                    +(turnover_penalty*np.abs(w-prior).sum() if previous_weights is not None else 0.))
        gradient=-reward+2*policy['aversion']*(cov@w)+.02*w
        if tail<0:
            gradient-=.10*matrix[tail_ids].mean(axis=0)
        derivative=np.zeros((len(matrix)+1,len(w)))
        for i in range(worst):
            derivative[i+1]=derivative[i]*(1+returns[i])+wealth[i]*matrix[i]
        gradient-=.05*(derivative[worst]*wealth[peak]-wealth[worst]*derivative[peak])/wealth[peak]**2
        if previous_weights is not None:
            gradient+=turnover_penalty*np.sign(w-prior)
        return value,gradient
    def residual(w):
        return np.r_[1 - policy["cash"] - w.sum(),
                     [caps[g] - groups[g] @ w for g in groups],
                     satellite_cap - sectors @ w, .15 - financials @ w,
                     international @ w - international_floor * groups["equity"] @ w,
                     core @ w - broad_floor * groups["equity"] @ w]
    constraint_jac=np.vstack([-np.ones(len(h.columns)),*[-groups[g] for g in groups],-sectors,-financials,
                              international-international_floor*groups['equity'],core-broad_floor*groups['equity']])
    def constrained_residual(w):
        cw = cov @ w
        return np.r_[residual(w), (.35*(w @ cw)-w*cw)/max(float(np.diag(cov).max()),1e-8)]
    def constrained_jac(w):
        cw = cov @ w
        return np.vstack([constraint_jac, (.70*cw[None,:]-np.diag(cw)-w[:,None]*cov)/max(float(np.diag(cov).max()),1e-8)])
    def feasible(w):
        if (not np.isfinite(w).all() or np.min(w) < -1e-9 or np.max(w) > .20+1e-7
                or min(residual(w)) < -1e-7):
            return False
        try:
            verify_risk_concentration(w, cov)
        except ValueError:
            return False
        return True
    bounds = [(0., .20)] * len(h.columns)
    constraints = {"type": "ineq", "fun": constrained_residual, "jac": constrained_jac}
    solver_options = dict(maxiter=500, ftol=1e-10)
    cash = np.zeros(len(h.columns))
    # The quadratic risk constraints have zero derivative at cash. Retry
    # from nonzero weights if SLSQP cannot find a valid step from that origin.
    inverse_volatility = 1 / np.sqrt(np.diag(cov))
    retry_seeds = [prior, .25 * inverse_volatility / inverse_volatility.sum(),
                   np.full(len(h.columns), .25 / len(h.columns))]
    weights = None
    failures = []
    for seed in [cash, *retry_seeds]:
        if failures and not np.any(seed):
            continue
        fit = minimize(utility, seed, method="SLSQP", jac=True, bounds=bounds,
                       constraints=constraints, options=solver_options)
        candidate = np.asarray(fit.x, float)
        # Near-zero solutions can have arbitrary relative risk shares.
        if (fit.success and np.isfinite(candidate).all() and np.min(candidate) >= -1e-9
                and not (candidate >= .0025).any()):
            candidate = cash
        if fit.success and feasible(candidate):
            weights = candidate
            break
        failures.append(str(fit.message) if not fit.success else "independent feasibility check failed")
    if weights is None:
        raise ValueError(f"Constrained allocation failed: {'; '.join(failures)}")
    weights = np.maximum(weights, 0.)
    # Re-solve on the selected support, rather than renormalizing and breaking
    # diversification constraints. Unselected capital remains available to cash.
    selected = weights >= .0025
    if not selected.any():
        weights = np.zeros_like(weights)
    elif not selected.all():
        sparse = minimize(utility, weights * selected, method="SLSQP", jac=True,
            bounds=[(0., .20 if use else 0.) for use in selected],
            constraints=constraints, options=solver_options)
        if sparse.success and feasible(sparse.x):
            weights = np.maximum(sparse.x, 0.)
        # Sparsity is optional. Keep the independently feasible dense optimum
        # if reducing its support fails; never relax portfolio constraints.
    trimmed = weights.copy()
    trimmed[trimmed < 1e-7] = 0
    if feasible(trimmed):
        weights = trimmed
    if not feasible(weights):
        raise ValueError("Final allocation failed independent feasibility check")
    if diagnostics is not None:
        w=weights
        modeled_returns=matrix@w
        annual_variance=float(w@cov@w)
        tail=max(0.,-float(np.sort(modeled_returns)[:max(1,int(len(matrix)*.05))].mean()))
        wealth=np.r_[1.,np.cumprod(1+modeled_returns)]
        max_drawdown=float(np.max(1-wealth/np.maximum.accumulate(wealth)))
        constraints_by_name=["cash_floor", *[f"{g}_cap" for g in groups],
                             "satellite_cap","financial_cap","ex_us_equity_floor","broad_equity_floor"]
        diagnostics.update(
            feasible=True, solver="SLSQP", solver_message=str(fit.message), solver_ftol=solver_options["ftol"],
            feasibility_tolerance=1e-7, earlier_solver_failures=failures, covariance_min_eigenvalue=float(np.linalg.eigvalsh(cov).min()),
            estimator=return_estimator, eligible_symbols=list(h.columns), sample_weeks=len(h),
            objective_units="Utility combines annual return and variance, weekly tail loss and multieweek drawdown",
            objective_terms=dict(risky_return_reward=float(expected@w),cash_opportunity_cost=float(cash_opportunity_return*w.sum()),
                                 variance_penalty=float(policy["aversion"]*annual_variance),weekly_tail_penalty=.10*tail,
                                 path_drawdown_penalty=.05*max_drawdown,concentration_penalty=.01*float(w@w),
                                 risky_turnover_penalty=float(turnover_penalty*np.abs(w-prior).sum()) if previous_weights is not None else 0.),
            objective_cost=utility(w)[0], cash=float(1-w.sum()),equity=float(groups["equity"]@w),
            annual_volatility=float(np.sqrt(annual_variance)), estimated_risky_returns=dict(zip(h.columns,map(float,expected))),
            raw_return_momentum_mix=dict(zip(h.columns,map(float,np.clip(.25*annual_mean+.25*momentum,-.08,.12)))),
            constraint_slack=dict(zip(constraints_by_name,map(float,residual(w)))),
            weight_caps=[symbol for symbol,value in zip(h.columns,w) if value>=.20-1e-7],
            cap_utilization=dict(zip(h.columns,map(float,w/.20))),
            signed_variance_shares=dict(zip(h.columns,map(float,w*(cov@w)/annual_variance))) if annual_variance>1e-15 else None,
            risky_weights=dict(zip(h.columns,map(float,w))))
    return weights, cov, expected


def replay(history, policy, fixed=None, *, cash_returns=None, return_path=None):
    """Expanding causal origins; subsequent weekly close fills, no in-sample backtest."""
    assets, cash, nav, values, turnover = np.zeros(history.shape[1]), 1., 1., [], 0.
    pending = None
    invested_pnl = interest = costs = 0.
    opening_cash = []
    for i in range(104, len(history)):
        opening_cash.append(cash/nav)
        asset_start = assets.sum()
        accrual = cash * cash_returns[history.index[i]] if cash_returns is not None else 0.
        cash += accrual
        interest += accrual
        assets *= 1 + history.iloc[i].to_numpy()
        invested_pnl += assets.sum() - asset_start
        pre = cash + assets.sum()
        if pending is not None:
            # Solve the actual self-financing fee on risky dollars traded.
            post = pre
            for _ in range(30):
                post = pre - .0015 * np.abs(pending * post - assets).sum()
            costs += pre-post
            turnover += float(np.abs(pending * post - assets).sum())
            assets, cash = pending * post, (1 - pending.sum()) * post
        else:
            post = pre
        values.append(float(post / nav - 1))
        nav = post
        # Decision uses closes available now, fills only next week's close.
        observed = history.iloc[:i + 1]
        if fixed is None:
            pending = allocate(observed, policy, previous_weights=assets/post if post > 0 else None)[0]
        else:
            pending = fixed(observed) if callable(fixed) else fixed
    if not np.isclose(nav-1, invested_pnl+interest-costs, atol=1e-10, rtol=0.):
        raise ValueError("Weekly replay P&L does not reconcile")
    if return_path is not None:
        return_path.extend(values)
    return dict(**statistics(values), **recovery_weeks(values), weeks=len(values),
                invested_pnl=float(invested_pnl),cash_interest=float(interest),trading_costs=float(costs),
                mean_opening_cash=float(np.mean(opening_cash)), risky_dollars_traded_per_initial_dollar=turnover,
                timing="Weekly decisions filled at the following weekly close; 15 bps risky turnover",
                note="Historical research replay; policy constants were not selected on a separate holdout")


def projections(history, weights, seed=187, *, fee=.0015, funding_target=None, entry_delay_weeks=0, terminal_paths=None, funding_weeks=52, drawdown_limit=.10, rebalance_band=0., cash_weekly_returns=None):
    if type(entry_delay_weeks) is not int or not 0 <= entry_delay_weeks < 4:
        raise ValueError("Illustrative entry delay must be zero to three weeks")
    if not 1 <= funding_weeks <= 156 or not 0 <= rebalance_band <= 1:
        raise ValueError("Invalid funding horizon or rebalance band")
    if funding_target is not None and (not np.isfinite(funding_target) or funding_target<=0):
        raise ValueError("Positive funding target required")
    if cash_weekly_returns is not None:
        cash_weekly_returns=np.asarray(cash_weekly_returns,float)
        if cash_weekly_returns.shape!=(156,) or not np.isfinite(cash_weekly_returns).all() or np.any(cash_weekly_returns<=-1):
            raise ValueError("156 finite weekly cash returns greater than -100% required")
    rng = np.random.default_rng(seed)
    matrix = history.to_numpy()
    starts = rng.integers(0, len(matrix) - 3, size=(1000, 39))
    ids = (starts[..., None] + np.arange(4)).reshape(1000, 156)
    sampled = matrix[ids]
    invested = weights.sum() if entry_delay_weeks == 0 else 0.
    entry_weights = weights if entry_delay_weeks == 0 else np.zeros_like(weights)
    assets = np.tile(entry_weights, (1000, 1)) / (1 + fee * invested)
    cash = np.full(1000, (1 - invested) / (1 + fee * invested))
    turnover = np.full(1000, invested / (1 + fee * invested))
    peak = np.ones(1000)
    drawdown = np.zeros(1000)
    result = {}
    for i in range(funding_weeks if funding_target is not None else 156):
        if cash_weekly_returns is not None:
            cash *= 1 + cash_weekly_returns[i]
        if i + 1 < entry_delay_weeks:
            continue
        assets *= 1 + sampled[:, i, :]
        before = cash + assets.sum(axis=1)
        trade = (np.abs(before[:, None]*weights-assets).sum(axis=1) > rebalance_band*before
                 if rebalance_band else np.ones(len(before), dtype=bool))
        if i+1 == entry_delay_weeks:
            trade[:] = True
        nav = before.copy()
        for _ in range(12):
            nav[trade] = before[trade] - fee * np.abs(nav[trade, None] * weights - assets[trade]).sum(axis=1)
        turnover[trade] += np.abs(nav[trade,None]*weights-assets[trade]).sum(axis=1)
        assets[trade], cash[trade] = nav[trade,None]*weights, nav[trade]*(1-weights.sum())
        peak = np.maximum(peak, nav)
        drawdown = np.minimum(drawdown, nav / peak - 1)
        if i + 1 in (4, 13, 52, 156, funding_weeks):
            result[str(i + 1)] = dict(weeks=i + 1, p05_return=float(np.quantile(nav - 1, .05)),
                median_return=float(np.median(nav - 1)), p95_return=float(np.quantile(nav - 1, .95)),
                loss_frequency=float(np.mean(nav < 1)), loss_10_frequency=float(np.mean(nav < .9)),
                p95_drawdown=float(np.quantile(-drawdown, .95)))
            if terminal_paths is not None and i + 1 == 52:
                terminal_paths.append(nav.copy())
            if funding_target is not None and i + 1 == funding_weeks:
                gaps = np.maximum(0., funding_target - nav)
                result[str(funding_weeks)]["funding_shortfall"] = dict(
                    target=funding_target, frequency=float(np.mean(gaps > 0)), average=float(gaps.mean()),
                    terminal_funding_ratios=dict(zip(("p05","p50","p95"),map(float,np.quantile(nav/funding_target,[.05,.50,.95])))),
                    average_when_short=float(gaps[gaps>0].mean()) if (gaps>0).any() else None,
                    drawdown_limit=drawdown_limit, drawdown_limit_breach=float(np.mean(-drawdown>drawdown_limit)),
                    p95_drawdown=float(np.quantile(-drawdown,.95)),
                    median_turnover=float(np.median(turnover)))
    return result


def build(prices, session, *, cash_vintages=None, inflation_vintages=None, mandate_inputs=None,
          include_foundations=False, shadow_inputs=None):
    mandate_inputs = validate_mandate_inputs(mandate_inputs, session)
    cat = catalogue()
    history, excluded = observations(prices, session)
    candidates = {}
    baseline_weights = np.array([.60 if s == "SPY" else .40 if s == "IEF" else 0. for s in history])
    baseline = replay(history, POLICIES["medium"], fixed=baseline_weights) if np.isclose(baseline_weights.sum(), 1.) else dict(
        status="UNAVAILABLE_REFERENCE_COMPONENTS", total_return=None, max_drawdown=None,
        reason="The optional declared SPY/IEF reference is outside this observed universe")
    cash_returns, cash_evidence = cash_accruals(history.index[103:], cash_vintages) if cash_vintages is not None else ({},[])
    cash_complete = len(cash_returns) == len(history.index[104:])
    current_sleeves = []
    for key, policy in POLICIES.items():
        weights, cov, expected = allocate(history, policy)
        variance = float(weights @ cov @ weights)
        contributions = weights * (cov @ weights) / variance if variance > 0 else weights * 0
        rows = []
        for i, symbol in enumerate(history):
            if weights[i] <= 0:
                continue
            h = history[symbol]
            momentum = float((1 + h.tail(26)).prod() - 1)
            vol = float(h.tail(104).std() * np.sqrt(52))
            rows.append(dict(symbol=symbol, weight=float(weights[i]), risk_share=float(contributions[i]),
                bucket=cat[symbol].bucket, region=REGIONS.get(symbol, cat[symbol].region),
                momentum_26w=momentum, annualized_volatility=vol, utility_return_estimate=float(expected[i]),
                justification=f"26-week adjusted return {momentum:.1%}; annualized weekly volatility {vol:.1%}. "
                f"Constrained allocation balances estimated growth, covariance and historical tail losses; "
                f"signed variance share {contributions[i]:.1%}."))
        cash = float(1 - weights.sum())
        rows.append(dict(symbol="USD_CASH", weight=cash, risk_share=0., bucket="cash", region="USD cash",
                         justification="Residual cash lowers modelled volatility; zero interest assumed; inflation loss remains possible."))
        mix = history.to_numpy() @ weights
        rolling = pd.Series(1 + mix).rolling(13).apply(np.prod, raw=True) - 1
        worst = int(np.nanargmin(rolling))
        groups = {g: sum(r["weight"] for r in rows if r["bucket"] == g) for g in sorted({r["bucket"] for r in rows})}
        regions = {g: sum(r["weight"] for r in rows if r["region"] == g) for g in sorted({r["region"] for r in rows})}
        shock_masks = {
            "Growth slowdown": dict(equity=-.30, government=.05, credit=-.12, real_assets=-.12, alternative=0., cash=0.),
            "Inflation and rate shock": dict(equity=-.15, government=-.15, credit=-.12, real_assets=.10, alternative=0., cash=0.),
            "Liquidity crisis": dict(equity=-.40, government=-.05, credit=-.20, real_assets=-.20, alternative=-.10, cash=0.),
        }
        candidates[key] = dict(policy=policy, allocations=sorted(rows, key=lambda r: -r["weight"]),
            allocation_mode="CURRENT_MARKET_OPTIMIZED", asset_count=int(np.count_nonzero(weights)),
            group_weights=groups, exposure_labels=regions,
            estimated_volatility=float(np.sqrt(variance)), effective_holdings=float(1 / sum(r["weight"]**2 for r in rows)),
            replay=replay(history, policy), baseline_60_40=baseline, projections=projections(history, weights),
            historical_static_stress=dict(return_13w=float(rolling.iloc[worst]),
                end=str(history.index[worst].date()), note="Worst overlapping observed 13-week block for today's fixed weights, before fees; not a held-out result"),
            declared_shocks={label: sum(r["weight"] * shocks[r["bucket"]] for r in rows) for label, shocks in shock_masks.items()})
        if key != "aggregate":
            current_sleeves.append(weights)
        review = dict(status="ILLUSTRATIVE_RESEARCH", execution_enabled=False)
        if key == "short":
            opening = cash*100000
            reserve = 5000.
            ladder = funding_ladder(session,max(0.,opening-reserve),
                                    [(2,15000),(6,20000),(13,25000)],.03,settlement_sessions=2)
            review.update(method="Illustrative USD 100,000 account with USD 5,000 kept immediately available. "
                         "Bills assume 3% net yield and maturity two NYSE sessions before payment as a settlement proxy. "
                         "Funding gaps block this illustrated mandate review before further risky allocation.",
                         ladder=ladder,
                         funding_gate={name:funding_constraint(opening,reserve,ladder,key)
                                       for name,key in (("cash","cash_shortfall"),("ladder","bill_shortfall"))})
            required = review["funding_gate"]["ladder"]["minimum_opening_cash"]
            review["illustrated_funding_status"] = ("COVERED_UNDER_ASSUMPTIONS" if opening >= required else "FUNDING_GAP")
            review["maximum_illustrative_risky_weight"] = max(0.,1-required/100000.)
        elif key == "medium":
            medium = mandate_inputs["medium"]
            initial, liability, weeks = (medium[k] for k in ("capital","payment","weeks"))
            target = liability / initial
            reference_risk = float(np.sqrt(max(0., baseline_weights @ cov @ baseline_weights)))
            ref = baseline_weights * min(1., np.sqrt(variance)/reference_risk) if reference_risk else baseline_weights * 0
            reference_available = bool(np.isclose(baseline_weights.sum(), 1.) and reference_risk > 0
                                       and np.sqrt(variance) <= reference_risk*1.10)
            def funding_case(w,bps,delay):
                return projections(history,w,fee=bps/10000,funding_target=target,funding_weeks=weeks,
                                   drawdown_limit=medium["drawdown_limit"],entry_delay_weeks=delay)[str(weeks)]["funding_shortfall"]
            liability_ref = np.array([float(symbol=="SGOV") for symbol in history])
            review.update(method=f"{medium['basis']} USD {liability:,.2f} payment due {medium['payment_date']} "
                         f"on USD {initial:,.2f} starting capital. Test {weeks} complete weeks by the due date. "
                         "The 60/40 reference is volatility-scaled without borrowing. A Treasury-bill fund is a market proxy; "
                         "an actual liability match requires priced securities timed to settle before the due date.",
                         funding_inputs=medium,
                         cases=[dict(fee_bps=bps,entry_delay_weeks=delay,candidate=funding_case(weights,bps,delay),
                                     reference=funding_case(ref,bps,delay) if reference_available else None,
                                     treasury_proxy=funding_case(liability_ref,bps,delay) if liability_ref.any() else None)
                                for bps,delay in ((15,0),(40,0),(40,1))])
            sizing = [dict(risk_scale=scale,**funding_case(weights*scale,40,1))
                      for scale in (0.,.25,.50,.75,1.)]
            feasible = [row for row in sizing if row["p95_drawdown"] <= medium["drawdown_limit"]]
            review["goal_sizing"] = dict(arms=sizing,selected=min(feasible,key=lambda row:
                (row["average"],row["frequency"],row["risk_scale"])) if feasible else None,
                rule="Minimum average modeled shortfall subject to 95th-percentile drawdown limit; reduce risky sleeve proportionally.")
            conservative = projections(history,weights,fee=.004,entry_delay_weeks=1)
            tested = {h:conservative[str(h)]["p05_return"] for h in (52,156) if h > weeks}
            tested[weeks] = projections(history,weights,fee=.004,funding_target=target,funding_weeks=weeks,
                                         entry_delay_weeks=1)[str(weeks)]["p05_return"]
            review["funding_options"] = funding_options(initial,liability,tested,deadline_weeks=weeks)
        elif key == "long":
            review.update(method="Combined equity, rates, credit and liquidity bucket shock plus a 10% adverse USD translation sensitivity "
                         "on labelled foreign mandates. Actual FX, duration and holdings look-through remain unverified. "
                         "Recovery measures use historical weekly closes.",
                         joint=joint_shock(rows), factor_limits=mandate_inputs["long"],
                         recovery={key: candidates["long"]["replay"][key] for key in
                                   ("longest_underwater_weeks","current_underwater_weeks")})
        else:
            controls = mandate_inputs["aggregate"]
            approved_mix = controls["fixed_sleeve_mix"]
            equal = np.mean(current_sleeves,axis=0)
            fixed_mix = np.asarray(approved_mix) @ current_sleeves if approved_mix is not None else equal
            ref, match = cash_matched_reference(weights, fixed_mix, cov)
            equal_ref, _ = cash_matched_reference(weights,equal,cov)
            cases = []
            minimum_edge = .005
            if match["cash_matched"] and match["volatility_matched"]:
                for bps in (15,40):
                    candidate_paths, reference_paths = [], []
                    opts = dict(fee=bps/10000,funding_target=1.,rebalance_band=controls["rebalance_band"])
                    candidate = projections(history,weights,terminal_paths=candidate_paths,**opts)["52"]
                    control = projections(history,ref,terminal_paths=reference_paths,**opts)["52"]
                    equal_control = projections(history,equal_ref,**opts)["52"] if approved_mix is not None else None
                    cases.append(dict(fee_bps=bps,candidate=candidate,reference=control,equal_reference=equal_control,
                        drawdown_delta=candidate["p95_drawdown"]-control["p95_drawdown"],
                        hurdle=aggregate_hurdle(candidate_paths[0],reference_paths[0],minimum_edge)))
            review.update(method=("Entered fixed sleeve mix" if approved_mix is not None else "Equal-sleeve diagnostic; no fixed mandate mix supplied")+
                         f". Both arms match initial cash and trade when risky turnover exceeds a {controls['rebalance_band']:.1%} "
                         "band, with zero modeled cash interest in the matched scenarios. Proposed net hurdle is 0.50 percentage points.",
                         risk_match=match,factor_match="UNVERIFIED",cases=cases,minimum_edge=minimum_edge,controls=controls,
                         reference_risky_weights={symbol:float(w) for symbol,w in zip(history,ref) if w>0} if ref is not None else {},
                         qualifies_for_change=False,
                         clears_hurdle=bool(cases and all(case["hurdle"]["meets"] for case in cases)))
        review["display_lines"] = review_lines(key, review)
        candidates[key]["mandate_checks"] = review
        label, components, cap = REFERENCE_POLICIES[key]
        if components is None:
            def reference(observed):
                return np.mean([allocate(observed,POLICIES[horizon])[0]
                                for horizon in ("short","medium","long")],axis=0)
        elif set(components) <= set(history):
            fixed_weights = np.array([components.get(symbol,0.) for symbol in history])
            def reference(observed):
                return fixed_weights
        else:
            reference = None

        def controlled(observed):
            return cap_weights(observed, reference(observed), cap)

        arms = [("Candidate", None), ("USD cash proxy", np.zeros(history.shape[1])),
                (label, reference), (f"{label} · {cap:.0%} volatility cap", controlled if reference else None)]
        reference_rows = []
        relative_paths = {0:[],2:[]}
        for index,(name,allocation) in enumerate(arms):
            if not cash_complete or (index >= 2 and allocation is None):
                reason = "incomplete dated cash observations" if not cash_complete else "reference instrument unavailable"
                reference_rows.append(dict(label=name,status="UNAVAILABLE",reason=reason))
                continue
            result = replay(history, policy, fixed=allocation, cash_returns=cash_returns,
                            return_path=relative_paths.get(index) if key == "long" else None)
            reference_rows.append(dict(label=name,status="HISTORICAL_DIAGNOSTIC",result=result))
        candidates[key]["mandate_benchmarks"] = dict(
            method="Matched weekly replay. Uninvested dollars accrue using prior-close DGS3MO, simple ACT/365, "
                   "with no rate carried past seven days. Treasury quotes are a research proxy for cash yield. "
                   "Cash-only proxy, policy reference and trailing-26-week risk-capped policy share next-close timing "
                   "and 15 bps risky turnover. The cap is a sizing rule and does not guarantee realized volatility.",
            rows=reference_rows, display_lines=list(table_lines(reference_rows)),
            cash_status="DATED_TREASURY_PROXY" if cash_complete else "INSUFFICIENT_DATED_CASH_EVIDENCE",
        )
        if key == "long":
            candidate_replay, policy_replay = reference_rows[0], reference_rows[2]
            real_review = dict(status="UNAVAILABLE", reason="Dated purchasing-power inputs or policy replay unavailable")
            if inflation_vintages is not None and all(row["status"]=="HISTORICAL_DIAGNOSTIC" for row in (candidate_replay,policy_replay)):
                endpoints = []
                for endpoint in (history.index[103], history.index[-1]):
                    cutoff = endpoint.tz_localize("America/New_York")+pd.Timedelta(hours=16)
                    month = (endpoint.to_period("M")-3).start_time
                    known = inflation_vintages.as_of(cutoff)
                    value = known.get(month)
                    if value is not None and np.isfinite(value) and value > 0:
                        endpoints.append(dict(cutoff=cutoff.isoformat(),observation=str(month.date()),cpi=float(value)))
                if len(endpoints)==2:
                    real_review = dict(status="HISTORICAL_CPI_COMPARISON",cpi_basis=endpoints,observation_lag_months=3,
                        candidate_real_return=purchasing_power(candidate_replay["result"]["total_return"],*(x["cpi"] for x in endpoints)),
                        policy_real_return=purchasing_power(policy_replay["result"]["total_return"],*(x["cpi"] for x in endpoints)),
                        candidate_underwater_weeks=candidate_replay["result"]["longest_underwater_weeks"],
                        policy_underwater_weeks=policy_replay["result"]["longest_underwater_weeks"])
            review["policy_relative_recovery"] = (policy_relative_recovery(relative_paths[0],relative_paths[2])
                                                   if relative_paths[0] and relative_paths[2] else None)
            review["purchasing_power"] = real_review
            review["display_lines"] = review_lines(key, review)
        if key == "aggregate":
            candidates[key]["strategy_mix"] = aggregate_fit(history)[3]
            candidates[key]["strategy_note"] = "Data-optimized combination of current short, medium and long horizon sleeves plus cash; sleeve returns are current-weight historical diagnostics, not historical strategy track records."
    result = dict(schema_version=1, status="REVIEW_REQUIRED", market_session=session,
        generated_at=datetime.now(timezone.utc).isoformat(), execution_enabled=False, promotion_enabled=False,
        candidates=candidates, benchmark_cash_observations=cash_evidence, eligible_symbols=list(history), excluded_insufficient_history=excluded,
        weekly_observations=len(history), first_week=str(history.index[0].date()),
        methodology="Long-only portfolios from the registry-qualified, USD-valued research universe. 20% asset cap; horizon-specific equity/cash limits; "
        "Satellite exposure capped at 25% when broad funds are available, financial-sector exposure at 15%; "
        "at least half of equity in broad funds and one fifth in ex-US exposures when those categories are available. "
        "Asset roles and regions resolve from registry metadata. These are declared constraints, not country look-through. "
        "All horizon target weights are refitted from current completed weekly closes; fixed limits are safeguards, not target allocations. "
        "104-week covariance with 30% diagonal shrinkage; clipped mean/momentum estimates shrunk by sampling uncertainty; weekly tail-loss, drawdown and concentration penalties. "
        "A 35% maximum positive signed asset variance share is independently checked for each horizon and the aggregate. "
        "Positions below a 0.25% preferred selection threshold are removed only when the reduced support can be solved and independently verified; otherwise the feasible dense optimum is retained. Holding counts can vary. "
        "The adaptive aggregate optimizes short/medium/long sleeve proportions and a cash sleeve from current data, with no preset strategy percentages. "
        "Monthly=4, quarterly=13, annual=52 weeks. 1,000 joint 4-week observed-block paths, fixed current target weights, "
        "weekly self-financing rebalancing at 15 bps risky turnover, zero cash yield, no tax or FX conversion fees.",
        limitations=["Research candidates, not globally optimal or approved allocations. Client review required.",
            "Resampled projections are uncalibrated conditional scenarios, not reliable market predictions.",
            "Weekly drawdowns miss intraweek losses. Future losses can exceed every displayed stress or quantile.",
            "Universe survivorship, short history, parameter choices, currency exposure and overlapping holdings may bias results.",
            "Geographic labels describe registered exposure mandates or issuer locations, not verified country look-through. US listings do not imply US-only underlying holdings.",
            "Historical replay is causal but has no untouched policy-selection holdout; no demonstrated forecasting advantage.",
            "Full-input macro activation remains gated; the separate partial-input research monitor never overrides these allocations."])

    if include_foundations:
        from investment_research_p0 import build_foundations
        result["investment_foundations"] = build_foundations(history,candidates,cash_vintages,
                                                              shadow_inputs=shadow_inputs)
    return result


def verify(root):
    root = Path(root)
    manifest = strict_json(root / "manifest.json")
    if manifest.get("schema_version") != 1 or set(manifest["source_hashes"]) != set(SOURCES):
        raise ValueError("Complete weekly source manifest required")
    if set(manifest["files"]) != {"recommendations.json", "dashboard-report.pdf"}:
        raise ValueError("Unexpected weekly artifact set")
    for name, digest in manifest["files"].items():
        if (root / name).is_symlink() or file_hash(root / name) != digest:
            raise ValueError("Weekly artifact checksum mismatch")
    for name, digest in manifest["source_hashes"].items():
        if file_hash(name) != digest:
            raise ValueError("Weekly source mismatch")
    data = strict_json(root / "recommendations.json")
    if (data.get("schema_version") != 1 or data.get("status") != "REVIEW_REQUIRED"
            or fingerprint({k: v for k, v in data.items() if k != "research_id"}) != data["research_id"]):
        raise ValueError("Weekly research identity mismatch")
    if data["execution_enabled"] is not False or data["promotion_enabled"] is not False:
        raise ValueError("Weekly portfolios must remain review-only")
    if set(data["candidates"]) != set(POLICIES):
        raise ValueError("All declared holding periods required")
    for candidate in data["candidates"].values():
        rows = candidate["allocations"]
        if (any(not np.isfinite(r["weight"]) or r["weight"] < 0 for r in rows)
                or not np.isclose(sum(r["weight"] for r in rows), 1., atol=1e-8)
                or any(not np.isfinite(r["risk_share"]) for r in rows)
                or not np.isclose(sum(r["risk_share"] for r in rows),
                                  0. if candidate.get("estimated_volatility") == 0 else 1., atol=1e-7)):
            raise ValueError("Weekly capital and risk must reconcile")
    return data


def published(root):
    root = Path(root)
    pointer = strict_json(root / "latest.json")
    revision = pointer["research_id"]
    if not isinstance(revision, str) or len(revision) != 64 or any(c not in "0123456789abcdef" for c in revision):
        raise ValueError("Invalid weekly research revision")
    directory = root / revision
    if directory.is_symlink():
        raise ValueError("Symlink weekly release rejected")
    data = verify(directory)
    if data["research_id"] != revision:
        raise ValueError("Weekly revision identity mismatch")
    return directory, data


def run(bundle, output, now=None, *, lookthrough_root=None, mandate_inputs=None, strategy_evidence=None, shadow_policy=None, strategic_research=False):
    from weekly_portfolio_report import report_pdf
    bundle, output = Path(bundle), Path(output)
    b = strict_json(bundle)
    report = load_training_report(b["training_report"])
    if not report["current_numerical_source_match"]:
        raise ValueError("Current source-matched training required")
    session = weekly_session(now or datetime.now(timezone.utc))
    prices = extended_prices(b["capture"], b["benchmark_extension"])
    capture_path = Path(b["capture"])
    capture = strict_json(capture_path)
    macro_path = capture_path.parent / "macro-manifest.json"
    if file_hash(macro_path) != capture["files"][macro_path.name]:
        raise ValueError("Cash-rate vintage manifest mismatch")
    cash_vintages = load_cash_vintages(capture, strict_json(macro_path), capture_path.parent)
    cpi_path = capture_path.parent/"CPIAUCSL.csv"
    cpi_hash = capture["files"].get(cpi_path.name)
    inflation = MacroVintageData.from_csv(cpi_path,expected_sha256=cpi_hash) if cpi_hash else None
    shadow = strict_json(shadow_policy) if shadow_policy is not None else None
    if shadow is not None:
        from clientmandate import aware_time
        if aware_time(shadow["as_of"]) > (now or datetime.now(timezone.utc)):
            raise ValueError("Shadow mandate inputs are dated after the publication cutoff")
    data = build(prices, session, cash_vintages=cash_vintages, inflation_vintages=inflation,
                 mandate_inputs=strict_json(mandate_inputs) if mandate_inputs is not None else None,
                 include_foundations=True, shadow_inputs=shadow)
    if lookthrough_root is not None:
        from portfolio_exposures import reviewed_evidence, assess_exposures
        cutoff = now or datetime.now(timezone.utc)
        evidence = reviewed_evidence(lookthrough_root, cutoff)
        for horizon, candidate in data["candidates"].items():
            candidate["economic_exposures"] = assess_exposures(
                {r["symbol"]:r["weight"] for r in candidate["allocations"]},
                evidence["records"], cutoff.date(), limits=evidence["limits"],
                minimum_coverage=evidence["minimum_coverage"], max_age_days=evidence["max_age_days"])
            candidate["economic_exposures"]["evidence_cutoff"] = evidence["cutoff"]
            candidate["economic_exposures"]["policy_role"] = "POST_OPTIMIZATION_REVIEW_NOT_EXECUTION_APPROVAL"
            if horizon == "long":
                review = candidate["mandate_checks"]
                review["sourced_joint_stress"] = sourced_joint_shock(
                    {r["symbol"]:r["weight"] for r in candidate["allocations"]}, evidence, candidate["economic_exposures"], review["factor_limits"])
                review["lookthrough_concentration"] = {key:candidate["economic_exposures"][key]
                    for key in ("status","covered_risky_fraction","breaches")}
                review["display_lines"] = review_lines(horizon,review)
            if horizon == "aggregate":
                review = candidate["mandate_checks"]
                reference = review["reference_risky_weights"]
                tolerances = review["controls"]["factor_tolerances"]
                if reference and tolerances and review["controls"]["fixed_sleeve_mix"] is not None:
                    reference_exposure = assess_exposures(reference,evidence["records"],cutoff.date(),
                        limits=evidence["limits"], minimum_coverage=evidence["minimum_coverage"],
                        max_age_days=evidence["max_age_days"])
                    exposures = [
                        sourced_joint_shock(weights,evidence,coverage) for weights,coverage in (
                            ({r["symbol"]:r["weight"] for r in candidate["allocations"]},candidate["economic_exposures"]),
                            (reference,reference_exposure))]
                    if all(row["status"]=="REVIEWED_INPUT_STRESS" for row in exposures):
                        differences = {name:abs(exposures[0]["factors"][name]-exposures[1]["factors"][name])
                                       for name in tolerances}
                        review["factor_differences"] = differences
                        review["factor_match"] = ("WITHIN_ENTERED_TOLERANCES" if all(
                            differences[name] <= limit+1e-10 for name,limit in tolerances.items()) else "OUTSIDE_ENTERED_TOLERANCES")
                review["display_lines"] = review_lines(horizon,review)
        data["holdings_evidence"] = {k:v for k,v in evidence.items() if k != "records"}
    if strategic_research:
        from growth_policy_research import growth_comparison
        data["growth_policy_research"] = growth_comparison(prices.loc[:session],
            cash_vintages=cash_vintages,inflation_vintages=inflation)
    from strategy_dashboard_server import read_payload
    from strategy_integrity import verify_seal
    pointer = strict_json("var/dashboard-live/latest.json")
    document = Path(pointer["document"])
    if file_hash(document) != pointer["document_sha256"]:
        raise ValueError("Dashboard document checksum mismatch")
    dashboard = read_payload(document)
    verify_seal(document, dashboard)
    data["dashboard_context"] = dict(market_session=dashboard["training"]["market_session"],
        document_sha256=file_hash(document), training_status=dashboard["training"]["status"],
        macro_available=dashboard["training"]["latest_macro_available"],
        plans=[dict(title=p["title"], status=p["qualification"]["status"],
                    weights=p["allocation"]["weights"], volatility=p["allocation"]["planning_annual_volatility"],
                    expected_return=p["allocation"]["planning_expected_annual_return"],
                    limitations=p["limitations"]) for p in dashboard["plans"]],
        growth={k: dashboard["growth_resilience"][k] for k in ("name", "status", "weights", "metrics", "start", "end", "limitations")},
        dynamic_status=dashboard.get("dynamic_portfolio", {}).get("snapshot", {}).get("status", "UNAVAILABLE"),
        engine_status=dashboard.get("return_engines", {}).get("status", "UNAVAILABLE"))
    from macro_alpha import build as macro_build
    data['macro_alpha_monitor'] = macro_build(b['capture'], b['training_report'])
    data["input_evidence"] = dict(bundle_sha256=file_hash(bundle), capture_sha256=file_hash(b["capture"]),
                                  training_sha256=file_hash(b["training_report"]))
    if shadow_policy is not None:
        data["input_evidence"]["shadow_policy_sha256"] = file_hash(shadow_policy)
    if strategy_evidence is not None:
        evidence = strict_json(strategy_evidence)
        data["strategy_controls"] = load_dashboard_review(evidence,session,b["capture"],b["training_report"])
        data["input_evidence"]["strategy_challenge_sha256"] = file_hash(strategy_evidence)
    else:
        data["strategy_controls"] = strategy_status()
    data["research_id"] = fingerprint(data)
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    atomic_json(output / "recommendations.json", data)
    report_pdf(data, output / "dashboard-report.pdf")
    atomic_json(output / "manifest.json", dict(schema_version=1,
        files={n: file_hash(output / n) for n in ("recommendations.json", "dashboard-report.pdf")},
        source_hashes={n: file_hash(n) for n in SOURCES}))
    verify(output)
    if now is None and not strict_json(b['capture']).get('synthetic_fixture'):
        from forecast_coverage import issue
        issue(data, Path('var/forecast-coverage'))
    return data["research_id"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--lookthrough-root", type=Path)
    parser.add_argument("--mandate-inputs", type=Path)
    parser.add_argument("--strategy-evidence", type=Path)
    parser.add_argument("--shadow-policy",type=Path)
    parser.add_argument("--strategic-research",action="store_true")
    args = parser.parse_args()
    print(run(args.bundle,args.output,lookthrough_root=args.lookthrough_root,mandate_inputs=args.mandate_inputs,
              strategy_evidence=args.strategy_evidence,shadow_policy=args.shadow_policy, strategic_research=args.strategic_research))
