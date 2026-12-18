"""Deterministic institutional research fixtures."""

from datetime import datetime, timezone

import pytest

from institutional_alm import OBLIGATION_TYPES, asset_liability_review, eligibility_review, spending_schedule

NOW = datetime(2026, 12, 16, tzinfo=timezone.utc)
DUE = "2027-12-16"


def test_currency_alms_and_cash_prefunding_are_independent():
    cash = {"USD": {"opening_cash":105., "reserve":5.}, "EUR":{"opening_cash":0., "reserve":0.}}
    obligations = [dict(currency="USD", due=DUE, amount=100., kind="benefit"),
                   dict(currency="EUR", due=DUE, amount=200., kind="benefit")]
    assets = [dict(currency="EUR", due=DUE, amount=220.)]
    spot = {code:{DUE:.10} for code in cash}
    result = asset_liability_review("public_pension",as_of=NOW,cash_accounts=cash,obligations=obligations,
                                    assets=assets,spot_rates=spot)
    eur = result["balances"]["EUR"]
    assert eur["funded_ratio"] == pytest.approx(1.1)
    assert eur["net_dv01"] == pytest.approx(.0001*(220-200)/1.1**2)
    assert result["status"]=="FUNDING_REVIEW_REQUIRED"
    assert result["funding"]["accounts"]["EUR"]["additional_opening_cash"]==200.
    blocked = asset_liability_review("public_pension",as_of=NOW,cash_accounts=cash,obligations=obligations,
                                    assets=assets,spot_rates={})
    assert blocked["balances"]["EUR"]["net_pv"] is None
    assert blocked["status"]=="BLOCKED_VALUATION_INPUTS"


def test_all_mandate_types_block_empty_obligation_evidence():
    for profile in OBLIGATION_TYPES:
        result = asset_liability_review(profile,as_of=NOW,cash_accounts={},obligations=[],assets=[],spot_rates={})
        assert result["status"]=="BLOCKED_MANDATE_INPUTS"
        assert not result["execution_enabled"]


def test_spending_uses_observed_nav_and_does_not_double_count():
    rule=dict(method="trailing_nav", currency="USD", payment_dates=[DUE],
              minimum_observations=2, rate_per_payment=.04, nav_history=[
                  dict(nav=90.,currency="USD",observed_at="2026-10-01T10:00:00Z"),
                  dict(nav=110.,currency="USD",observed_at="2026-11-01T10:00:00Z")])
    assert spending_schedule(rule,as_of=NOW)==[dict(due=DUE,currency="USD",amount=4.)]
    cash=dict(USD=dict(opening_cash=10.,reserve=5.))
    result=asset_liability_review("endowment",as_of=NOW,cash_accounts=cash,obligations=[],
                                 assets=[],spot_rates={"USD":{DUE:0.}},spending_rule=rule)
    assert result["status"]=="RESEARCH_FUNDING_CHECKS_MET"
    with pytest.raises(ValueError,match="already appears"):
        asset_liability_review("endowment",as_of=NOW,cash_accounts=cash,assets=[],spot_rates={},
            spending_rule=rule,obligations=[dict(kind="distribution",due=DUE,currency="USD",amount=4.)])
    rule["nav_history"][1]["observed_at"]="2027-01-01T10:00:00Z"
    with pytest.raises(ValueError,match="available"):
        spending_schedule(rule,as_of=NOW)


def test_eligibility_cannot_cross_account_and_preserves_a_rejection():
    decisions={"ETF":dict(institution="Synthetic",account="A",jurisdiction="TEST",source_id="fixture",
        effective_at="2026-01-01T00:00:00Z",expires_at="2027-01-01T00:00:00Z",
        checks=dict(product_access="PASS",tax="UNKNOWN",custody="FAIL",settlement="PASS"))}
    def assess(account):
        return eligibility_review(["ETF"],decisions,institution="Synthetic",account=account,
                                  jurisdiction="TEST",as_of=NOW)["instruments"]["ETF"]
    assert assess("A")=="INELIGIBLE"
    assert assess("B")=="UNAVAILABLE_SCOPE"
    decisions["ETF"]["expires_at"]=NOW.isoformat()
    assert assess("A")=="UNAVAILABLE_EFFECTIVE_DECISION"


@pytest.mark.parametrize("profile",OBLIGATION_TYPES)
def test_supported_profiles_with_explicit_synthetic_cashflows(profile):
    spending = profile in {"endowment","sovereign_wealth"}
    obligations=[] if spending else [
        dict(currency="USD",due=DUE,amount=1.,kind=kind) for kind in OBLIGATION_TYPES[profile]]
    rule = dict(method="fixed",currency="USD",payment_dates=[DUE],amount=1.) if spending else None
    result=asset_liability_review(profile,as_of=NOW,cash_accounts={"USD":{"opening_cash":10.,"reserve":5.}},
                                 obligations=obligations,assets=[],spot_rates={"USD":{DUE:0.}},
                                 spending_rule=rule)
    assert result["status"]=="RESEARCH_FUNDING_CHECKS_MET"
    assert result["balances"]["USD"]["funded_ratio"]>=5.
    assert result["promotion_enabled"] is result["execution_enabled"] is False
