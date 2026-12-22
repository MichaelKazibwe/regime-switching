import json
import math

import pytest

from cycle_reconciliation import reconcile


def test_reconcile_initial_loss_and_reject_wrong_high_water_mark(tmp_path):
    source = dict(status="RESEARCH_BENCHMARK", benchmark_id="fixture", execution_enabled=False,
                  promotion_enabled=False, protocol={"test_start": "2026-01-05"},
                  market_session="2026-01-06", reconciliation={"sessions": 2},
                  test=dict(total_return=-.01, cagr=.99 ** 126 - 1, maximum_drawdown=-.1,
                            annual_volatility=math.sqrt(.02 * 252), annual_turnover=126,
                            daily_expected_shortfall95=.1))
    (tmp_path / "benchmark.json").write_text(json.dumps(source))
    path = tmp_path / "held-out-test.csv"
    path.write_text("date,equity,return,cash,turnover,drawdown\n"
                    "2026-01-05,0.9,-0.1,0,1,-0.1\n2026-01-06,0.99,0.1,0,0,-0.01\n")
    assert reconcile(tmp_path)["status"] == "RECONCILED_DAILY_PATH"
    path.write_text(path.read_text().replace(",1,-0.1", ",1,0"))
    with pytest.raises(ValueError, match="high-water"):
        reconcile(tmp_path)
