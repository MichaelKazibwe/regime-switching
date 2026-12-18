"""Net active wealth attribution for retrospective fund-price replays."""

import numpy as np
import pandas as pd


def replay_allocation_selection(returns, groups, candidate, reference, cash_returns, *, rebalance_sessions, cost_bps):
    """Attribute a retrospective fund-price replay in the reporting currency."""
    from compare_portfolio_models import simulate

    cash = "USD_CASH"
    asset_returns = returns.assign(USD_CASH=cash_returns)
    if set(groups) != set(asset_returns):
        raise ValueError("An explicit group is required for every replay instrument")
    frames, group_weights, group_pnls = [], [], []
    for allocation in (candidate, reference):
        opening = []
        target = np.array([allocation.get(symbol, 0.) for symbol in returns])
        targets = dict.fromkeys(returns.index[::rebalance_sessions], target)
        frame = simulate(returns, targets, cost_rate=cost_bps/10000, cash_returns=cash_returns)
        risky = np.zeros(len(target))
        cash_weight = 1.
        for day, period in returns.iterrows():
            opening.append([*risky, cash_weight])
            cash_weight = frame.at[day, "cash"]
            if day in targets:
                risky = target
            else:
                risky = risky*(1+period.to_numpy())/(1+frame.at[day, "return"])
        weights = pd.DataFrame(opening, index=returns.index, columns=asset_returns.columns)
        frames.append(frame)
        group_weights.append(weights.T.groupby(groups).sum().T)
        group_pnls.append((weights*asset_returns).T.groupby(groups).sum().T)
    wp, wb = group_weights
    pp, pb = group_pnls
    rp, rb = pp.div(wp.where(wp>0)), pb.div(wb.where(wb>0))
    # If only one arm owns a group, classify its impact as allocation.
    rp, rb = rp.fillna(rb).fillna(0.), rb.fillna(rp).fillna(0.)
    portfolio, benchmark = frames
    effects = {
        "allocation": (wp-wb)*rb.sub(pb.sum(axis=1),axis=0),
        "selection": wb*(rp-rb),
        "interaction": (wp-wb)*(rp-rb),
    }
    opening_portfolio = portfolio.equity.shift(fill_value=1.)
    opening_benchmark = benchmark.equity.shift(fill_value=1.)
    link = opening_portfolio*benchmark.equity.iloc[-1]/benchmark.equity
    costs = benchmark.cost_as_initial_capital/opening_benchmark-portfolio.cost_as_initial_capital/opening_portfolio
    linked = {name: effect.mul(link,axis=0).sum().to_dict() for name,effect in effects.items()}
    active_cost = float((costs*link).sum())
    difference = float(portfolio.equity.iloc[-1]-benchmark.equity.iloc[-1])
    if not np.isclose(sum(sum(v.values()) for v in linked.values())+active_cost,difference,atol=1e-10,rtol=0.):
        raise ArithmeticError("Net replay effects failed to reconcile to active wealth")
    return dict(status="RETROSPECTIVE_FUND_PRICE_ATTRIBUTION", start=str(returns.index[0].date()),
                end=str(returns.index[-1].date()), sessions=len(returns), cost_bps=cost_bps,
                active_wealth_difference=difference, effects=linked, active_implementation_cost=active_cost,
                cash_group=groups[cash], factor_status="UNAVAILABLE_REVIEWED_FACTOR_HISTORY",
                fx_status="UNAVAILABLE_UNDERLYING_LOCAL_RETURNS_AND_HEDGES")
