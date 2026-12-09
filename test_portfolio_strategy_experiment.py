import numpy as np
import pandas as pd
import pytest

from portfolio_holdings_diagnostics import overlap_and_duration
from portfolio_strategy_experiment import CASES, evaluate, replay, targets


def test_regime_rules_use_only_the_known_window_and_fall_back_to_risk_control():
    returns = np.random.default_rng(42).normal(.001, .018, (85, 2))
    regimes = {40: "inflationary_growth", 60: "stagflation"}
    first = targets(returns, regimes, 26)
    revised = returns.copy()
    revised[50:] += .10
    second = targets(revised, {**regimes, 60: "inflationary_growth"}, 26)
    assert np.allclose(first["regime_overlay"][:50], second["regime_overlay"][:50])
    assert np.allclose(first["regime_overlay"][39], first["risk_control"][39])
    assert not np.allclose(first["regime_overlay"][40], first["risk_control"][40])


def test_next_close_fill_shields_return_before_entering_and_cost_reduces_nav():
    returns = np.array([[0., 0.], [.50, -.20], [.10, 0.], [.10, 0.]])
    weights = np.array([[1., 0.], [1., 0.], [1., 0.], [1., 0.]])
    gross = replay(returns, weights, first=1, delay=1, case=CASES[0])
    net = replay(returns, weights, first=1, delay=1, case=CASES[1])
    assert gross["total_return"] == pytest.approx(.21)
    assert net["total_return"] < gross["total_return"]
    assert net["cost_per_initial_dollar"] == pytest.approx(.0015 / 1.0015)


def test_no_macro_signal_produces_identical_control_and_overlay_in_every_case():
    values = np.random.default_rng(17).normal(0, .02, (85,2))
    weekly = pd.DataFrame(values, index=pd.date_range("2024-01-05",periods=85,freq="W-FRI"),
                          columns=["SPY","IEF"])
    evaluation = evaluate(weekly, [None] * len(weekly))
    assert len(evaluation["runs"]) == 9
    for run in evaluation["runs"]:
        states = run["strategies"]
        assert states["risk_control"] == states["regime_overlay"]
        assert run["missing_signal_weeks"] == 32


def test_unknown_fund_does_not_count_towards_overlap_or_duration_coverage():
    def record(duration):
        return dict(as_of="2026-12-01",
                    constituents=[dict(weight=1., issuer="Example issuer", modified_duration_years=duration)])
    evidence = dict(cutoff="2026-12-04T22:00:00+00:00", max_age_days=7,
                    records={"A": record(5), "B": record(None)})
    result = overlap_and_duration({"A": .30, "B": .20, "C": .30, "USD_CASH": .20}, evidence)
    assert result["issuer_coverage"] == pytest.approx(.625)
    assert result["known_overlap"][0]["shared_weight"] == pytest.approx(.20)
    assert result["duration_covered_capital"] == pytest.approx(.30)
    assert result["covered_capital_duration_years"] == pytest.approx(5.)


def test_forward_maturity_requires_four_more_completed_weekly_closes():
    from datetime import datetime, timezone

    from portfolio_prospective_experiment import future_closes, outcome

    entry, exit_ = future_closes(datetime(2026, 12, 9, 17, tzinfo=timezone.utc))
    assert entry == "2026-12-11"
    assert exit_ > entry
    assert outcome([100., 100.], [110., 90.], [.6,.4], 0) == pytest.approx(.02)
    assert outcome([100., 100.], [110., 90.], [.6,.4], 15) < .02


def test_fx_stress_is_available_only_with_reconciled_full_risky_coverage():
    from portfolio_holdings_diagnostics import fx_illustration

    exposure = {"covered_risky_fraction": 1., "exposures": {"currency": {"USD": .5, "EUR": .3}}}
    assert fx_illustration(exposure, .8)["illustrative_return"] == pytest.approx(-.03)
    exposure["covered_risky_fraction"] = .9
    assert fx_illustration(exposure, .8) is None
