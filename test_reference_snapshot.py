from pilot_server import reference_with_snapshot, CloseMonitor
import pytest


@pytest.mark.parametrize(
    "bad",
    [None, "stale", "wrong_kind", "missing", "disagree", "bad_price", "not_dated"],
)
def test_retained_snapshot_requires_complete_same_close(bad):
    date = "2026-12-29"
    result = dict(status="UNAVAILABLE", expected=date, observation=None)
    rows = {s: dict(close=2.0, history=[[date, 2.0]]) for s in CloseMonitor.symbols}
    payload = dict(
        training=dict(market_session=date, captured_at=date + "T20:00:00+00:00"),
        latest_market=dict(
            session=date,
            kind="HISTORICAL_ADJUSTED_CLOSE_NOT_EXECUTABLE_QUOTES",
            instruments=rows,
        ),
    )
    if bad == "stale":
        result["expected"] = "2026-12-30"
    if bad == "wrong_kind":
        payload["latest_market"]["kind"] = "unverified"
    if bad == "missing":
        del rows["GLD"]
    if bad == "disagree":
        rows["SPY"]["history"][0][1] = 3
    if bad == "bad_price":
        rows["IEF"]["close"] = float("nan")
    if bad == "not_dated":
        payload["training"]["captured_at"] = None
    actual = reference_with_snapshot(result, payload)
    if bad:
        assert actual == result
    else:
        assert (
            actual["status"] == "RETAINED"
            and actual["observation"]["source"] == "VERIFIED_SNAPSHOT"
        )
        assert actual["observation"]["quotes"] == dict.fromkeys(
            CloseMonitor.symbols, 2.0
        )
        assert result["observation"] is None
    original = dict(result, status="CURRENT")
    assert reference_with_snapshot(original, payload) is original
