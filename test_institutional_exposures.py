"""Tests for source integrity and signed economic risk aggregation."""

from pathlib import Path

import pytest

from institutional_exposures import DIMENSIONS, exposure_review, reviewed_source_records
from institutional_risk_packet import review_packet
from strategy_integrity import file_hash
from strategy_receipts import atomic_json

CUTOFF = "2026-12-16T12:00:00Z"
SCOPE = dict(institution="Synthetic",account="A",jurisdiction="TEST",profile="insurance",currency="USD",mandate_sha256="b"*64)


def observed(record_id, purpose, **fields):
    return dict(record_id=record_id,purpose=purpose,scope=SCOPE,observed_at="2026-12-15T10:00:00Z",
                available_at="2026-12-15T14:00:00Z",reviewed_at="2026-12-16T09:00:00Z",
                rights_until="2027-01-01T00:00:00Z",reviewer="Synthetic reviewer",
                rights_receipt_id="synthetic rights",source_id="synthetic provider",**fields)


def test_complete_vs_partial_signed_coverage():
    def row(fx, ead):
        return observed("A","economic_exposures",reporting_currency="USD",
                        economic_fx={"EUR":fx},key_rate_dv01={"USD:2Y":.0005},
                        credit_cs01=None,counterparty_ead={"LEI-1":ead})
    result=exposure_review({"A":.5,"B":.5},{"A":row(.5,.2),"B":row(-.2,.3)},cutoff=CUTOFF,
        reporting_currency="USD",max_age_days=7,limits=dict.fromkeys(DIMENSIONS,.2))["dimensions"]
    assert result["economic_fx"]["portfolio_exposures"]["EUR"]==pytest.approx(.15)
    assert result["key_rate_dv01"]["portfolio_exposures"]["USD:2Y"]==pytest.approx(.0005)
    assert result["credit_cs01"]["portfolio_exposures"] is None
    assert result["counterparty_ead"]["breaches"]==["LEI-1"]


def test_source_scope_access_and_bytes_are_required(tmp_path):
    path=tmp_path/"exposure.json"
    atomic_json(path,observed("ETF","economic_exposures"))
    refs={"ETF":dict(path=path.name,sha256=file_hash(path))}
    assert reviewed_source_records(tmp_path,refs,cutoff=CUTOFF,scope=SCOPE,purpose="economic_exposures")
    with pytest.raises(ValueError,match="scope"):
        reviewed_source_records(tmp_path,refs,cutoff=CUTOFF,scope={**SCOPE,"account":"B"},purpose="economic_exposures")
    atomic_json(path,observed("ETF","economic_exposures",economic_fx={}))
    with pytest.raises(ValueError,match="digest changed"):
        reviewed_source_records(tmp_path,refs,cutoff=CUTOFF,scope=SCOPE,purpose="economic_exposures")
    refs["ETF"]["sha256"]=file_hash(path)
    with pytest.raises(ValueError,match="use rights"):
        reviewed_source_records(tmp_path,refs,cutoff="2027-01-02T00:00:00Z",scope=SCOPE,purpose="economic_exposures")


def test_packet_missing_sources_retains_unavailable_status(tmp_path: Path):
    packet=dict(schema_version=1,execution_enabled=False,scope=SCOPE,as_of=CUTOFF,
        weights={"ETF":.8,"USD_CASH":.2},source_records={},exposure_policy=dict(
        max_age_days=7,limits=dict.fromkeys(DIMENSIONS,1.)))
    result=review_packet(packet,tmp_path)
    assert result["asset_liability"]["status"]=="UNAVAILABLE_REVIEWED_BALANCE_SHEET"
    assert result["holdings"]["status"]=="UNAVAILABLE_REVIEWED_HOLDINGS"
    assert result["eligibility"]["instruments"]["ETF"]=="UNAVAILABLE_SCOPE"
    assert result["exposures"]["dimensions"]["economic_fx"]["portfolio_exposures"] is None
    assert result["authorization_status"]=="EXTERNAL_ATTESTATION_REQUIRED"
    assert not any(result["checks"].values())


