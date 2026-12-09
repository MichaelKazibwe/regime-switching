"""Comparable deterministic stresses bound to a verified portfolio revision."""

import math

from portfolio_policy_comparison import REFERENCE, STRESSES
from strategy_integrity import fingerprint

REFERENCE_BUCKETS = {"SPY": "equity", "IEF": "government"}


def resilience(proposal):
    context = proposal["context"]
    active = [row for row in proposal["allocations"] if row["weight"] > 0]
    complete = all(row.get("bucket") in next(iter(STRESSES.values())) for row in active)
    scenarios = [
        dict(name=name,
             contributions={bucket: math.fsum(row["weight"]*shocks[bucket] for row in active
                                               if row["bucket"] == bucket) for bucket in shocks}
             if complete else {},
             current_return=math.fsum(row["weight"] * shocks[row["bucket"]] for row in active)
             if complete else None,
             benchmark_return=math.fsum(weight * shocks[REFERENCE_BUCKETS[symbol]]
                                        for symbol, weight in REFERENCE.items()))
        for name, shocks in STRESSES.items()
    ]
    result = dict(
        schema_version=1, context_id=context["context_id"], research_id=context["revision"],
        review_revision=proposal["review_revision"], price_as_of=context["price_as_of"],
        currency=context["currency"], status="DETERMINISTIC_STRESS" if complete else "BUCKET_COVERAGE_INCOMPLETE",
        scenarios=scenarios, shocks=STRESSES, benchmark_weights=REFERENCE,
        cash=proposal["cash"], current_weights=proposal["weights"],
        recession_conditional_loss=None, expected_shortfall_95=None, interim_drawdown=None,
        execution_enabled=False,
    )
    return {**result, "result_id": fingerprint(result)}


def outlook(monitor, session):
    """Expose dated observations without treating them as calibrated probabilities."""
    row = monitor["rows"][-1] if monitor and monitor.get("rows") else None
    if row and row["date"] != session:
        row = None
    return dict(
        status="CALIBRATED_FORECAST_UNAVAILABLE", market_session=session,
        monitor_id=monitor["monitor_id"] if row else None, observation_cutoff=row["as_of"] if row else None,
        series=row["series"] if row else {}, yield_curve=row["yield_curve"] if row else None,
        current_probability=None, overlap_probability={str(h): None for h in (3, 6, 12)},
        uncertainty_interval=None,
    )
