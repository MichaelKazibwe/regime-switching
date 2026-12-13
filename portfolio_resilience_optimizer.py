"""Minimum-turnover allocation under named stresses and portfolio policy limits."""

import math

import numpy as np
from scipy.optimize import linprog

from portfolio_policy_comparison import COST_BPS
from strategy_integrity import fingerprint


def solve(proposal, capital, cash_required, loss_budget, cost_bps, limits_override=None):
    for value, minimum in ((capital, 1), (cash_required, 0), (loss_budget, 0)):
        if type(value) not in (int, float) or not math.isfinite(value) or not minimum <= value <= 1e9 or value % 1:
            raise ValueError("Invalid USD amount")
    if type(cost_bps) is not int or cost_bps not in COST_BPS:
        raise ValueError("Unsupported cost basis")
    overrides = {} if limits_override is None else limits_override
    override_names = ("max_equity", "max_position", "max_turnover")
    if not isinstance(overrides, dict) or set(overrides)-set(override_names) or any(
        type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1
        for value in overrides.values()
    ):
        raise ValueError("Limits must be fractions between zero and one")
    data = proposal["resilience"]
    if data["status"] != "DETERMINISTIC_STRESS":
        return {"status": "STRESS_COVERAGE_INCOMPLETE"}
    # Dollar holdings per starting dollar, then absolute risky trade auxiliaries.
    rows = [r for r in proposal["allocations"] if r["weight"] > 0 and r["symbol"] != "USD_CASH"]
    symbols = ["USD_CASH"]+[r["symbol"] for r in rows]
    n = len(rows)
    size = 1+2*n
    current = np.array([proposal["weights"].get(s,0.) for s in symbols])
    fee = cost_bps/10000
    nav = np.r_[np.ones(n+1),np.zeros(n)]
    turnover = np.r_[np.zeros(n+1),np.ones(n)]
    budget = nav+fee*turnover
    limits, bounds, labels = [], [], []

    def limit(row, cap, label):
        limits.append(np.asarray(row, dtype=float))
        bounds.append(cap)
        labels.append(label)

    def basis(i):
        result = np.zeros(size)
        result[i] = 1.
        return result

    cash = basis(0)
    limit(-cash,-cash_required/capital,"Entered cash requirement")
    mandate = proposal["mandate"]
    if mandate.get("cash_floor") is not None:
        limit(mandate["cash_floor"]*nav-cash,0.,"Research cash floor")
    if mandate.get("equity_ceiling") is not None or "max_equity" in overrides:
        equity = np.r_[0.,[r["bucket"]=="equity" for r in rows],np.zeros(n)]
        if mandate.get("equity_ceiling") is not None:
            limit(equity-mandate["equity_ceiling"]*nav,0.,"Research equity ceiling")
        if "max_equity" in overrides:
            limit(equity-overrides["max_equity"]*nav,0.,"Entered equity ceiling")
    if "max_turnover" in overrides:
        limit(turnover,overrides["max_turnover"],"Entered turnover cap")
    for j,row in enumerate(rows,1):
        traded = basis(n+j)
        weight = current[j]
        limit(basis(j)-traded,weight,"Buy turnover")
        limit(-basis(j)-traded,-weight,"Sell turnover")
        limit(basis(j)-weight*nav,0.,row["symbol"]+" concentration cap")
        if "max_position" in overrides:
            limit(basis(j)-overrides["max_position"]*nav,0.,row["symbol"]+" entered position cap")
    stress_rows = []
    # The scenario table preserves display order across canonical JSON round trips.
    for scenario in data["scenarios"]:
        name = scenario["name"]
        shock = data["shocks"][name]
        adverse = np.r_[0.,[-shock[r["bucket"]] for r in rows],np.zeros(n)] + fee*turnover
        stress_rows.append(adverse)
        limit(adverse,loss_budget/capital,name)

    def optimize(objective, matrix, maxima, equality, var_bounds):
        return linprog(objective,A_ub=matrix,b_ub=maxima,A_eq=[equality],b_eq=[1.],
                       bounds=var_bounds,method="highs")

    lower_upper = [(0.,1.)]*size
    result = optimize(turnover,limits,bounds,budget,lower_upper)
    if result.status == 2:
        # Keep cash and policy constraints, minimize the worst named loss.
        base = len(limits)-len(stress_rows)
        best = optimize(np.r_[np.zeros(size),1.],
                        [np.r_[r,0.] for r in limits[:base]]+[np.r_[r,-1.] for r in stress_rows],
                        bounds[:base]+[0.]*len(stress_rows),np.r_[budget,0.],lower_upper+[(0.,None)])
        return dict(status="INFEASIBLE", minimum_loss_dollars=float(best.fun*capital) if best.success else None)
    if not result.success:
        raise ValueError("Allocation solver did not converge")
    x = result.x
    # Reconcile the solver output to actual modeled trades and close its budget.
    net = x[:n+1]
    traded = float(np.abs(net[1:]-current[1:]).sum())
    cost = fee*traded
    if (abs(net.sum()+cost-1.)>1e-8 or abs(turnover@x-traded)>1e-8
            or np.any(np.asarray(limits)@x-np.asarray(bounds)>1e-8)):
        raise ValueError("Allocation solver did not reconcile cash, costs and limits")
    output = dict(status="FEASIBLE", result_id=data["result_id"],
                  cash_dollars=float(net[0]*capital), turnover=traded, cost_dollars=cost*capital,
                  weights={symbol:float(value/net.sum()) for symbol,value in zip(symbols,net,strict=True)},
                  returns=[float(-row@x) for row in stress_rows],
                  binding=[label for row,bound,label in zip(limits,bounds,labels,strict=True)
                           if label in data["shocks"] or label.startswith(("Entered", "Research")) or " entered " in label
                           if abs(row@x-bound)<1e-8])
    return {**output,"candidate_id":fingerprint(dict(output=output,capital=capital,cash=cash_required,
                                                   loss=loss_budget,cost_bps=cost_bps,limits=overrides))}