def test_holdings_need_reconciled_normalized_file_and_current_use_rights(tmp_path):
    from institutional_exposures import holdings_review

    constituent = dict(weight=1.,issuer="Synthetic issuer",country="TEST",currency="USD",
                       sector="Sovereign",modified_duration_years=2.)
    source = tmp_path/"fund.json"
    values = dict(symbol="ETF",as_of="2026-12-15",capital_scope="LONG_ONLY_CAPITAL_HOLDINGS",
                  constituents=[constituent])
    atomic_json(source,values)
    receipt = dict(as_of=values["as_of"],constituents=[constituent],source_file=source.name,
                  source_sha256=file_hash(source),reviewer="Synthetic reviewer",
                  available_at="2026-12-15T17:00:00Z",reviewed_at="2026-12-16T08:00:00Z",
                  rights_receipt_id="synthetic rights",rights_until="2027-01-01T00:00:00Z")
    manifest = dict(schema_version=1,execution_enabled=False,records={"ETF":receipt},
                    max_age_days=7,minimum_coverage=1.,limits=dict.fromkeys(
                        ("issuer","country","currency","sector"),1.))
    atomic_json(tmp_path/"manifest.json",manifest)
    result=holdings_review({"ETF":.8,"USD_CASH":.2},tmp_path,cutoff=CUTOFF)
    assert result["covered_risky_fraction"]==1.
    assert result["overlap"]["covered_capital_duration_years"]==2.
    euro=holdings_review({"ETF":.8,"EUR_CASH":.2},tmp_path,cutoff=CUTOFF,reporting_currency="EUR")
    assert euro["covered_risky_fraction"]==1.

    for override, reason in [
        ({"reviewed_at":"2026-12-15T16:59:59Z"}, "chronology"),
        ({"reviewed_at":"2026-12-15T18:00:00+02:00"}, "chronology"),
        ({"rights_receipt_id":"   "}, "use-rights"),
        ({"constituents":[{**constituent,"weight":True}]}, "Numeric capital"),
    ]:
        atomic_json(tmp_path/"manifest.json",{**manifest,"records":{"ETF":{**receipt,**override}}})
        with pytest.raises(ValueError,match=reason):
            holdings_review({"ETF":.8,"USD_CASH":.2},tmp_path,cutoff=CUTOFF)

    receipt["constituents"]=[{**constituent,"issuer":"Different"}]
    atomic_json(tmp_path/"manifest.json",manifest)
    with pytest.raises(ValueError,match="reconcile"):
        holdings_review({"ETF":.8,"USD_CASH":.2},tmp_path,cutoff=CUTOFF)


def test_signed_portfolio_qualification_requires_complete_risk_report(tmp_path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    from institutional_authorization import GATES, review, signed_message
    from strategy_integrity import fingerprint

    key=Ed25519PrivateKey.generate()
    reports=dict(status="RESEARCH_REVIEW_ONLY", scope=SCOPE, scope_id=fingerprint(SCOPE),
                 execution_enabled=False,promotion_enabled=False,as_of=CUTOFF,
                 checks=dict.fromkeys(("holdings","exposures","capacity","budgets","eligibility","funding"),True))
    artifacts={}
    for name in (*GATES["portfolio_qualification"][1], "shadow_limits"):
        path=tmp_path/name
        atomic_json(path,reports if name=="institutional_risk_report" else {"synthetic":True})
        artifacts[name]=dict(path=name,sha256=file_hash(path))
    scope=dict(institution=SCOPE["institution"],jurisdiction=SCOPE["jurisdiction"],
               mandate_sha256=SCOPE["mandate_sha256"],release_id="c"*64,image_sha256="d"*64,
               strategy="economic_balance",design_id="e"*64,limits_sha256=artifacts["shadow_limits"]["sha256"],
               use="SHADOW_ONLY")
    trust=tmp_path/"trust.json"
    atomic_json(trust,dict(schema_version=1,institution=SCOPE["institution"],principals={
        "risk":dict(public_key=key.public_key().public_bytes_raw().hex(),roles=["investment_risk"],
                    jurisdictions=["TEST"],uses=["SHADOW_ONLY"],revoked=False,
                    valid_from="2026-01-01T00:00:00Z",valid_until="2027-01-01T00:00:00Z")}))
    def qualify():
        receipt=dict(signer="risk",gate="portfolio_qualification",scope_id=fingerprint(scope),status="PASS",
                     issued_at=CUTOFF,expires_at="2026-12-31T00:00:00Z",
                     evidence={name: row["sha256"] for name,row in artifacts.items()})
        packet=dict(schema_version=1,scope=scope,artifacts=artifacts,attestations=[
            dict(receipt=receipt,signature=key.sign(signed_message(receipt)).hex())])
        from clientmandate import aware_time
        return review(tmp_path,packet,trust,file_hash(trust),now=aware_time(CUTOFF))["gates"]["portfolio_qualification"]

    assert qualify()=="PASS"
    reports["checks"]["holdings"]=False
    path=tmp_path/"institutional_risk_report"
    atomic_json(path,reports)
    artifacts["institutional_risk_report"]["sha256"]=file_hash(path)
    assert qualify()=="BLOCKED_INSTITUTIONAL_RISK_REPORT"
