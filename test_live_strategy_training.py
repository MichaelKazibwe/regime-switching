from copy import deepcopy
import numpy as np
import pandas as pd
import pytest

from live_strategy_training import fit_classifier, walk_forward_forecasts
from strategy_training_data import usable_session
from training_macro import TrainingMacro
from macrovintage import MacroVintageData
from diversifiedregimepolicy import AllocationError
from test_four_macro_strategies import features, settings


@pytest.mark.parametrize(
    "stamp,expected",
    [
        ("2026-10-30T19:59:00Z", "2026-10-29"),
        ("2026-10-30T20:05:00Z", "2026-10-29"),
        ("2026-10-30T20:20:00Z", "2026-10-30"),
        ("2026-10-31T12:00:00Z", "2026-10-30"),
    ],
)
def test_completed_session_publication_buffer(stamp, expected):
    assert str(usable_session(pd.Timestamp(stamp).to_pydatetime()).date()) == expected


def test_frozen_scaler_labels_and_coefficients_ignore_later_data():
    rows = features(240)
    spec = settings()
    a, base, meta = fit_classifier(rows, 160, spec)
    changed = deepcopy(rows)
    for row in changed[161:]:
        for k in [
            "ip_growth",
            "unemployment_change",
            "inflation_change",
            "yield_curve",
            "trend",
            "breadth",
            "volatility",
            "credit_relative",
        ]:
            row[k] = 99999.0
    b, other, again = fit_classifier(changed, 160, spec)
    assert meta == again and np.allclose(base, other)
    assert meta["last_training_label_date"] < meta["freeze_date"]
    assert np.allclose(a[0].mean_, b[0].mean_)
    assert np.allclose(a[-1].coef_, b[-1].coef_)


def test_missing_macro_sessions_are_not_compressed_or_labeled():
    rows = features(120)
    rows[60]["macro_valid"] = False
    for key in ["ip_growth", "unemployment_change", "inflation_change", "yield_curve"]:
        rows[60][key] = None
    forecasts, scores = walk_forward_forecasts(rows, settings())
    assert not forecasts[pd.Timestamp(rows[60]["date"])]["input_valid"]
    assert not forecasts[pd.Timestamp(rows[60]["date"])]["enabled"]
    assert all(
        s["date"] != rows[60]["date"] and s["outcome_date"] != rows[60]["date"]
        for s in scores
    )
    for row in rows:
        p = forecasts[pd.Timestamp(row["date"])]
        assert np.isclose(sum(p["used"]), 1)
        if p["training_last_label_date"]:
            assert p["training_last_label_date"] < p["as_of"][:10]


def macro_fixture(drop_cpi=None, drop_u=None):
    m = object.__new__(TrainingMacro)
    m.data = {}
    m.times = {}
    m.cache = {}
    dates = pd.date_range("2024-01-01", "2026-09-01", freq="MS")
    for key in ["UNRATE", "CPIAUCSL", "INDPRO"]:
        values = 100 + np.arange(len(dates)) * 0.1
        frame = pd.DataFrame(
            {
                "date": dates,
                "realtime_start": dates + pd.Timedelta(days=35),
                "value": values,
            }
        )
        if key in {"UNRATE", "CPIAUCSL"}:
            frame = frame[frame.date != pd.Timestamp("2025-10-01")]
        if key == "CPIAUCSL" and drop_cpi:
            frame = frame[frame.date != pd.Timestamp(drop_cpi)]
        if key == "UNRATE" and drop_u:
            frame = frame[frame.date != pd.Timestamp(drop_u)]
        m.data[key] = MacroVintageData(frame)
    daily = pd.bdate_range("2024-01-01", "2026-10-28")
    for key, level in [("DGS10", 4.0), ("DGS3MO", 3.5)]:
        m.data[key] = MacroVintageData(
            pd.DataFrame(
                {
                    "date": daily,
                    "realtime_start": daily + pd.Timedelta(days=1),
                    "value": level,
                }
            )
        )
    for key, data in m.data.items():
        m.times[key] = (
            pd.DatetimeIndex(sorted(data.releases.available_at.unique()))
            .as_unit("ns")
            .asi8
        )
    return m


def test_exact_period_features_do_not_fill_unneeded_missing_month():
    f = macro_fixture().features("2026-10-29T20:00:00Z")
    assert f["observation_dates"]["UNRATE"] == "2026-09-01"
    assert f["yield_curve"] == pytest.approx(0.5)
    assert np.isfinite(f["inflation_yoy"])


@pytest.mark.parametrize(
    "kwargs", [{"drop_cpi": "2025-09-01"}, {"drop_u": "2026-05-01"}]
)
def test_required_missing_macro_period_is_fail_closed(kwargs):
    with pytest.raises(AllocationError, match="Missing required"):
        macro_fixture(**kwargs).features("2026-10-29T20:00:00Z")


def test_unavailable_macro_quarantines_strategy_to_cash_without_fabricated_labels():
    from test_goal_portfolio import inputs
    from fourregimestrategies import FourMacroStrategies
    from fourstrategysimulation import simulate_strategy

    _, prices, daily, states = inputs()
    for state in states.values():
        state["macro_unavailable"] = True
        state["signal"]["macro_unavailable"] = True
        state["signal"]["macro_forecast"] = {
            "as_of": state["signal"]["as_of"],
            "used": [0.25] * 4,
        }
    frame, _, audit = simulate_strategy(
        prices,
        daily,
        states,
        FourMacroStrategies(),
        {"strategy": "economic_balance", "volatility_ceiling": 0.06},
    )
    assert (frame.cash == 1).all() and (frame["return"] == 0).all()
    assert set(frame.macro_quadrant) == {"DATA_UNAVAILABLE"}
    assert audit["rejections"] == []


