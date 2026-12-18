"""Deterministic synthetic cases for the research diagnostics."""

import numpy as np
import pandas as pd
import pytest

from portfolio_attribution_research import currency_attribution, paired_history


def test_paired_blocks_preserve_a_shared_return_path():
    series = pd.Series(np.tile([.01, -.02, .015], 30))
    report = paired_history(series, series, block_lengths=(5, 21), draws=100)
    assert report["observed_annualized_difference"] == 0.
    assert report["block_intervals"]["5"]["lower"] == report["block_intervals"]["5"]["upper"] == 0.
    assert report["block_intervals"]["21"]["lower"] is None
    with pytest.raises(ValueError, match="chronological"):
        paired_history(series, series[::-1], draws=100)


def test_paired_blocks_reproduce_the_seed_and_difference():
    reference = pd.Series(np.tile([.01, -.02, .015], 30))
    candidate = reference + .001
    result = paired_history(candidate, reference, block_lengths=(5,), draws=100)
    assert result == paired_history(candidate, reference, block_lengths=(5,), draws=100)
    assert result["block_intervals"]["5"]["lower"] > 0
    expected = ((1+candidate).prod()**(252/90)-(1+reference).prod()**(252/90))
    assert result["observed_annualized_difference"] == pytest.approx(expected)


def test_currency_interaction_and_period_linking_reconcile():
    local = pd.DataFrame({"foreign":[.10, -.10], "cash":[.01, .01]})
    fx = pd.DataFrame({"foreign":[-.20, .20], "cash":[0., 0.]})
    weights = pd.DataFrame({"foreign":[.5, .5], "cash":[.5, .5]})
    fees = pd.Series([-.001, -.002])
    result = currency_attribution(local, fx, weights, fees)
    assert result["total_return"] == pytest.approx((1-.056)*(1+.043)-1)
    assert result["contribution"]["interaction"] == pytest.approx(-.01*(1+.944))
    assert sum(result["contribution"].values()) == pytest.approx(result["total_return"])
    with pytest.raises(ValueError, match="axes"):
        currency_attribution(local, fx[["cash","foreign"]], weights, fees)


def test_brinson_effects_link_to_wealth_and_preserve_cash():
    from performanceattribution import PerformanceAttribution

    portfolio_weights = pd.DataFrame({"equity":[.75, .40], "cash":[.25, .60]})
    benchmark_weights = pd.DataFrame({"equity":[.50, .50], "cash":[.50, .50]})
    portfolio_returns = pd.DataFrame({"equity":[.12, -.18], "cash":[.01, .01]})
    benchmark_returns = pd.DataFrame({"equity":[.10, -.20], "cash":[.01, .01]})
    engine = PerformanceAttribution()
    result = engine.allocation_selection(portfolio_weights, benchmark_weights,
                                         portfolio_returns, benchmark_returns)
    expected = (1+.0925)*(1-.066)-(1+.055)*(1-.095)
    assert result["active_wealth_difference"] == pytest.approx(expected)
    assert sum(sum(row.values()) for row in result["effects_by_group"].values()) == pytest.approx(expected)
    assert result["effects_by_group"]["cash"]["selection"] == 0
    with pytest.raises(ValueError, match="fully funded"):
        engine.allocation_selection(portfolio_weights*.8, benchmark_weights,
                                    portfolio_returns, benchmark_returns)
