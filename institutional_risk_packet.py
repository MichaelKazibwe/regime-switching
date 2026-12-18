"""Produce a scoped institutional research review from retained source artifacts."""

import argparse
from pathlib import Path

from clientmandate import aware_time
from institutional_alm import asset_liability_review, eligibility_review
from institutional_exposures import exposure_review, holdings_review, reviewed_source_records
from institutional_review import capacity_review, risk_budget_review
from paper_release import safe_file
from strategy_integrity import fingerprint, strict_json
from strategy_receipts import atomic_json


def review_packet(packet, root):
    if packet["schema_version"] != 1 or packet["execution_enabled"] is not False:
        raise ValueError("Versioned institutional research packet required")
    root = Path(root)
    cutoff = aware_time(packet["as_of"])
    scope = packet["scope"]
    from institutional_authorization import digest

    if (set(scope) != {"institution", "account", "jurisdiction", "profile", "currency", "mandate_sha256"}
            or not digest(scope["mandate_sha256"])
            or any(not isinstance(value,str) or not value.strip() for value in scope.values())):
        raise ValueError("Complete institutional review scope required")

    def reviewed(name):
        return reviewed_source_records(root, packet["source_records"].get(name, {}), cutoff=cutoff,
                                       scope=scope, purpose=name)

    weights = packet["weights"]
    holdings = packet.get("holdings_manifest")
    if holdings:
        # Authoritative packet controls still have to approve this manifest and its use.
        path = safe_file(root, holdings["path"])
        if path.name != "manifest.json":
            raise ValueError("Named reviewed holdings manifest required")
        holdings = holdings_review(weights, path.parent, cutoff=cutoff, expected_sha256=holdings["sha256"],
                                   reporting_currency=scope["currency"])
    else:
        holdings = holdings_review(weights, None, cutoff=cutoff)
    exposures = exposure_review(weights, reviewed("economic_exposures"), cutoff=cutoff,
        reporting_currency=scope["currency"], **packet["exposure_policy"])
    values = {}
    for dimension, result in exposures["dimensions"].items():
        if result["portfolio_exposures"] is not None:
            values.update({f"{dimension}:{key}":value for key,value in result["portfolio_exposures"].items()})
    budgets = risk_budget_review(values, packet["risk_bounds"]) if packet.get("risk_bounds") else {
        "status":"UNAVAILABLE_APPROVED_RISK_BOUNDS", "execution_enabled":False}
    market = reviewed("liquidity")
    capacity = {"status":"UNAVAILABLE_WRITTEN_TRADE_AND_CAPACITY_ASSUMPTIONS","execution_enabled":False}
    if packet.get("capacity"):
        capacity = capacity_review(market=market,cutoff=cutoff,currency=scope["currency"],**packet["capacity"])
    decisions = eligibility_review(
        sorted(s for s,w in weights.items() if w>0 and s != f'{scope["currency"]}_CASH'),
        reviewed("account_eligibility"), institution=scope["institution"], account=scope["account"],
        jurisdiction=scope["jurisdiction"], as_of=cutoff
    ) if any(w>0 and s != f'{scope["currency"]}_CASH' for s,w in weights.items()) else {
        "status":"UNAVAILABLE_CASH_ACCOUNT_ELIGIBILITY_REVIEW","execution_enabled":False}
    sheet = reviewed("balance_sheet").get("balance_sheet")
    balance = {"status":"UNAVAILABLE_REVIEWED_BALANCE_SHEET","execution_enabled":False}
    if sheet:
        balance = asset_liability_review(scope["profile"],as_of=cutoff,**sheet["inputs"])
    checks = {
        "holdings": holdings["status"]=="PASS" and holdings["covered_risky_fraction"]>=1.-1e-8,
        "exposures": all(row["status"]=="REVIEWED_INPUTS_WITHIN_LIMIT" for row in exposures["dimensions"].values()),
        "capacity": capacity["status"]=="WITHIN_RESEARCH_DEADLINE",
        "budgets": budgets["status"]=="WITHIN_RESEARCH_BANDS",
        "eligibility": decisions["status"]=="RESEARCH_CHECKS_MET",
        "funding": balance["status"]=="RESEARCH_FUNDING_CHECKS_MET",
    }
    return dict(status="RESEARCH_REVIEW_ONLY", scope=scope, scope_id=fingerprint(scope),
                input_id=fingerprint(packet), checks=checks,
                as_of=cutoff.isoformat(), holdings=holdings, exposures=exposures, capacity=capacity,
                risk_budgets=budgets, eligibility=decisions, asset_liability=balance,
                authorization_status="EXTERNAL_ATTESTATION_REQUIRED", execution_enabled=False,
                promotion_enabled=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    atomic_json(args.output, review_packet(strict_json(args.packet), args.packet.parent), exclusive=True)


if __name__ == "__main__":
    main()
