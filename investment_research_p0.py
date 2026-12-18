"""Committee foundations for existing weekly research publication."""

import numpy as np
import pandas as pd

from institutional_review import capacity_review, risk_budget_review
from investment_policy import BUCKETS, assess_policy, strategic_family
from portfolio_benchmarks import cash_accruals, cash_rate_sensitivities
from portfolio_mandate_checks import priced_funding_ledger
from strategy_arm_protocol import governance_scorecard


def build_foundations(history, candidates, cash_vintages=None, *, shadow_inputs=None):
    """Diagnose incumbent economics without changing allocations or approval."""
    from weekly_portfolios import POLICIES, allocate, projections

    required={"mandate","as_of","cash_accounts","maturity_quotes","settlement_buffer_days"}
    if shadow_inputs is not None and (not isinstance(shadow_inputs,dict)
            or not required <= set(shadow_inputs) or set(shadow_inputs)-required-{"surplus_research","institutional_review"}):
        raise ValueError("Complete shadow input envelope required")
    cutoff=history.index[-1]
    cash_rate=None
    dates=pd.date_range(cutoff,periods=157,freq="7D")
    if cash_vintages is not None:
        observed, _=cash_accruals(dates[:2],cash_vintages)
        if observed:
            cash_rate=observed[dates[1]]*365/7

    comparisons={}
    for horizon in ("short","medium","long"):
        result={}
        alloc=candidates[horizon]["allocations"]
        expected_weights={row["symbol"]:row["weight"] for row in alloc}
        for name,estimator,cash in (("legacy","uncertainty_shrink",0.),("unshrunk","incumbent",0.),
                                    ("dated_cash_opportunity","uncertainty_shrink",cash_rate)):
            if cash is None:
                result[name]={"status":"UNAVAILABLE_DATED_CASH_OBSERVATION"}
                continue
            details={}
            try:
                weights,_,_=allocate(history,POLICIES[horizon],return_estimator=estimator,
                                     diagnostics=details,cash_opportunity_return=cash)
            except ValueError as exc:
                if name=="legacy":
                    raise
                result[name]=dict(status="BLOCKED_INDEPENDENT_FEASIBILITY",reason=str(exc))
                continue
            if name=="legacy" and any(w!=expected_weights.get(symbol,0.) for symbol,w in zip(history,weights)):
                raise ValueError("Diagnostic incumbent changed published weights")
            result[name]=dict(status="FEASIBLE_HISTORICAL_DIAGNOSTIC",**details)
        comparisons[horizon]=result
    funding={}
    if cash_rate is not None:
        increments=np.linspace(0.,.01,156)
        rates=cash_rate_sensitivities(dates,cash_rate,
            dict(flat=np.zeros(156),falling=-increments,rising=increments,negative_stress=np.full(156,-.02)))
        weights_map={row["symbol"]:row["weight"] for row in candidates["medium"]["allocations"]}
        risky=np.array([weights_map.get(symbol,0.) for symbol in history])
        medium=candidates["medium"]["mandate_checks"]["funding_inputs"]
        capital,payment,weeks=(medium[k] for k in ("capital","payment","weeks"))
        funding=dict(status="HYPOTHETICAL_CASH_RATE_SENSITIVITY", opening_annual_rate=cash_rate,
            convention="Simple ACT/365, immediately reinvested cash interest, no ETF carry added",
            path_definition="Annual yield unchanged, plus/minus a linear 100 bp move over 156 weeks, or an immediate 200 bp reduction",
            starting_capital=capital,payment=payment,full_weeks=weeks,fee_bps=40,entry_delay_weeks=1,
            cases={key:projections(history,risky,fee=.004,funding_target=payment/capital,funding_weeks=weeks,
                                   drawdown_limit=medium["drawdown_limit"],entry_delay_weeks=1,
                                   cash_weekly_returns=values)[str(weeks)]["funding_shortfall"] for key,values in rates.items()})
    else:
        funding=dict(status="UNAVAILABLE_DATED_CASH_OBSERVATION")
    assessment=assess_policy(shadow_inputs["mandate"] if shadow_inputs else {"schema_version":1})
    ledger=None
    if shadow_inputs and assessment.policy_id is not None:
        accounts={code:dict(row) for code,row in shadow_inputs["cash_accounts"].items()}
        mandate=shadow_inputs["mandate"]
        from clientmandate import finite
        for code,row in accounts.items():
            row["reserve"]=max(finite(row["reserve"],"entered reserve"),mandate["funding_reserve"].get(code,0.),
                               mandate["minimum_liquidity"].get(code,0.))
        for code in set(mandate["funding_reserve"])|set(mandate["minimum_liquidity"]):
            if code not in accounts:
                accounts[code]=None
        common=dict(as_of=shadow_inputs["as_of"],cash_accounts=accounts,obligations=mandate["liabilities"],
                    settlement_buffer_days=shadow_inputs["settlement_buffer_days"])
        if set(accounts)-set(mandate["liability_currencies"])-{mandate["base_currency"]}:
            raise ValueError("Opening cash currency outside declared mandate")
        ledger=dict(cash_only=priced_funding_ledger(**common),
                    matched=priced_funding_ledger(**common,quotes=shadow_inputs["maturity_quotes"],optimize_quotes=True))
    surplus=dict(status="BLOCKED",reason="SURPLUS_OPTIMIZER_INPUTS_UNAVAILABLE",
                 execution_enabled=False,promotion_enabled=False)
    if shadow_inputs is not None and shadow_inputs.get("surplus_research") is not None:
        from research_surplus import research_surplus_allocation
        requested=shadow_inputs["surplus_research"]
        if set(requested)!={"funding_method","objective","inputs"} or requested["funding_method"] not in ("cash_only","matched"):
            raise ValueError("Explicit surplus research objective and funding method required")
        surplus=research_surplus_allocation(shadow_inputs["mandate"], (ledger or {}).get(requested["funding_method"],{}),
                                           requested["inputs"],objective=requested["objective"])
    institutional=dict(status="UNAVAILABLE_INPUTS",execution_enabled=False)
    if shadow_inputs and shadow_inputs.get("institutional_review") is not None:
        entered=shadow_inputs["institutional_review"]
        if set(entered)!={"capacity","risk_budget"}:
            raise ValueError("Institutional review requires capacity and risk budget inputs")
        institutional=dict(status="ENTERED_INPUT_RESEARCH",execution_enabled=False,
            capacity=capacity_review(cutoff=shadow_inputs["as_of"],**entered["capacity"]),
            risk_budget=risk_budget_review(**entered["risk_budget"]))
    family=strategic_family()
    family["bucket_order"]=list(BUCKETS)
    return dict(schema_version=1,status="SHADOW_RESEARCH_ONLY",execution_enabled=False,promotion_enabled=False,
                convergence=comparisons,strategic_family=family,mandate=assessment.payload(),
                sourced_funding=ledger,surplus_candidate=surplus,institutional_review=institutional,medium_cash_sensitivity=funding,governance=governance_scorecard())