@pytest.mark.parametrize("failure", [None, "conflict", "nan", "wrong_day", "missing_symbol"])
def test_observed_penultimate_close_only(tmp_path, failure):
    from strategy_training_data import recover_provider_session

    days = pd.to_datetime(["2026-12-17", "2026-12-18", "2026-12-21", "2026-12-22",
                           "2026-12-23", "2026-12-24", "2026-12-28"])
    data = pd.DataFrame({"A": np.arange(7.) + 10, "B": np.arange(7.) + 12}, index=days)
    original = data.drop(days[-2])

    def download(symbols, **kwargs):
        assert kwargs["end"] == "2026-12-28" and kwargs["threads"] is False
        frame = data.iloc[-5:-1].copy()
        if failure == "conflict":
            frame.iloc[0, 0] += 1
        if failure == "nan":
            frame.iloc[-1, 0] = np.nan
        if failure == "wrong_day":
            frame.index = days[-4:]
        if failure == "missing_symbol":
            frame = frame.drop(columns="B")
        return pd.concat({"Close": frame}, axis=1)

    if failure:
        with pytest.raises(ValueError, match="provider retry"):
            recover_provider_session(original, days[-1], download, tmp_path)
        assert not list(tmp_path.iterdir())
    else:
        recovered, evidence = recover_provider_session(original, days[-1], download, tmp_path)
        pd.testing.assert_frame_equal(data, recovered)
        assert evidence[0].is_file()
        for other in (data, original.iloc[:-1], original.drop(days[-3])):
            result, files = recover_provider_session(other, days[-1], None, tmp_path)
            assert result is other and not files


def test_archived_observation_requires_matching_session_hash_and_adjustments(tmp_path):
    import json
    from strategy_integrity import file_hash
    from strategy_training_data import recover_provider_session

    days = pd.to_datetime(["2026-12-17", "2026-12-18", "2026-12-21", "2026-12-22",
                           "2026-12-23", "2026-12-24", "2026-12-28"])
    data = pd.DataFrame({"XLV": np.arange(7.) + 20}, index=days)
    prices = tmp_path / "prices.csv"
    data.iloc[:-1].to_csv(prices)

    def save(name, **fields):
        path = tmp_path / name
        path.write_text(json.dumps(fields))
        return str(path)

    session = "2026-12-24"
    capture = save("capture.json", price_session=session, base_currency="USD",
                   files={"prices.csv": file_hash(prices)})
    report = save("report.json", market_session=session, capture_sha256=file_hash(capture))
    bundle = save("bundle.json", capture=capture, training_report=report)
    pointer = save("latest.json", market_session=session, bundle=bundle, bundle_sha256=file_hash(bundle))

    def download(*args, **kwargs):
        retry = data.iloc[-5:-1].copy()
        retry.iloc[-1] = np.nan
        return pd.concat({"Close": retry}, axis=1)

    current = data.drop(days[-2])

    def recover(frame):
        return recover_provider_session(frame, days[-1], download, tmp_path, pointer=pointer)

    recovered, evidence = recover(current)
    pd.testing.assert_frame_equal(data, recovered)
    assert file_hash(capture) in evidence[0].name
    with pytest.raises(ValueError, match="Conflicting"):
        recover(current + 1)
    prices.write_text("changed")
    with pytest.raises(ValueError, match="price hash"):
        recover(current)


@pytest.mark.parametrize("case", ["missing", "partial", "conflict", "blank", "future", "intact"])
def test_latest_close_retry_requires_adjusted_overlap(tmp_path, monkeypatch, case):
    import pandas_market_calendars as mcal
    import strategy_training_data as module

    monkeypatch.setattr(module, "DIVERSIFIED_ASSETS", ["A", "B"])
    days = mcal.get_calendar("NYSE").schedule("2026-12-10", "2026-12-24").index
    panel = pd.DataFrame({"A": np.arange(len(days)) + 5., "B": 6.}, index=days)
    original = panel.copy()
    if case == "missing":
        original = panel.iloc[:-1]
    elif case != "intact":
        original.iloc[-1, 0] = np.nan

    def retry(symbols, **options):
        assert case != "intact" and options["threads"] is False
        assert symbols == (["A", "B"] if case == "missing" else ["A"])
        frame = panel[symbols].copy()
        if case == "conflict":
            frame.iloc[0, 0] += 1
        if case == "blank":
            frame.iloc[-1, 0] = np.nan
        if case == "future":
            frame.loc[pd.Timestamp("2026-12-28")] = 17.
        return pd.concat({"Close": frame}, axis=1)

    if case in {"conflict", "blank", "future"}:
        with pytest.raises(ValueError):
            module.recover_latest_close(original, days[-1], retry, tmp_path)
        assert not list(tmp_path.iterdir())
    else:
        result, evidence = module.recover_latest_close(original, days[-1], retry, tmp_path)
        pd.testing.assert_frame_equal(result, panel, check_freq=False)
        assert len(evidence) == int(case != "intact")
