import json

import numpy as np
import pandas as pd
import pytest

from portfolio_recession_model import average_tail, episode_ids, fit_predict, historical_paths
from portfolio_resilience import resilience
from portfolio_resilience_optimizer import solve
from strategy_integrity import canonical


def test_episode_labels_exclude_the_peak_and_include_trough():
    for month, expected in (("2020-02", ()), ("2020-03", ("2020-02",)),
                            ("2020-04", ("2020-02",)), ("2020-05", ())):
        period = pd.Period(month, "M")
        assert episode_ids(period, period) == expected
    assert episode_ids(pd.Period("2020-02", "M"),pd.Period("2020-03", "M")) == ("2020-02",)


def test_vintage_model_returns_directional_probabilities_and_exact_fractional_tail():
    x = np.arange(-12.,12.)[:,None]
    y = (x[:,0]<0).astype(float)
    assert fit_predict(x,y,[-10],columns=1) > fit_predict(x,y,[10],columns=1)
    assert average_tail([.3,.2,.1], .5) == pytest.approx((.3+.5*.2)/1.5)


def test_actual_wealth_paths_capture_recovery_and_exclude_missing_closes():
    dates = pd.date_range("2020-02-28",periods=3,freq="W-FRI")
    frame = pd.DataFrame({"SPY":[100.,50.,100.]},index=dates)
    weights = {"SPY":.8,"USD_CASH":.2}
    result = historical_paths(frame,weights,"2020-03-13",2)
    assert result["historical_worst_drawdown"] == pytest.approx(.4)
    assert result["historical_episode_average_loss"] == pytest.approx({"2020-02":0.})
    assert result["conditional_forecast_loss"] is None
    assert historical_paths(frame.drop(dates[1]),weights,"2020-03-13",2)["observations"] == 0


def test_stress_optimizer_sells_risky_holding_selectively_and_reconciles_costs():
    proposal = dict(
        context=dict(context_id="context",revision="revision",price_as_of="2026-12-04",currency="USD"),
        review_revision="review",cash=.2,weights={"SPY":.4,"IEF":.4,"USD_CASH":.2},
        allocations=[dict(symbol="SPY",weight=.4,bucket="equity"),dict(symbol="IEF",weight=.4,bucket="government"),
                     dict(symbol="USD_CASH",weight=.2,bucket="cash")],mandate=dict(cash_floor=.2,equity_ceiling=.6),
    )
    proposal["resilience"] = resilience(proposal)
    result = solve(proposal,10000,0,1100,15)
    assert result["status"] == "FEASIBLE"
    assert result["weights"]["SPY"] < result["weights"]["IEF"]
    assert sum(result["weights"].values()) == pytest.approx(1)
    assert min(result["returns"]) >= -.11-1e-8
    restored = json.loads(canonical(proposal))
    assert solve(restored,10000,0,1100,15) == result
    nav_fraction = 1 - result["cost_dollars"]/10000
    for scenario, actual in zip(proposal["resilience"]["scenarios"],result["returns"],strict=True):
        shocks = proposal["resilience"]["shocks"][scenario["name"]]
        expected = nav_fraction * sum(result["weights"][row["symbol"]]*shocks[row["bucket"]]
                                      for row in proposal["allocations"]) - result["cost_dollars"]/10000
        assert actual == pytest.approx(expected)
    assert result["cost_dollars"] == pytest.approx(result["turnover"]*10000*.0015)
    assert solve(proposal,10000,10001,10000,15)["status"] == "INFEASIBLE"
    assert solve(proposal,10000,0,0,15)["minimum_loss_dollars"] > 0
    assert solve(proposal,10000,0,0,0)["weights"]["USD_CASH"] == pytest.approx(1.)


def test_named_stress_contributions_reconcile_and_turnover_cap_blocks_reallocation():
    proposal = dict(
        context=dict(context_id="context",revision="revision",price_as_of="2026-12-04",currency="USD"),
        review_revision="review",cash=.2,weights={"SPY":.8,"USD_CASH":.2},
        allocations=[dict(symbol="SPY",weight=.8,bucket="equity"),
                     dict(symbol="USD_CASH",weight=.2,bucket="cash")],mandate={},
    )
    proposal["resilience"] = resilience(proposal)
    for row in proposal["resilience"]["scenarios"]:
        assert sum(row["contributions"].values()) == pytest.approx(row["current_return"])
    assert solve(proposal,10000,0,500,15,{"max_turnover":0})["status"] == "INFEASIBLE"
    outcome = solve(proposal,10000,0,5000,15,{"max_equity":.4})
    assert outcome["weights"]["SPY"] == pytest.approx(.4)
    assert "Entered equity ceiling" in outcome["binding"]
