"""Private, operator-pinned, signed account evidence. Never read uploaded HTTP paths."""

from pathlib import Path
import os
from clientmandate import aware_time
from institutional_authorization import checked_json, review
from institutional_risk_packet import review_packet
from paper_release import safe_file
from sovereign_publications import digest, require, number


def bind_account(data, spec, user, now):
    if spec.kind not in {"planning", "wealth", "portfolio", "committee"}:
        return
    pin = os.environ.get("REGIME_PUBLICATION_ACCESS_SHA256")
    if not pin:
        return
    root = Path(os.environ["REGIME_PUBLICATION_EVIDENCE_ROOT"])
    policy = checked_json(safe_file(root, "access.json"), pin)
    grant = policy["users"].get(digest(user), {}).get(spec.portfolio)
    if not grant:
        return
    require(
        not data["stale"]
        and aware_time(grant["valid_from"]) <= now < aware_time(grant["valid_until"]),
        "Expired account access",
    )

    def load(ref):
        return checked_json(safe_file(root, ref["path"]), ref["sha256"])

    packet = load(grant["attestation"])
    result = review(
        root,
        packet,
        safe_file(root, policy["trust"]["path"]),
        policy["trust"]["sha256"],
        now=now,
    )
    require(
        all(
            result["gates"][g] == "PASS"
            for g in ("legal_scope", "portfolio_qualification")
        ),
        "Review required",
    )
    report = load(packet["artifacts"]["institutional_risk_report"])
    inputs = load(grant["inputs"])
    require(report == review_packet(inputs, root), "Account evidence failed replay")
    scope = report["scope"]
    require(
        report["scope_id"] == grant["scope_id"]
        and scope["currency"] == "USD"
        and grant["research_id"] == data["weekly"]["research_id"],
        "Evidence scope mismatch",
    )
    weights = {
        row["symbol"]: row["weight"]
        for row in data["weekly"]["candidates"][spec.portfolio]["allocations"]
    }
    require(
        inputs["weights"] == weights
        and aware_time(report["as_of"]).date().isoformat()
        == data["weekly"]["market_session"],
        "Wrong candidate or date",
    )
    from institutional_exposures import holdings_review

    ref = inputs["holdings_manifest"]
    current = holdings_review(
        weights,
        safe_file(root, ref["path"]).parent,
        cutoff=now,
        expected_sha256=ref["sha256"],
    )
    require(
        current["status"] == "PASS" and current["covered_risky_fraction"] >= 1 - 1e-8,
        "Holdings stale",
    )
    issuers = sorted(
        current["exposures"]["issuer"].items(), key=lambda x: (-x[1], x[0])
    )
    require(
        bool(issuers) and all(0 <= number(v) <= 1 for _, v in issuers),
        "Missing issuer data",
    )
    balances = report["asset_liability"]["balances"]
    require(bool(balances), "Missing balance sheet")
    data["private_review"] = dict(
        actor=digest(user),
        source=packet["artifacts"]["institutional_risk_report"]["sha256"],
        as_of=report["as_of"],
        issuers=issuers,
        balances={
            ccy: {k: number(row[k]) for k in ("asset_pv", "liability_pv", "net_pv")}
            for ccy, row in balances.items()
        },
    )
