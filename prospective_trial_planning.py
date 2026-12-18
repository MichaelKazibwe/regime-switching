"""Exact design-power diagnostics for the frozen strategy sign hurdle."""

import argparse
from datetime import datetime, timezone
from pathlib import Path

from scipy.stats import binom

from global_market_calendar import schedule
from strategy_integrity import file_hash, fingerprint, strict_json
from strategy_promotion import COSTS_BPS, RULES
from strategy_receipts import atomic_json


def exact_power(blocks, win_rate, *, alpha=.05 / len(RULES)):
    """Assume independent blocks and a specified alternative win probability."""
    if type(blocks) is not int or blocks < 1 or not .5 < win_rate <= 1 or not 0 < alpha < .5:
        raise ValueError("Positive block count, alternative above one half and valid alpha required")
    # Strictly exceed the one-sided lower bound on the win probability.
    critical = int(binom.isf(alpha, blocks, .5)) + 1
    while critical <= blocks and binom.sf(critical-1, blocks, .5) >= alpha:
        critical += 1
    return dict(blocks=blocks, alternative_win_probability=win_rate,
                minimum_wins=critical if critical <= blocks else None,
                null_probability=float(binom.sf(critical-1, blocks, .5)),
                power=float(binom.sf(critical-1, blocks, win_rate)))


def assess_plan(protocol, *, now):
    """Audit the documented calendar without creating a registration or guessing dependence."""
    if (now.tzinfo is None or protocol["protocol_id"] != fingerprint(
            {key: value for key, value in protocol.items() if key != "protocol_id"})
            or protocol["rules"] != RULES or tuple(protocol["costs_bps"]) != COSTS_BPS
            or protocol["execution_enabled"] is not False):
        raise ValueError("Current sealed research-only protocol required")
    windows = protocol["windows"]
    if not windows:
        raise ValueError("At least one planned window required")
    previous_end = ""
    for window in windows:
        first, last = window["first_close"], window["last_close"]
        sessions = schedule("XNYS", first, last)
        if (len(sessions) != 63 or first <= previous_end or str(sessions.index[0].date()) != first
                or str(sessions.index[-1].date()) != last):
            raise ValueError("Invalid 63-session prospective window")
        previous_end = last
    first = windows[0]["first_close"]
    opened = schedule("XNYS", first, first).market_open.iloc[0].to_pydatetime()
    mapping = protocol.get("dependence_blocks")
    if mapping is not None and (not isinstance(mapping, dict) or set(mapping) != {
        window["first_close"] for window in windows
    } or any(not isinstance(value, str) or not value.strip() for value in mapping.values())):
        raise ValueError("Every window requires one explicit dependence block")
    n = len(windows)
    registered = len(set(mapping.values())) if mapping else None
    alternatives = (.70,.75,.80,.85,.90)
    minimum = max(rule["minimum_windows"] for rule in RULES.values())
    scenarios = {str(rate): dict(
        upper_design_sensitivity=exact_power(n, rate),
        first_block_count_reaching_80_percent=next(
            (k for k in range(minimum, 501) if exact_power(k, rate)["power"] >= .8), None
        )) for rate in alternatives}
    return dict(status="CLOSED_FIRST_WINDOW" if now >= opened else "DRAFT_REQUIRES_INDEPENDENT_DESIGN_REVIEW",
                first_open=opened.isoformat(), planned_windows=n, declared_dependence_blocks=registered,
                compatible_with_minimum_blocks=(registered >= minimum if registered is not None else None),
                protocol_id=protocol["protocol_id"], minimum_required_blocks=minimum,
                sensitivity_assumptions="Each window is an independent block for the upper-design sensitivity. "
                                       "Alternative win probabilities are illustrations and carry no empirical claim.",
                scenarios=scenarios, registration_created=False, promotion_enabled=False, execution_enabled=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("protocol", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    result = assess_plan(strict_json(args.protocol), now=now)
    atomic_json(args.output, {**result, "checked_at": now.isoformat(),
                             "protocol_sha256": file_hash(args.protocol)}, exclusive=True)


if __name__ == "__main__":
    main()
