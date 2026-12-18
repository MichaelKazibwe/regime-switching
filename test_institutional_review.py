"""Synthetic examples of sourced execution assumptions and signed risk bands."""

import pytest

from institutional_review import capacity_review, risk_budget_review


def test_capacity_counts_stressed_execution_and_settlement():
    quote = dict(source_id="synthetic", observed_at="2026-12-15T12:00:00Z",
                 currency="USD", daily_notional=1_000_000, full_spread_bps=4,
                 impact_bps_at_participation=3, participation=.10, settlement_sessions=1)
    policy = dict(cutoff="2026-12-16T12:00:00Z", currency="USD", participation=.10,
                  stress_volume_fraction=.5, deadline_sessions=3, maximum_age_days=1)
    result = capacity_review({"ETF":-125_000}, {"ETF":quote}, **policy)
    assert result["status"] == "OUTSIDE_STRESSED_DEADLINE"
    assert result["rows"]["ETF"]["base_sessions"] == 3
    assert result["rows"]["ETF"]["stressed_sessions"] == 4
    assert result["rows"]["ETF"]["stressed_capacity"] == 100_000
    assert result["rows"]["ETF"]["base_cost"] == pytest.approx(62.50)
    assert capacity_review({"ETF":125_000}, {}, **policy)["status"] == "UNAVAILABLE"
    assert capacity_review({"ETF":125_000}, {"ETF":quote},
                           **dict(policy, maximum_age_days=0))["status"] == "UNAVAILABLE"
    with pytest.raises(ValueError, match="execution assumptions"):
        capacity_review({"ETF":125_000}, {"ETF":quote}, **dict(policy, currency="EUR"))


def test_risk_budgets_retain_signed_values_and_missing_exposures():
    result = risk_budget_review({"beta":-.2, "duration":8}, {"beta":(-.3, .3),
                                "duration":(0, 7), "dv01":(0, 10)})
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["execution_enabled"] is False
    assert [row["status"] for row in result["rows"].values()] == ["WITHIN_BAND", "BREACH", "UNAVAILABLE"]
