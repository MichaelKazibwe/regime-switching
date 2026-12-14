import pandas as pd
import pytest

from fourregimestrategies import FourMacroStrategies
from strategy_challenges import ChallengePolicy, INFLATION_SHOCKS, exposure_events, inflation_reprice


def test_challenge_policy_preserves_original_configuration():
    base = FourMacroStrategies()
    comparison = ChallengePolicy(base)
    comparison.config["strategies"]["defensive_growth"]["trend_overlay"] = False
    assert base.config["strategies"]["defensive_growth"]["trend_overlay"] is True


def test_inflation_shocks_reconcile_and_unknown_assets_fail_closed():
    weights = {"TLT": .25, "TIP": .25, "GLD": .25, "USD_CASH": .25}
    demand = inflation_reprice(weights, INFLATION_SHOCKS["demand_inflation"])
    tightening = inflation_reprice(weights, INFLATION_SHOCKS["real_rate_tightening"])
    assert demand["contributions"]["nominal_duration"] == pytest.approx(-.04)
    assert demand["contributions"]["real_duration"] == pytest.approx(-.004875)
    assert demand["return_estimate"] == pytest.approx(sum(demand["contributions"].values()))
    assert tightening["return_estimate"] < demand["return_estimate"]
    assert inflation_reprice({"DBMF": 1.}, INFLATION_SHOCKS["demand_inflation"])["return_estimate"] is None


def test_exit_diagnostic_excludes_fill_day_and_marks_unresolved_windows():
    days = pd.bdate_range("2026-01-02", periods=30)
    market = pd.Series(.01,index=days)
    market.iloc[2] = -.30
    trades = [{"date":str(days[i].date()),"weights":{"SPY":w}}
              for i,w in [(0,.6),(2,.4),(24,.2)]]
    assert exposure_events(trades,market) == dict(exits=2,exits_followed_by_rebound=1,unresolved_exits=1)


def test_equity_ablation_retains_total_budget_and_non_equity_proportions():
    from strategy_challenges import flatten_defensive_equity
    base = FourMacroStrategies()
    comparison = ChallengePolicy(base)
    flatten_defensive_equity(comparison)
    original = base.config["strategies"]["defensive_growth"]["risk_budgets"]
    modified = comparison.config["strategies"]["defensive_growth"]["risk_budgets"]
    assert len({row[0] for row in modified.values()}) == 1
    assert len({row[0] for row in original.values()}) > 1
    for name, row in modified.items():
        assert sum(row) == pytest.approx(1)
        assert row[1]/row[2] == pytest.approx(original[name][1]/original[name][2])


def test_cash_matched_strategy_replay_withholds_edge_when_risk_differs():
    import numpy as np
    from strategy_promotion import cash_matched_comparison

    dates = pd.bdate_range("2026-01-02", periods=4)
    daily = pd.DataFrame({"SPY":[0., .1, .02, -.03], "IEF":[0., -.1, .01, .01]},index=dates)
    states = {dates[0]:dict(symbols=["SPY","IEF"], covariance=np.diag([.04,.01]))}
    left = [{"date":str(dates[1].date()),"weights":{"SPY":.8}}]
    right = [{"date":str(dates[1].date()),"weights":{"IEF":.5}}]
    cash = pd.Series(.0001,index=dates[1:])
    result = cash_matched_comparison(daily, states, left, right, cash, 40)
    assert result["risky_dates"] == 1
    assert result["risk_matched_dates"] == 0
    assert result["net_return_advantage"] is None
    assert result["cash_only_return"] == pytest.approx((1.0001**3)-1)
    assert result["turnover"][0] == pytest.approx(result["turnover"][1])


def test_defensive_round_trip_prices_after_exit_and_includes_reentry_cost():
    from strategy_promotion import exit_receipts, real_shock

    dates = pd.bdate_range("2026-01-02", periods=6)
    market = pd.Series([0., .9, -.1, .02, 0., 0.],index=dates)
    trades = [dict(date=str(dates[i].date()), weights={"SPY":w}) for i,w in [(0,.6),(1,.4),(3,.6),(4,.3)]]
    closed, pending = exit_receipts(trades, market, {"SPY"}, 40)
    assert closed["reentry_date"] == str(dates[3].date())
    assert closed["losses_avoided"] == pytest.approx(.2*(1-.9*1.02))
    assert closed["net_exit_benefit"] == pytest.approx(.2*(1-.9*1.02)-.0016)
    assert pending["net_exit_benefit"] is None
    assert real_shock(.05,.04,.5,40) == pytest.approx(1.05*.998/1.04-1)


def test_strategy_rules_pair_costs_and_require_reviewed_shock_inputs():
    from strategy_arm_protocol import qualified_cost_pair, reviewed_inflation_shock
    proof = dict(metric=.006,risky_turnover=.8,sealed=True,inputs_verified=True,pair_matched=True,complete=True)
    pair = {"15":proof,"40":dict(proof,metric=.004)}
    assert qualified_cost_pair("economic_balance",pair) == dict(status="QUALIFIED_WINDOW",meets=False)
    pair["40"]["pair_matched"] = False
    assert qualified_cost_pair("economic_balance",pair)["status"] == "UNQUALIFIED"
    factors = dict(weight=1.,nominal_duration_years=0.,real_duration_years=6.,spread_duration_years=0.,
                   equity_beta=0.,gold_beta=0.,commodity_beta=0.,non_usd_unhedged=.2,annual_hedge_carry=.003)
    evidence = dict(records={"TIP":{"constituents":[factors]}})
    shock = reviewed_inflation_shock({"TIP":.5},INFLATION_SHOCKS["real_rate_tightening"],evidence,
                                     {"unknown_symbols":[]})
    assert shock["return_estimate"] == pytest.approx((-.013*6-.06*.2-.003)*.5)
    del factors["annual_hedge_carry"]
    assert reviewed_inflation_shock({"TIP":.5},INFLATION_SHOCKS["real_rate_tightening"],evidence,
                                     {"unknown_symbols":[]})["return_estimate"] is None


def test_forward_strategy_gate_rejects_duplicate_and_unmatured_receipts():
    from datetime import datetime, timezone
    from strategy_arm_protocol import evaluate_windows
    from strategy_integrity import fingerprint
    from strategy_promotion import RULES
    design = dict(registration_time="2026-12-14T00:00:00+00:00",rules=RULES,execution_enabled=False,
                  windows=[dict(first_close="2027-01-08",last_close="2027-04-09")])
    design["design_id"] = fingerprint(design)
    now = datetime(2027,4,10,tzinfo=timezone.utc)
    summary = evaluate_windows(design,[],now=now)
    assert summary["strategies"]["economic_balance"]["status"] == "INSUFFICIENT_QUALIFIED_EVIDENCE"
    row = dict(strategy="economic_balance",first_close="2027-01-08",last_close="2027-04-09",
               sealed_at="2027-04-09T12:00:00+00:00",design_id=design["design_id"])
    with pytest.raises(ValueError,match="not completed"):
        evaluate_windows(design,[dict(row,outcome_id=fingerprint(row))],now=now)
    row["sealed_at"] = "2027-04-09T22:00:00+00:00"
    receipt = dict(row,outcome_id=fingerprint(row))
    with pytest.raises(ValueError,match="Duplicate"):
        evaluate_windows(design,[receipt,receipt],now=now)
