"""Deterministic P0 fixtures. No quotes, prices or approvals in this file are live."""

from datetime import date, timedelta

import numpy as np
import pytest

from clientmandate import CashRate
from investment_policy import BUCKETS, assess_policy, strategic_family
from portfolio_benchmarks import cash_rate_sensitivities
from portfolio_mandate_checks import priced_funding_ledger
from strategy_arm_protocol import governance_scorecard, HARD_GATES, SCORECARD_WEIGHTS, validation_partition


AS_OF = "2026-12-11T21:00:00+00:00"


def test_research_policy_anchors_validate_and_missing_policy_blocks():
    family=strategic_family()
    assert len(family["policies"])==7
    assert family["policies"]["growth_resilience"]["weights"]["equity"]==.55
    assert assess_policy({"schema_version":1}).status=="INCOMPLETE_MANDATE"
    policy=dict(schema_version=1,mandate_id="fixture",version="v1",investor_type="example",
                base_currency="EUR",liability_currencies=["EUR"],horizon_years=5,objective="purchasing power",
                target_basis="real",target_return=.02,liabilities=[],minimum_liquidity={"EUR":0},
                funding_reserve={"EUR":10},risk_capacity=.25,risk_tolerance=.15,maximum_drawdown=.2,tail_loss_budget=.1,
                approved_asset_classes=["cash_bills"],approved_instruments=["RESEARCH_EXAMPLE"],
                strategic_policy={bucket:float(bucket=="cash_bills") for bucket in BUCKETS},
                policy_bands={bucket:[0.,float(bucket=="cash_bills")] for bucket in BUCKETS},
                concentration_limits={"issuer":.2},factor_limits={"duration_years":4},leverage_allowed=False,
                shorting_allowed=False,turnover_budget=1.,cost_budget=.004,rebalancing_rule="calendar review",
                tax_eligibility="REVIEW_REQUIRED",approval_provenance={"status":"UNAPPROVED"})
    result=assess_policy(policy)
    assert result.status=="RESEARCH_REVIEW_REQUIRED" and result.payload()["execution_enabled"] is False
    policy["policy_bands"]["equity"]=[0.,.10]
    with pytest.raises(ValueError,match="infeasible"):
        assess_policy(policy)


def test_dated_mandate_funding_reconciles_cash_reserve_and_settlement():
    liabilities=[dict(due=due,currency="USD",amount=amount) for due,amount in (
        ("2026-12-25",15000),("2027-01-22",20000),("2027-03-12",25000))]
    args=dict(as_of=AS_OF,cash_accounts={"USD":{"opening_cash":56545,"reserve":5000}},obligations=liabilities)
    base=priced_funding_ledger(**args)["accounts"]["USD"]
    assert base["minimum_required_opening_cash"]==65000
    assert base["additional_opening_cash"]==8455
    assert base["first_unfunded_payment"]=="2027-03-12"
    assert base["discretionary_cash"]==0
    quote=dict(quote_id="SYNTHETIC_1",currency="USD",kind="INDIVIDUAL_MATURITY_SECURITY",
               evidence_status="VERIFIED_EXECUTABLE_QUOTE",settlement_source="TEST_ONLY",price_source="TEST_ONLY",
               quote_available_at=AS_OF,quote_expires_at="2026-12-12T21:00:00+00:00",maturity="2027-03-09",
               funds_available_on="2027-03-10",all_in_cost=20000,net_proceeds=25000)
    row=priced_funding_ledger(**args,quotes=[quote],settlement_buffer_days=2)["accounts"]["USD"]
    assert row["initial_commitment"]==25000
    assert row["minimum_required_opening_cash"]==60000
    blocked=priced_funding_ledger(**args,quotes=[dict(quote,funds_available_on="2027-03-12")])
    assert blocked["excluded_quotes"][0]["reason"]=="SETTLES_AFTER_ALL_PAYMENTS"
    foreign=priced_funding_ledger(**dict(args,obligations=[dict(liabilities[0],currency="EUR")]))
    assert foreign["accounts"]["EUR"]["status"]=="OPENING_CASH_UNAVAILABLE"
    assert foreign["execution_enabled"] is False


def test_prior_known_cash_accrues_weekend_in_currency_and_blocks_total_return():
    quote=CashRate("EUR",-.005,AS_OF,"synthetic",True)
    monday="2026-12-14T21:00:00+00:00"
    assert quote.dated_return(AS_OF,monday,currency="EUR",instrument_kind="DEPOSIT",
                              convention="ACT/365_SIMPLE")==pytest.approx(-.005*3/365)
    for currency,kind in [("USD","DEPOSIT"),("EUR","TOTAL_RETURN_FUND")]:
        with pytest.raises(ValueError):
            quote.dated_return(AS_OF,monday,currency=currency,instrument_kind=kind)
    with pytest.raises(ValueError,match="stale"):
        quote.dated_return("2026-12-21T21:00:00+00:00","2026-12-22T21:00:00+00:00",
                           currency="EUR",instrument_kind="DEPOSIT")
    paths=cash_rate_sensitivities(["2026-12-11","2026-12-14","2026-12-15"],.04,{"flat":[0.,0.]})
    assert paths["flat"]==pytest.approx([.04*3/365,.04/365])


