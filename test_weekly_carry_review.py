import numpy as np
import pandas as pd
import pytest
from weekly_carry_review import paths, projections, verify_control


def test_full_cash_no_trades_and_actual_days():
    rates = paths("2026-01-02", 0.04)
    assert np.all(rates["zero"] == 0)
    h = pd.DataFrame({"A": np.zeros(156)})
    for name, rate in [("flat", 0.04), ("plus_200bp", 0.06), ("minus_200bp", 0.02)]:
        result = projections(
            h, np.array([0.0]), cash_weekly_returns=rates[name], fee=0.004
        )
        for t, metrics in result.items():
            assert metrics["median_return"] == pytest.approx(
                (1 + rate * 7 / 365) ** int(t) - 1
            )
    with pytest.raises(ValueError):
        paths("2026-01-02", float("nan"))


def test_control_rejects_missing_or_changed_figures():
    ref = {"52": {"median_return": 0.05}}
    verify_control(ref, ref)
    for data in [{}, {"52": {}}, {"52": {"median_return": 0.0501}}]:
        with pytest.raises(ValueError):
            verify_control(data, ref)
