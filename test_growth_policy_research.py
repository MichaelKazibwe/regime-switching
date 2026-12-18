import numpy as np
import pandas as pd
import pytest

from growth_policy_research import growth_comparison, research_design
from growth_resilience import WEIGHTS


def test_reconstructed_growth_matches_both_anchors_and_preserves_reference():
    _,weights,sleeves=research_design()
    assert sleeves==dict(strategic_core=.70,diversifiers=.15,tactical_satellite=.10,liquidity=.05)
    assert sum(weights.values())==pytest.approx(1.)
    assert weights["VEA"]==pytest.approx(.22)
    assert sum(weights[s] for s in ("SPY","VEA","VWO"))==pytest.approx(.55)
    assert weights!=WEIGHTS


def test_common_history_research_refuses_gaps_and_reconciles_cost_and_cash():
    _,weights,_=research_design()
    symbols=sorted((set(weights)|set(WEIGHTS)|{"SPY","VEA","VWO","IEF","IGOV","TLT","GLD","DBC"})-{"USD_CASH"})
    sessions=pd.bdate_range("2020-01-02",periods=510)
    increments=np.random.default_rng(23).normal(.0002,.006,(len(sessions),len(symbols)))
    prices=pd.DataFrame(np.cumprod(1+increments,axis=0)*100,index=sessions,columns=symbols)
    report=growth_comparison(prices)
    assert report["status"]=="HISTORICAL_RESEARCH_ONLY"
    assert report["cash_gap_count"]==509
    assert report["overlap_of_sleeves"]==["VEA","VWO"]
    for row in report["comparisons"]["zero_yield_sensitivity"]["40"].values():
        assert row["total_return"]==pytest.approx(row["risky_pnl_as_initial_capital"]+
            row["cash_carry_as_initial_capital"]-row["cost_pct_initial_capital"])
    prices.loc[sessions[100],"SPY"]=np.nan
    assert growth_comparison(prices)["status"]=="UNAVAILABLE_COMMON_HISTORY"


def test_sourced_cma_and_correlated_views_shrink_to_prior_with_uncertainty():
    from capital_market_assumptions import planning_priors, research_posterior
    cutoff="2026-12-11T21:00:00+00:00"
    cash=dict(kind="cash",unit="annual_arithmetic_fraction",base_currency="USD",
              basis="SOURCED_PLANNING_PRIOR",source_id="synthetic",available_at=cutoff,
              components={"net_cash_yield":.03,"currency_return":0.})
    ref=planning_priors({"CASH":cash,"FUTURE":dict(cash,available_at="2026-12-12T00:00:00Z")},
                        decision_time=cutoff,base_currency="USD")
    assert ref["annual_nominal_returns"]=={"CASH":.03}
    assert ref["unavailable"]=={"FUTURE":"FUTURE_COMPONENT_EVIDENCE"}
    prior=np.array([.04,.02])
    cov=np.array([[.04,.01],[.01,.03]])
    control=research_posterior(prior,cov,tau=.1,decision_time=cutoff)
    assert control["posterior"]==pytest.approx(prior)
    view=dict(P=[[1.,-1.],[0.,1.]],Q=[.06,.025],Omega=[[.002,.0005],[.0005,.001]],
              status="REVIEWED_RESEARCH_VIEWS",available_at=cutoff,review_evidence_id="synthetic")
    result=research_posterior(prior,cov,tau=.1,decision_time=cutoff,views=view)
    weak=research_posterior(prior,cov,tau=.1,decision_time=cutoff,views=dict(view,Omega=np.array(view["Omega"])*10000))
    assert np.linalg.norm(weak["posterior"]-prior)<np.linalg.norm(result["posterior"]-prior)
    assert result["promotion_enabled"] is False
    with pytest.raises(ValueError,match="positive-definite"):
        research_posterior(prior,cov,tau=.1,decision_time=cutoff,views=dict(view,Omega=[[1,2],[2,1]]))


def test_signed_risk_with_hedging_zero_variance_and_reconciled_factors():
    from portfolio_exposures import variance_attribution

    loadings = np.array([[1.], [-.5], [0.]])
    factors = np.array([[.04]])
    residual = np.diag([.01, .001, 0.])
    cov = loadings @ factors @ loadings.T + residual
    result = variance_attribution([.65,.25,.10],cov,factor_loadings=loadings,
                                 factor_covariance=factors,residual_covariance=residual)
    assert result["signed_asset_shares"][1] < 0
    assert sum(result["signed_asset_shares"]) == pytest.approx(1.)
    assert sum(result["signed_factor_shares"]) + result["residual_share"] == pytest.approx(1.)
    assert variance_attribution([0.,0.,1.],cov)["signed_asset_shares"] is None
    with pytest.raises(ValueError,match="does not reconstruct"):
        variance_attribution([.65,.25,.1],cov,factor_loadings=loadings,
                            factor_covariance=factors,residual_covariance=np.eye(3))
