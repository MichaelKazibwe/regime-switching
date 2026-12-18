"""Check linked active return on synthetic fund observations."""

import pandas as pd
import pytest

from observed_replay_attribution import replay_allocation_selection


def test_replay_links_like_for_like_and_separates_trading_costs():
    dates = pd.date_range("2026-01-02", periods=5)
    returns = pd.DataFrame({"A":[0., .1, -.02, .02, 0.], "B":[0., .01, .01, -.02, 0.]}, index=dates)
    groups = {"A":"equity","B":"equity","USD_CASH":"cash"}
    cash = pd.Series(.001, index=dates)
    portfolio, benchmark = {"A":.8,"USD_CASH":.2}, {"B":1.}
    same = replay_allocation_selection(returns, groups, portfolio, portfolio, cash,
                                       rebalance_sessions=2,cost_bps=40)
    assert same["active_wealth_difference"] == pytest.approx(0.)
    assert same["active_implementation_cost"] == pytest.approx(0.)
    result = replay_allocation_selection(returns, groups, portfolio, benchmark, cash,
                                         rebalance_sessions=2,cost_bps=40)
    assert result["effects"]["selection"]["equity"] != 0
    assert result["active_implementation_cost"] != 0
    linked = sum(sum(row.values()) for row in result["effects"].values())
    assert linked+result["active_implementation_cost"] == pytest.approx(result["active_wealth_difference"])