def test_simulation_cash_carry_and_untouched_holdout_controls():
    from weekly_portfolios import projections
    from test_weekly_portfolios import history

    h=history()
    result=projections(h,np.zeros(h.shape[1]),fee=.004,funding_target=1.02,entry_delay_weeks=1,
                       cash_weekly_returns=np.full(156,.001))
    ratios=result["52"]["funding_shortfall"]["terminal_funding_ratios"]
    assert ratios["p50"]==pytest.approx(1.001**52/1.02)
    assert result["52"]["funding_shortfall"]["frequency"]==0
    dates=[(date(2020,1,1)+timedelta(days=i)).isoformat() for i in range(60)]
    receipt=validation_partition(dates,dates[20],dates[40],label_sessions=5,embargo_sessions=2)
    assert dates.index(receipt["train"][-1])+7 < 20
    assert dates.index(receipt["validation"][-1])+7 < 40
    assert dates.index(receipt["holdout"][-1])+5 == len(dates)-1
    ratings=dict.fromkeys(SCORECARD_WEIGHTS,10)
    for missing in HARD_GATES:
        passed=dict.fromkeys(set(HARD_GATES)-{missing},
                             dict(status="PASS",reviewer="fixture",evidence_id="fixture",independent=True))
        score=governance_scorecard(ratings,passed)
        assert score["score"]==100 and score["gates"][missing]=="UNKNOWN"
        assert score["promotion_enabled"] is False


def test_maturity_selection_does_not_buy_redundant_quotes():
    liabilities=[{"due":"2027-01-08","currency":"USD","amount":100.}]
    quote=dict(currency="USD",kind="INDIVIDUAL_MATURITY_SECURITY",maturity="2027-01-04",
               funds_available_on="2027-01-05",quote_available_at=AS_OF,quote_expires_at=AS_OF,
               evidence_status="VERIFIED_EXECUTABLE_QUOTE",settlement_source="TEST_ONLY",price_source="TEST_ONLY",
               net_proceeds=100.)
    args=dict(as_of=AS_OF,cash_accounts={"USD":{"opening_cash":115.,"reserve":10.}},
              obligations=liabilities,quotes=[dict(quote,quote_id="cheap",all_in_cost=90.),
                                             dict(quote,quote_id="expensive",all_in_cost=101.)],optimize_quotes=True)
    row=priced_funding_ledger(**args)["accounts"]["USD"]
    assert row["selected_quotes"]==["cheap"]
    assert row["minimum_required_opening_cash"]==100
    assert row["discretionary_cash"]==15


def test_research_surplus_solver_blocks_unfunded_and_checks_equity_boundary():
    from research_surplus import research_surplus_allocation

    weights = dict.fromkeys(BUCKETS, 0.)
    weights.update(equity=.4, cash_bills=.6)
    bands = {bucket:[0.,0.] for bucket in BUCKETS}
    bands.update(equity=[0.,.6],cash_bills=[.4,1.])
    policy = dict(schema_version=1,mandate_id="TEST",version="v1",investor_type="fixture",
        base_currency="USD",liability_currencies=["USD"],horizon_years=1.,objective="return",
        target_basis="nominal",target_return=.03,liabilities=[],minimum_liquidity={"USD":0},
        funding_reserve={"USD":0},risk_capacity=.6,risk_tolerance=.3,maximum_drawdown=.3,tail_loss_budget=.6,
        approved_asset_classes=["equity","cash_bills"],approved_instruments=["STOCK","CASH"],
        strategic_policy=weights,policy_bands=bands,concentration_limits={"position":1.},
        factor_limits={"beta":.55},leverage_allowed=False,shorting_allowed=False,turnover_budget=1.,
        cost_budget=.02,rebalancing_rule="fixture",tax_eligibility="REVIEW_REQUIRED",
        approval_provenance={"status":"UNAPPROVED"})
    funding = dict(status="FUNDED_RESEARCH_ONLY",execution_enabled=False,
                   accounts={"USD":{"discretionary_cash":100.}})
    inputs = dict(instruments=["STOCK","CASH"],asset_classes=["equity","cash_bills"],
        source_id="synthetic",horizon_years=1.,expected_return=[.08,.02],
        previous_weights=[.4,.6],policy_weights=[.4,.6],cash_instrument="CASH",
        covariance=[[.04,0.],[0.,0.]],terminal_returns=[[-.10,.02],[.2,.02]],
        asset_wealth_paths=[[[.95,1.01],[.90,1.02]],[[1.1,1.01],[1.2,1.02]]],
        cost_per_risky_dollar=.004,tail_alpha=.05,residual_target_wealth=1.03,
        factor_loadings={"beta":[1.,0.]},penalties=dict.fromkeys(("variance","tail","cost","policy","funding"),0.))
    assert research_surplus_allocation(policy,dict(funding,status="FUNDING_BLOCKED"),inputs)["reason"]=="DATED_COMMITMENTS_NOT_FUNDED"
    assert research_surplus_allocation(policy,funding,dict(inputs,asset_wealth_paths=None))["reason"]=="PATHWISE_DRAWDOWN_EVIDENCE_REQUIRED"
    result=research_surplus_allocation(policy,funding,inputs)
    assert result["status"]=="FEASIBLE_SHADOW_CANDIDATE"
    assert result["weights"]["STOCK"]==pytest.approx(.55)
    assert result["modeled_maximum_path_drawdown"]<.3
    assert result["execution_enabled"] is False
    impossible=dict(policy,factor_limits={"beta":.01},policy_bands=dict(bands,equity=[.4,.6]))
    assert research_surplus_allocation(impossible,funding,inputs)["reason"]=="NO_FEASIBLE_RESEARCH_SOLUTION"
