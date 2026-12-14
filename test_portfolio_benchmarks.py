import numpy as np
import pandas as pd
import pytest

from macrovintage import MacroVintageData
from portfolio_benchmarks import cash_accruals, cap_weights
from weekly_portfolios import POLICIES, replay


def test_pricing_cash_from_prior_known_vintage_without_lookahead():
    vintage = MacroVintageData(pd.DataFrame([
        {"date":"2026-12-03","realtime_start":"2026-12-03","value":3.65},
        {"date":"2026-12-04","realtime_start":"2026-12-04","value":7.30},
        {"date":"2026-12-03","realtime_start":"2026-12-14","value":14.60},
    ]))
    dates = pd.to_datetime(["2026-12-04","2026-12-07","2026-12-14","2026-12-21"])
    rates, evidence = cash_accruals(dates,vintage)
    assert rates[dates[1]] == pytest.approx(.0003)
    assert rates[dates[2]] == pytest.approx(.0014)
    assert dates[3] not in rates
    assert evidence[-1]["status"] == "MISSING_OR_STALE"


def test_replay_preserves_cash_carry_and_reconciles_costs():
    h = pd.DataFrame({"SPY":.01},index=pd.date_range("2023-01-06",periods=156,freq="W-FRI"))
    rates = {day:.001 for day in h.index[104:]}
    cash = replay(h,POLICIES["medium"],fixed=np.zeros(1),cash_returns=rates)
    assert cash["total_return"] == pytest.approx(1.001**52-1)
    assert cash["cash_interest"] == pytest.approx(cash["total_return"])
    assert cash["invested_pnl"] == cash["trading_costs"] == 0
    mixed = replay(h,POLICIES["medium"],fixed=np.array([.6]),cash_returns=rates)
    assert mixed["trading_costs"] > 0
    assert mixed["invested_pnl"]+mixed["cash_interest"]-mixed["trading_costs"] == pytest.approx(mixed["total_return"])
    assert cap_weights(h,np.array([1.]),.02) == pytest.approx([1.])
