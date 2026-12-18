from datetime import datetime, timezone
from types import SimpleNamespace

import pandas as pd
import pytest

from audience_reporting import reporting_snapshot


def inputs():
    app = SimpleNamespace(
        payload={"training": {"market_session": "2026-07-07", "run_id": "daily"}},
        refresh_error=None, synthetic=True,
    )
    candidate = {
        "policy": {"label": "Model"},
        "allocations": [{"symbol": "SPY", "weight": .5}, {"symbol": "USD_CASH", "weight": .5}],
        "group_weights": {"equity": .5, "cash": .5},
    }
    weekly = dict(research_id="weekly", generated_at="2026-07-03T22:00:00+00:00",
                  market_session="2026-07-02", candidates={"model": candidate})
    prices = pd.DataFrame({"SPY": [100., 90.]}, index=pd.to_datetime(["2026-07-06", "2026-07-07"]))
    return app, weekly, prices


def test_reporting_cash_drawdown_and_forward_reference():
    app, weekly, prices = inputs()
    result = reporting_snapshot(app, "revision", "2026-07-07", weekly,
                                now=datetime(2026, 7, 7, 23, tzinfo=timezone.utc),
                                price_evidence=(prices, "2026-07-07T22:00:00+00:00"))
    model = result["models"]["model"]
    assert result["evidence_kind"] == "SYNTHETIC_QA"
    assert result["execution_enabled"] is False
    assert result["exceptions"] == []
    assert model["reference_session"] == "2026-07-06"
    assert model["day_return"] == pytest.approx(-.05)
    assert model["drawdown"] == pytest.approx(-.05)
    assert model["marked_cash"] == pytest.approx(.5 / .95)


def test_reporting_never_fills_missing_marks_or_hides_stale_data():
    app, weekly, prices = inputs()
    result = reporting_snapshot(app, "revision", "2026-07-08", weekly,
                                now=datetime(2026, 7, 8, 23, tzinfo=timezone.utc),
                                price_evidence=(prices.iloc[:1], None))
    assert len(result["exceptions"]) == 2
    assert result["models"]["model"]["status"] == "MISSING_OBSERVATIONS"
    assert result["models"]["model"]["day_return"] is None


def test_reporting_does_not_backdate_reference():
    app, weekly, prices = inputs()
    weekly["generated_at"] = "2026-07-07T21:00:00+00:00"
    result = reporting_snapshot(app, "revision", "2026-07-07", weekly,
                                now=datetime(2026, 7, 7, 23, tzinfo=timezone.utc),
                                price_evidence=(prices, None))
    assert result["models"]["model"]["status"] == "AWAITING_REFERENCE_CLOSE"
    assert result["models"]["model"]["day_return"] is None
