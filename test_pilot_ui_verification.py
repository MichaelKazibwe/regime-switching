"""Small deterministic tests of the visual comparison export verifier."""

import pytest

from pilot_ui_verification import reconcile_reference


@pytest.mark.parametrize("drawdown", [True, False])
def test_export_reconciliation_uses_window_and_independent_peaks(tmp_path, drawdown):
    payload = {
        "growth_resilience": {
            "chart": {
                "dates": ["2020-01-02", "2020-01-03", "2020-01-06", "2020-01-07"],
                "series": {
                    "Growth & Resilience": [200, 100, 120, 90],
                    "60/40 US": [110, 50, 40, 60],
                },
            }
        }
    }
    path = tmp_path / "comparison.csv"
    metric = "drawdown" if drawdown else "return"
    header = f"date,Growth & Resilience {metric} decimal,60/40 US {metric} decimal\n"
    rows = (
        ["2020-01-03,0,0", "2020-01-06,0,-0.2", "2020-01-07,-0.25,0"]
        if drawdown
        else ["2020-01-03,0,0", "2020-01-06,0.2,-0.2", "2020-01-07,-0.1,0.2"]
    )
    path.write_text(header + "\n".join(rows))
    assert reconcile_reference(payload, path, drawdown) == 3
    for bad in [
        rows[::2],
        rows[::-1],
        rows + rows[-1:],
        [*rows[:2], "2020-01-07,0,0"],
        [*rows[:2], "2020-01-07,nan,0"],
        [rows[0], "2020-01-06,0,-20", rows[2]],
    ]:
        path.write_text(header + "\n".join(bad))
        with pytest.raises(AssertionError):
            reconcile_reference(payload, path, drawdown)
