"""Research mandate diagnostics derived from the verified weekly publication."""

import math

from strategy_integrity import fingerprint

REFERENCE = {"SPY": 0.60, "IEF": 0.40}
COST_BPS = (0, 15, 30, 60)
# Explicit comparison assumptions, separate from the archived proposal stress tests.
STRESSES = {
    "Growth slowdown": {"equity": -.30, "government": .05, "credit": -.12, "real_assets": -.12, "alternative": 0., "cash": 0.},
    "Inflation and rate shock": {"equity": -.15, "government": -.15, "credit": -.12, "real_assets": .10, "alternative": 0., "cash": 0.},
    "Combined equity, rates and liquidity shock": {"equity": -.35, "government": -.16, "credit": -.25, "real_assets": -.20, "alternative": -.12, "cash": 0.},
    "Liquidity crisis": {"equity": -.40, "government": -.05, "credit": -.20, "real_assets": -.20, "alternative": -.10, "cash": 0.},
}


def _transition(weights, fee):
    """Solve self-financing implementation from the fully invested policy reference."""
    nav = 1.
    symbols = sorted((weights.keys() | REFERENCE.keys()) - {"USD_CASH"})
    for _ in range(25):
        traded = sum(abs(nav * weights.get(s, 0.) - REFERENCE.get(s, 0.)) for s in symbols)
        nav = 1. - fee * traded
    return nav


def _replay_metrics(proposal, reference):
    fields = ("total_return", "max_drawdown", "annualized_volatility", "risky_dollars_traded_per_initial_dollar")
    weeks = proposal.get("weeks")
    if (not isinstance(weeks, int) or weeks <= 0 or reference.get("weeks") != weeks
            or proposal.get("timing") != reference.get("timing")
            or any(not isinstance(row.get(k), (int, float)) or not math.isfinite(row[k])
                   for row in (proposal, reference) for k in fields)):
        return None
    return dict(weeks=weeks, proposal={k: proposal[k] for k in fields},
                policy={k: reference[k] for k in fields})


def comparison(proposal, reference):
    """Compare one aggregate proposal with the published, illustrative 60/40 policy."""
    context = proposal["context"]
    weights = proposal["weights"]
    allocations = proposal["allocations"]
    cases = []
    scenario_returns = {
        label: (sum(row["weight"] * shocks.get(row.get("bucket"), 0.) for row in allocations),
                .60 * shocks["equity"] + .40 * shocks["government"])
        for label, shocks in STRESSES.items()
    }
    for bps in COST_BPS:
        nav = _transition(weights, bps / 10_000)
        cases.append(dict(cost_bps=bps, entry_cost=1.-nav, scenarios=[
            dict(name=label, proposal_net=nav * (1. + proposed) - 1., policy_net=policy)
            for label, (proposed, policy) in scenario_returns.items()
        ]))
    rationale = {row["symbol"]: row.get("justification") for row in allocations}
    dimensions = sorted(weights.keys() | REFERENCE.keys())
    changes = sorted(
        [dict(symbol=s, proposal=weights.get(s, 0.), policy=REFERENCE.get(s, 0.),
              delta=weights.get(s, 0.) - REFERENCE.get(s, 0.),
              proposal_rationale=rationale.get(s)) for s in dimensions],
        key=lambda r: (-abs(r["delta"]), r["symbol"]),
    )
    covered = sum(row["weight"] for row in allocations if row.get("bucket") in STRESSES["Growth slowdown"])
    result = dict(
        schema_version=1, execution_enabled=False, research_id=context["revision"],
        review_revision=proposal["review_revision"], context_id=context["context_id"],
        price_as_of=context["price_as_of"], currency=context["currency"],
        mandate=dict(
            status="ILLUSTRATIVE_RESEARCH_MANDATE",
            objective="Compare a diversified aggregate research proposal with a fixed USD policy reference.",
            funded_account=False, approved_risk_budget=False, liability_schedule_available=False,
        ),
        policy_weights=dict(REFERENCE),
        largest_weight_differences=[row for row in changes if abs(row["delta"]) > 1e-8][:8],
        replay=_replay_metrics(proposal["replay"], reference),
        cost_cases=cases if abs(covered - 1.) <= 1e-8 else [],
        stress_assumptions=dict(
            shocks=STRESSES, rebalance="ONE_TIME_SWITCH_FROM_POLICY_BEFORE_SHOCK",
            risky_turnover_basis="ABSOLUTE_BUYS_PLUS_SELLS", cash_yield=0.0, taxes_included=False,
            fx_fees_included=False,
        ),
        evidence=dict(
            independent_validation="NOT_SUPPLIED",
            prospective_advantage="NOT_ESTABLISHED",
            factor_attribution="NOT_AVAILABLE",
            risk_controlled_comparator="NOT_AVAILABLE",
            exposure=proposal["exposure_evidence"],
        ),
    )
    return {**result, "comparison_id": fingerprint(result)}
