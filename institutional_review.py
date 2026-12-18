"""Research-only execution capacity and institutional risk budget diagnostics."""

import math

from clientmandate import aware_time


def capacity_review(trades, market, *, cutoff, currency, participation, stress_volume_fraction,
                    deadline_sessions, maximum_age_days):
    """Apply a fixed execution schedule to sourced trade and volume estimates.

    All notionals and volumes must be in the same currency. Positive or negative trade
    notionals denote buys or sells; capacity assumes the same participation cap on each.
    Settlement lag applies after the last execution session.
    """
    when = aware_time(cutoff)
    if (not trades or not isinstance(currency,str) or len(currency)!=3 or not currency.isupper()
            or not 0 < participation <= 1 or not 0 < stress_volume_fraction <= 1
            or type(deadline_sessions) is not int or deadline_sessions < 1
            or type(maximum_age_days) is not int or maximum_age_days < 0):
        raise ValueError("Invalid capacity review policy")
    rows = {}
    for symbol, amount in trades.items():
        if isinstance(amount, bool) or not math.isfinite(amount):
            raise ValueError("Finite trade notionals required")
        if not amount:
            continue
        row = market.get(symbol)
        if not row or not row.get("source_id"):
            rows[symbol] = dict(status="UNAVAILABLE_SOURCE")
            continue
        timestamp = aware_time(row["observed_at"])
        age = (when-timestamp).total_seconds()/86400
        if not 0 <= age <= maximum_age_days:
            rows[symbol] = dict(status="UNAVAILABLE_STALE_OR_FUTURE_SOURCE")
            continue
        volume = row["daily_notional"]
        spread = row["full_spread_bps"]
        impact = row["impact_bps_at_participation"]
        lag = row["settlement_sessions"]
        if (row["currency"] != currency or row["participation"] != participation or not math.isfinite(volume) or volume <= 0
                or any(not math.isfinite(cost) or cost < 0 for cost in (spread, impact))
                or type(lag) is not int or lag < 0):
            raise ValueError("Invalid sourced execution assumptions")
        daily = volume*participation
        stressed_daily = daily*stress_volume_fraction
        regular = math.ceil(abs(amount)/daily)+lag
        stressed = math.ceil(abs(amount)/stressed_daily)+lag
        rows[symbol] = dict(status="RESEARCH_ESTIMATE", source_id=row["source_id"],
                            observed_at=row["observed_at"], base_sessions=regular,
                            stressed_sessions=stressed,
                            stressed_capacity=max(0, deadline_sessions-lag)*stressed_daily,
                            base_cost=abs(amount)*(spread/2+impact)/10000)
    unavailable = any(row["status"]!="RESEARCH_ESTIMATE" for row in rows.values())
    misses_deadline = any(row.get("stressed_sessions", 0)>deadline_sessions for row in rows.values())
    return dict(status="UNAVAILABLE" if unavailable else (
                "OUTSIDE_STRESSED_DEADLINE" if misses_deadline else "WITHIN_RESEARCH_DEADLINE"),
                execution_enabled=False, currency=currency, deadline_sessions=deadline_sessions, rows=rows)


def risk_budget_review(exposures, bounds):
    """Check separately declared bands, retaining signed exposures and unknown values."""
    if not bounds:
        raise ValueError("At least one risk budget required")
    rows = {}
    for name, (lower, upper) in bounds.items():
        if not math.isfinite(lower) or not math.isfinite(upper) or lower > upper:
            raise ValueError("Finite ordered budget limits required")
        value = exposures.get(name)
        if value is not None and not math.isfinite(value):
            raise ValueError("Exposure must be finite or unavailable")
        status = "UNAVAILABLE" if value is None else (
            "WITHIN_BAND" if lower <= value <= upper else "BREACH")
        rows[name] = dict(status=status, value=value, lower=lower, upper=upper)
    return dict(status="REVIEW_REQUIRED" if any(row["status"]!="WITHIN_BAND" for row in rows.values())
                else "WITHIN_RESEARCH_BANDS", execution_enabled=False, rows=rows)
