"""Private strategy comparison diagnostics and a fail-closed promotion protocol."""

import numpy as np
import pandas as pd

from compare_portfolio_models import simulate

RULES = {
    "economic_balance": dict(metric="net_return_advantage", hurdle=.005, max_turnover=2.,
                             minimum_windows=12),
    "defensive_growth": dict(metric="net_exit_benefit", hurdle=.0025, max_turnover=2.,
                              minimum_windows=12),
    "inflation_resilience": dict(metric="worst_shock_real_advantage", hurdle=.005,
                                  max_turnover=2., minimum_windows=12),
    "tail_aware_ensemble": dict(metric="relative_es95_reduction", hurdle=.10, max_turnover=1.,
                                minimum_windows=12),
}
COSTS_BPS = (15, 40)
RISK_TOLERANCE = .10


def exit_receipts(trades, market_returns, equity_symbols, fee_bps):
    """Measure an exit until material re-entry or the end of 20 subsequent sessions."""
    events = []
    prior = 0.
    active = None
    for trade in trades:
        date = pd.Timestamp(trade["date"])
        exposure = sum(w for s, w in trade["weights"].items() if s in equity_symbols)
        if active is not None:
            following = market_returns.loc[market_returns.index > active[0]].iloc[:20]
            if exposure >= active[1] - .025 and date in following.index:
                events.append((active, date, True))
                active = None
            elif len(following) == 20 and date >= following.index[-1]:
                events.append((active, following.index[-1], False))
                active = None
        if active is None and prior - exposure >= .05 - 1e-12:
            active = (date, prior, prior - exposure)
        prior = exposure
    if active is not None:
        following = market_returns.loc[market_returns.index > active[0]].iloc[:20]
        events.append((active, following.index[-1] if len(following) == 20 else None, False))
    result = []
    for (date, _, reduction), end, reentered in events:
        returns = market_returns.loc[(market_returns.index > date) & (market_returns.index <= end)] if end is not None else None
        effect = None if returns is None or returns.isna().any() else -reduction * ((1+returns).prod()-1)
        cost = reduction * fee_bps / 10000 * (2 if reentered else 1)
        result.append(dict(exit_date=str(date.date()), reentry_date=str(end.date()) if reentered else None,
                           end_date=str(end.date()) if end is not None else None, equity_reduced=reduction,
                           sessions_underweight=len(returns) if returns is not None else None,
                           modeled_equity_cost=cost, losses_avoided=max(float(effect),0.) if effect is not None else None,
                           rebound_missed=max(-float(effect),0.) if effect is not None else None,
                           net_exit_benefit=float(effect-cost) if effect is not None else None))
    return result


def cash_matched_comparison(daily, states, incumbent, control, cash, fee_bps):
    """Replay both pre-existing arms at common close dates and equal cash targets."""
    arms = [{pd.Timestamp(t["date"]): t["weights"] for t in trades}
            for trades in (incumbent, control)]
    dates = sorted(arms[0].keys() & arms[1].keys())
    targets = [{}, {}]
    matched = 0
    informative = 0
    for date in dates:
        previous = daily.index[daily.index.get_loc(date)-1]
        state = states[previous]
        symbols = state["symbols"]
        vectors = [np.array([arm[date].get(s,0.) for s in symbols]) for arm in arms]
        if any(any(w > 0 and s not in symbols for s,w in arm[date].items()) for arm in arms):
            raise ValueError("Comparison target includes ineligible assets")
        gross = min(w.sum() for w in vectors)
        if gross > 0:
            informative += 1
        scaled = [w * gross / w.sum() if w.sum() else w for w in vectors]
        vol = [np.sqrt(max(0., w @ state["covariance"] @ w)) for w in scaled]
        if gross > 0 and max(vol) > 0 and abs(vol[0]-vol[1]) <= RISK_TOLERANCE*max(vol):
            matched += 1
        for arm, w in zip(targets, scaled):
            arm[date] = pd.Series(w,index=symbols).reindex(daily.columns,fill_value=0.).to_numpy()
    values = daily.loc[cash.index].copy()
    held = np.zeros(len(values.columns),dtype=bool)
    for date,row in values.iterrows():
        if not np.isfinite(row.to_numpy()[held]).all():
            raise ValueError("Missing price for a held comparison instrument")
        if date in targets[0]:
            held = (targets[0][date] + targets[1][date]) > 0
    frames = [simulate(values.fillna(0.), arm, cost_rate=fee_bps/10000, cash_returns=cash) for arm in targets]
    net = [float(frame.equity.iloc[-1]-1) for frame in frames]
    tail_losses = []
    for frame in frames:
        tail_count = max(1, int(np.ceil(len(frame)*.05)))
        tail_losses.append(max(0., -float(frame["return"].nsmallest(tail_count).mean())))
    return dict(cash_only_return=float((1+cash).prod()-1),
                tail_losses=tail_losses, turnover=[float(frame.turnover.sum()) for frame in frames],
                common_fill_dates=len(dates), risky_dates=informative, risk_matched_dates=matched,
                net_returns=net, net_return_advantage=net[0]-net[1] if matched == informative and matched else None,
                diagnostic_net_return_difference=net[0]-net[1])


def real_shock(nominal, inflation, hedge_turnover, fee_bps):
    if nominal is None:
        return None
    return (1 + nominal) * (1 - hedge_turnover * fee_bps / 10000) / (1 + inflation) - 1


def tail_review(candidate, control):
    base = control["historical_daily_es95"]
    reduction = (base-candidate["historical_daily_es95"])/base if base > 0 else None
    return dict(relative_es95_reduction=reduction, turnover=candidate["turnover"],
                incremental_turnover=candidate["turnover"]-control["turnover"],
                turnover_within_budget=candidate["turnover"] <= RULES["tail_aware_ensemble"]["max_turnover"])


def prospective_protocol():
    return dict(status="FROZEN_RESEARCH_RULES_PENDING_INDEPENDENT_APPROVAL", rules=RULES,
                costs_bps=COSTS_BPS, risk_tolerance=RISK_TOLERANCE, promotion_enabled=False,
                execution_enabled=False, first_existing_overlay_outcomes=["2027-01-08","2027-01-15"],
                existing_overlay_counts_towards_strategy_promotion=False,
                window_policy="At least 12 non-overlapping 63-NYSE-session windows per strategy. Count each window once across costs. Require each hurdle at both costs and a positive lower bound from a one-sided 95% paired window-level inference adjusted across the four strategies.",
                cost_policy="Charge identical modeled cash carry and instrument eligibility to both sides. Apply the turnover ceiling per window; retrospective turnover is diagnostic only.",
                open_gates=["Independent approval", "Licensed, independently reconciled inputs",
                            "Prospective arm registrations and completed observations"])
