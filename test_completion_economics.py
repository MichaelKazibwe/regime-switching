import numpy as np
import pandas as pd
import pytest

import portfolio_research as study
from portfolio_mandate_checks import funding_constraint, funding_ladder


def test_replayed_illustration_not_an_account():
    opening = 100000 * 0.5323558107141587
    rows = funding_ladder(
        "2026-12-24",
        opening - 5000,
        [(2, 15000), (6, 20000), (13, 25000)],
        0.03,
        settlement_sessions=2,
    )
    assert funding_constraint(opening, 5000, rows, "cash_shortfall")[
        "additional_opening_cash"
    ] == pytest.approx(11764.42, abs=0.005)
    assert funding_constraint(opening, 5000, rows, "bill_shortfall")[
        "additional_opening_cash"
    ] == pytest.approx(11505.63, abs=0.005)


def test_dated_replay_drift_next_fill_and_costs(monkeypatch):
    hist = pd.DataFrame(
        {"A": [0.0] * 105 + [0.2, 0.1]},
        index=pd.date_range("2020-01-03", periods=107, freq="W-FRI"),
    )
    seen = []

    def allocate(observed, policy, **kwargs):
        seen.append((observed.index[-1], kwargs["previous_weights"][0]))
        return (np.array([0.5]),)

    monkeypatch.setattr(study, "allocate", allocate)
    rates = dict.fromkeys(hist.index, 0.001)
    targets = {}
    report = study.replay(
        hist, {}, estimator="incumbent", dated_cash=rates, targets=targets
    )
    assert list(targets) == list(hist.index[-2:])
    assert seen[0][1] == 0 and seen[1][1] == pytest.approx(0.5)
    assert report["rows"][0]["return_value"] == pytest.approx(0.001)
    assert report["trading_costs"] == pytest.approx(report["turnover"] * 0.0015)
    assert report["metrics"]["total_return"] == pytest.approx(
        report["invested_pnl"] + report["cash_interest"] - report["trading_costs"]
    )
    for changes in (
        dict(dated_cash={}),
        dict(dated_cash=rates, cash_annual=0.03),
        dict(dated_cash=rates, opportunity={}),
    ):
        with pytest.raises(ValueError):
            study.replay(hist, {}, estimator="incumbent", **changes)


def test_research_statistics_and_shrinkage():
    from completion_research import performance
    from completion_diagnostics import blocks, shrink

    x = np.arange(52) / 10000
    assert performance(x, x, x, 1)["sharpe"] is None
    assert performance(x, x, x, 1)["total_return"] == pytest.approx(np.prod(1 + x) - 1)
    assert all(v["p95"] == v["p05"] == 0 for v in blocks(x, x).values())
    assert shrink([0.08], [0.04], 0.25, uncertainty=0.01, kappa=2)[0] == pytest.approx(
        0.05
    )
    with pytest.raises(ValueError):
        shrink([0.08], [0.04], 1.01)
    with pytest.raises(ValueError):
        blocks(x[:-1], x[:-1])


def test_covariance_excludes_target():
    from completion_diagnostics import risk_forecasts

    data = pd.DataFrame(
        np.random.default_rng(42).normal(size=(106, 3)),
        index=pd.date_range("2020-01-03", periods=106, freq="W-FRI"),
    )
    first = risk_forecasts(data)
    data.iloc[104] += 100
    changed = risk_forecasts(data)
    for name in first:
        a, b = [d[name]["origins"][0] for d in (first, changed)]
        assert a["variance"] == b["variance"]
        assert a["realized"] != b["realized"]


def test_scorecard_rejects_bad_accounting_and_leverage():
    from completion_scorecard import score

    dates = (
        pd.date_range("2022-01-07", periods=52, freq="W-FRI")
        .strftime("%Y-%m-%d")
        .tolist()
    )
    history = dict(
        rows=[dict(date=d, return_value=0) for d in dates],
        targets={d: {"X": 0} for d in dates[1:]},
        metrics=dict(total_return=0, excess_cash=0, excess_benchmark=0),
        invested_pnl=0,
        cash_interest=0,
        trading_costs=0,
        modeled_tax=0,
        turnover=0,
        same_decisions_fee_grid={"15": {"total_return": 0}},
    )
    refs = [
        dict(
            label=k,
            status="HISTORICAL_DIAGNOSTIC",
            result=dict(weeks=52, total_return=0),
        )
        for k in ("Candidate", "USD cash proxy", "Reference")
    ]
    assert score("example", history, refs)["last_target_cash"] == 1
    with pytest.raises(ValueError, match="wealth"):
        score("example", dict(history, cash_interest=0.01), refs)
    history["targets"][dates[-1]]["X"] = 1.01
    with pytest.raises(ValueError, match="capital"):
        score("example", history, refs)
