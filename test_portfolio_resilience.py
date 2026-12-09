import pytest

from portfolio_resilience import outlook, resilience
from strategy_integrity import fingerprint


def proposal(bucket="equity"):
    return dict(
        context=dict(context_id="context", revision="research", price_as_of="2026-12-04", currency="USD"),
        review_revision="review", cash=.25, weights={"SPY": .75, "USD_CASH": .25},
        allocations=[dict(symbol="SPY", weight=.75, bucket=bucket),
                     dict(symbol="USD_CASH", weight=.25, bucket="cash")],
    )


def test_stresses_use_same_shocks_and_bind_verified_proposal():
    data = resilience(proposal())
    assert data["result_id"] == fingerprint({k: v for k, v in data.items() if k != "result_id"})
    first = data["scenarios"][0]
    assert first["current_return"] == pytest.approx(.75 * -.30)
    assert first["benchmark_return"] == pytest.approx(.60 * -.30 + .40 * .05)
    assert data["expected_shortfall_95"] is None
    assert data["interim_drawdown"] is None
    assert not data["execution_enabled"]
    assert all(row["current_return"] is None for row in resilience(proposal("missing"))["scenarios"])


def test_outlook_only_uses_the_matching_session_and_omits_uncalibrated_probabilities():
    monitor = dict(monitor_id="source", rows=[dict(date="2026-12-04", as_of="stamp", series={}, yield_curve=.31)])
    result = outlook(monitor, "2026-12-04")
    assert result["yield_curve"] == .31
    assert result["overlap_probability"] == {"3": None, "6": None, "12": None}
    assert outlook(monitor, "2026-12-07")["yield_curve"] is None
