"""Optional funded-sleeve optimization for committee research."""


def research_surplus_allocation(policy, funding, inputs, *, objective="return_utility"):
    """Fit the funded discretionary sleeve on one declared horizon.

    All capital weights and returns are in fractions. Commitments stay in the
    separate funding ledger. All exposure limits and data are supplied by the
    caller; no research fit is eligible for execution.
    """
    import numpy as np
    from scipy.optimize import minimize

    from clientmandate import finite
    from compare_portfolio_models import rebalance_fee
    from investment_policy import BUCKETS, assess_policy
    from portfolio_exposures import variance_attribution

    assessment = assess_policy(policy)
    blocked = dict(status="BLOCKED", execution_enabled=False, promotion_enabled=False)
    if assessment.policy_id is None:
        return {**blocked, "reason": "INCOMPLETE_MANDATE"}
    if policy["leverage_allowed"] or policy["shorting_allowed"]:
        return {**blocked, "reason": "UNSUPPORTED_LEVERAGE_OR_SHORTING"}
    if funding.get("status") != "FUNDED_RESEARCH_ONLY" or funding.get("execution_enabled") is not False:
        return {**blocked, "reason": "DATED_COMMITMENTS_NOT_FUNDED"}
    account = funding.get("accounts", {}).get(policy["base_currency"], {})
    surplus = account.get("discretionary_cash")
    if surplus is None or finite(surplus, "discretionary capital") == 0:
        return {**blocked, "reason": "NO_VERIFIED_DISCRETIONARY_CAPITAL"}
    if objective not in {"return_utility", "expected_log_real_wealth"}:
        raise ValueError("Unsupported research objective")

    instruments = inputs["instruments"]
    size = len(instruments)
    if (not size or size > 200 or len(set(instruments)) != size
            or set(instruments) - set(policy["approved_instruments"])):
        return {**blocked, "reason": "INSTRUMENT_ELIGIBILITY_UNAVAILABLE"}
    categories = inputs["asset_classes"]
    if len(categories) != size or set(categories) - set(policy["approved_asset_classes"]):
        return {**blocked, "reason": "ASSET_CLASS_ELIGIBILITY_UNAVAILABLE"}
    if not inputs.get("source_id") or inputs.get("horizon_years") != policy["horizon_years"]:
        return {**blocked, "reason": "HORIZON_OR_INPUT_PROVENANCE_UNAVAILABLE"}

    def vector(value, n=size):
        out = np.asarray(value, float)
        if out.shape != (n,) or not np.isfinite(out).all():
            raise ValueError("Finite aligned research inputs required")
        return out

    prior, previous, strategic = (vector(inputs[key]) for key in ("expected_return", "previous_weights", "policy_weights"))
    covariance = np.asarray(inputs["covariance"], float)
    scenarios = np.asarray(inputs["terminal_returns"], float)
    if (scenarios.ndim != 2 or scenarios.shape[1] != size or not 1 <= len(scenarios) <= 10000
            or not np.isfinite(scenarios).all() or np.any(scenarios <= -1)):
        raise ValueError("Finite solvent terminal scenarios required")
    if inputs.get("asset_wealth_paths") is None:
        return {**blocked, "reason": "PATHWISE_DRAWDOWN_EVIDENCE_REQUIRED"}
    paths = np.asarray(inputs["asset_wealth_paths"], float)
    if (paths.ndim != 3 or paths.shape[0] != len(scenarios) or paths.shape[2] != size
            or not paths.shape[1] or paths.size > 2_000_000 or not np.isfinite(paths).all()
            or np.any(paths<=0) or not np.allclose(paths[:,-1,:],1.+scenarios,atol=1e-10,rtol=0.)):
        raise ValueError("Positive cumulative asset wealth paths must reconcile to terminal scenarios")
    if any((row < 0).any() or abs(row.sum()-1.) > 1e-10 for row in (previous, strategic)):
        raise ValueError("Fully funded prior and strategic capital weights required")
    variance_attribution(strategic, covariance)
    if "cash_instrument" not in inputs or inputs["cash_instrument"] not in instruments:
        return {**blocked, "reason": "EXPLICIT_SURPLUS_CASH_INSTRUMENT_REQUIRED"}
    risky = np.array([s != inputs["cash_instrument"] for s in instruments])
    if categories[instruments.index(inputs["cash_instrument"])] != "cash_bills":
        raise ValueError("Surplus cash must map to the cash/bills policy bucket")
    costs = finite(inputs["cost_per_risky_dollar"], "implementation cost", 0., .10)
    multipliers = {key:finite(inputs["penalties"][key], key)
                   for key in ("variance", "tail", "cost", "policy", "funding")}
    target = finite(inputs["residual_target_wealth"], "residual terminal target")
    tail_alpha = finite(inputs["tail_alpha"], "upper-tail mass", 1e-4, .5)
    tail_n = max(1, int(np.ceil(tail_alpha*len(scenarios))))
    inflation = (vector(inputs["inflation_factors"], len(scenarios)) if objective == "expected_log_real_wealth"
                 else np.ones(len(scenarios)))
    if np.any(inflation <= 0):
        raise ValueError("Positive cumulative inflation factors required")

    bucket = np.array([[c == key for c in categories] for key in BUCKETS], float)
    low, high = map(np.array, zip(*(policy["policy_bands"][key] for key in BUCKETS), strict=True))
    if not np.allclose(bucket @ strategic, [policy["strategic_policy"][key] for key in BUCKETS], atol=1e-10, rtol=0.):
        raise ValueError("Instrument-level anchor must reproduce the declared strategic policy")
    factor_inputs = inputs.get("factor_loadings", {})
    concentration_inputs = inputs.get("concentration_loadings", {})
    concentration_limits = policy["concentration_limits"]
    if (set(factor_inputs) != set(policy["factor_limits"])
            or set(concentration_inputs) != set(concentration_limits)-{"position"}):
        return {**blocked, "reason": "COMPLETE_FACTOR_AND_CONCENTRATION_EVIDENCE_REQUIRED"}
    factors = np.stack([vector(factor_inputs[k]) for k in policy["factor_limits"]])
    factor_limits = np.array(list(policy["factor_limits"].values()))
    concentrations = [vector(concentration_inputs[k]) for k in concentration_inputs]
    if any(np.any(row<0) or np.any(row>1) for row in concentrations):
        raise ValueError("Concentration loadings must be capital fractions")

    def account_values(w):
        fee = rebalance_fee(previous[risky], w[risky], costs)
        turnover = float(np.abs((1.-fee)*w[risky]-previous[risky]).sum())
        return fee, turnover, (1.-fee)*(1.+scenarios@w)

    def evaluated(w):
        fee, turnover, wealth = account_values(w)
        loss = np.maximum(0., 1.-wealth)
        es = float(np.sort(loss)[-tail_n:].mean())
        reward = float(prior@w) if objective == "return_utility" else float(np.log(wealth/inflation).mean())
        # Log wealth already reflects the entry fee. No second cost penalty.
        terms = dict(reward=reward,variance_penalty=multipliers["variance"]*float(w@covariance@w),
                     tail_penalty=multipliers["tail"]*es,
                     cost_penalty=(multipliers["cost"]*fee if objective=="return_utility" else 0.),
                     policy_penalty=multipliers["policy"]*float(np.sum((w-strategic)**2)),
                     funding_penalty=multipliers["funding"]*float(np.maximum(0.,target-wealth).mean()))
        return terms, fee, turnover, es, wealth

    def path_drawdown(w, fee):
        values = (1.-fee)*(paths@w)
        peak = np.maximum.accumulate(np.c_[np.ones(len(paths)), values],axis=1)[:,1:]
        return float(np.max(1.-values/peak))

    def slacks(w):
        fee, turnover, wealth = account_values(w)
        losses = np.maximum(0.,1.-wealth)
        equity_model = np.sort(losses)[-tail_n:].mean()
        return np.r_[bucket@w-low, high-bucket@w, factor_limits-np.abs(factors@w),
                     [concentration_limits[k]-row@w for k,row in zip(concentration_inputs,concentrations,strict=True)],
                     policy["turnover_budget"]-turnover, policy["cost_budget"]-fee,
                     policy["tail_loss_budget"]-equity_model,
                     policy["risk_capacity"]-losses.max(),policy["maximum_drawdown"]-path_drawdown(w,fee)]

    def score(w):
        terms, *_ = evaluated(w)
        return sum(terms.values())-2*terms["reward"]

    cap = concentration_limits.get("position", 1.)
    constraint = ({"type":"eq","fun":lambda w:w.sum()-1.}, {"type":"ineq","fun":slacks})
    best = None
    attempts = []
    for start in (strategic, previous):
        fit = minimize(score,start,method="SLSQP",bounds=[(0.,cap)]*size,
                       constraints=constraint,options={"ftol":1e-10,"maxiter":300})
        w = fit.x
        valid = (fit.success and np.isfinite(w).all() and np.min(w)>=-1e-9 and np.max(w)<=cap+1e-8
                 and abs(w.sum()-1.)<=1e-8 and np.min(slacks(w))>=-1e-8)
        attempts.append(dict(solver_message=str(fit.message), independently_feasible=bool(valid)))
        if valid and (best is None or fit.fun<best.fun):
            best=fit
    if best is None:
        return {**blocked,"reason":"NO_FEASIBLE_RESEARCH_SOLUTION","attempts":attempts}
    terms,fee,turnover,es,wealth=evaluated(best.x)
    return dict(status="FEASIBLE_SHADOW_CANDIDATE", policy_id=assessment.policy_id, source_id=inputs["source_id"],
                weights=dict(zip(instruments,map(float,best.x),strict=True)), objective=objective,objective_terms=terms,
                surplus_capital=surplus, costs=fee, turnover=turnover, modeled_terminal_es=es,
                minimum_constraint_slack=float(np.min(slacks(best.x))), attempts=attempts,
                terminal_funding_shortfall=float(np.maximum(0.,target-wealth).mean()),
                modeled_maximum_path_drawdown=path_drawdown(best.x,fee),
                qualification="Conditional supplied paths; no prospective validation or approval.",
                execution_enabled=False,promotion_enabled=False)
