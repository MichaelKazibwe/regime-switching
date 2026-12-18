"""Offline preauthorization review for one exact institutional candidate."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from scipy.stats import beta, binom

from clientmandate import aware_time
from global_market_calendar import schedule
from paper_release import safe_file
from strategy_arm_protocol import evaluate_windows, qualified_cost_pair
from strategy_integrity import canonical, file_hash, fingerprint, strict_json
from strategy_promotion import COSTS_BPS, RULES

GATES = {
    "protocol_registration": ("independent_validation", ("design",)),
    "registration_witness": ("registration_witness", ("design", "timestamp_receipt")),
    "legal_scope": ("counsel", ("signed_mandate", "data_rights", "custody_terms")),
    "portfolio_qualification": ("investment_risk", ("funding", "eligibility", "liquidity", "settlement",
                                                    "institutional_risk_report")),
    "model_validation": ("independent_validation", ("validation_outcomes", "independent_report")),
    "release_operations": ("operations_risk", ("release_evidence", "recovery_drill", "rollback_drill")),
    "committee": ("committee_voter", ("committee_minutes",)),
}
SCOPE_FIELDS = {"institution", "jurisdiction", "mandate_sha256", "release_id", "image_sha256",
                "strategy", "design_id", "limits_sha256", "use"}
DOMAIN = "regime-institutional-attestation-v1"


def signed_message(receipt):
    return canonical({"domain": DOMAIN, "receipt": receipt}).encode()


def digest(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def identifier(value):
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def assess_receipts(root, scope, trust, envelopes, artifacts, *, now):
    """Check release-scoped signatures and distinct delegated committee votes."""
    if (set(scope) != SCOPE_FIELDS or any(not identifier(value) for value in scope.values())
            or any(not digest(scope[field]) for field in ("mandate_sha256", "image_sha256", "design_id",
                                                         "release_id", "limits_sha256"))
            or scope["strategy"] not in RULES or scope["use"] != "SHADOW_ONLY"):
        raise ValueError("Exact institution, mandate, image, strategy, design and shadow limits required")
    if trust["schema_version"] != 1 or trust["institution"] != scope["institution"]:
        raise ValueError("Trust registry must cover the institution")
    now = aware_time(now)
    scope_id = fingerprint(scope)
    artifacts = dict(artifacts)
    for name, reference in artifacts.items():
        path = safe_file(root, reference["path"])
        if not digest(reference["sha256"]) or file_hash(path) != reference["sha256"]:
            raise ValueError(f"Changed evidence artifact {name}")
    for name, field in (("signed_mandate", "mandate_sha256"), ("shadow_limits", "limits_sha256")):
        if name in artifacts and artifacts[name]["sha256"] != scope[field]:
            raise ValueError(f"Evidence scope mismatch for {name}")

    latest = {}
    seen_keys = set()
    for principal, delegation in trust["principals"].items():
        key = bytes.fromhex(delegation["public_key"])
        if not identifier(principal) or len(key) != 32 or key in seen_keys:
            raise ValueError("Separate principal and signing key required")
        seen_keys.add(key)

    for envelope in envelopes:
        receipt = envelope["receipt"]
        signer, gate = receipt["signer"], receipt["gate"]
        if (set(receipt) != {"signer", "gate", "scope_id", "status", "issued_at", "expires_at", "evidence"}
                or receipt["scope_id"] != scope_id or gate not in GATES
                or receipt["status"] not in {"PASS", "FAIL"}):
            raise ValueError("Invalid attestation scope or decision")
        delegation = trust["principals"].get(signer)
        role, required = GATES[gate]
        if (not delegation or role not in delegation["roles"]
                or scope["jurisdiction"] not in delegation["jurisdictions"]
                or scope["use"] not in delegation["uses"]
                or delegation.get("revoked") is not False):
            raise ValueError("Signer lacks active delegation")
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(delegation["public_key"]))
        try:
            key.verify(bytes.fromhex(envelope["signature"]), signed_message(receipt))
        except InvalidSignature as exc:
            raise ValueError("Invalid attestation signature") from exc
        issued = aware_time(receipt["issued_at"])
        expires = aware_time(receipt["expires_at"])
        if not aware_time(delegation["valid_from"]) <= issued <= now or not (
            issued < expires <= aware_time(delegation["valid_until"])
        ):
            raise ValueError("Invalid attestation or delegation dates")
        expected = set(required) | {"shadow_limits"}
        if (set(receipt["evidence"]) != expected or any(
            name not in artifacts or artifacts[name]["sha256"] != attested
            for name, attested in receipt["evidence"].items()
        )):
            raise ValueError("Attestation requires matching role-specific evidence")
        key_id = (gate, signer)
        old = latest.get(key_id)
        if old is None or issued > old[0]:
            latest[key_id] = (issued, expires, receipt["status"], fingerprint(receipt))
        elif issued == old[0] and fingerprint(receipt) != old[3]:
            latest[key_id] = (issued, max(expires, old[1]), "FAIL", None)

    voters = {signer for gate, signer in latest if gate == "committee"}
    reviewers = {signer for gate, signer in latest if gate != "committee"}
    if voters & reviewers:
        raise ValueError("Committee votes require distinct reviewing principals")
    witnesses = {signer for gate, signer in latest if gate == "registration_witness"}
    other_reviewers = {signer for gate, signer in latest if gate != "registration_witness"}
    if witnesses & other_reviewers:
        raise ValueError("Registration witnesses require independent principals")
    quorum = trust.get("committee_quorum", 2)
    if type(quorum) is not int or quorum < 2:
        raise ValueError("Committee quorum must be an integer of at least two")
    status = {}
    for gate in GATES:
        decisions = [row for (kind, _), row in latest.items() if kind == gate]
        if any(row[2] == "FAIL" for row in decisions):
            status[gate] = "FAIL"
        elif sum(row[1] > now for row in decisions) >= (quorum if gate == "committee" else 1):
            status[gate] = "PASS"
        else:
            status[gate] = "BLOCKED"
    return status, latest


def validation_review(design, outcomes, strategy, *, now):
    """Use one conservative margin per predeclared dependence block."""
    diagnostics = evaluate_windows(design, outcomes, now=now)
    blocks = design.get("dependence_blocks", {})
    windows = {window["first_close"] for window in design["windows"]}
    if (set(blocks) != windows or any(not identifier(block) for block in blocks.values())):
        return {"status": "BLOCKED_DEPENDENCE_PLAN", "diagnostics": diagnostics}
    rows = {row["first_close"]: row for row in outcomes if row["strategy"] == strategy}
    if set(rows) != windows:
        return {"status": "BLOCKED_INCOMPLETE_HOLDOUT", "diagnostics": diagnostics}
    margins = {}
    rule = RULES[strategy]
    for first, row in rows.items():
        if (row.get("eligibility_review") != "INDEPENDENT_APPROVAL_RECORDED"
                or qualified_cost_pair(strategy, row["cost_cases"])["status"] != "QUALIFIED_WINDOW"):
            return {"status": "BLOCKED_UNQUALIFIED_WINDOW", "diagnostics": diagnostics}
        if any(case["risky_turnover"] > rule["max_turnover"] for case in row["cost_cases"].values()):
            return {"status": "FAIL_TURNOVER", "diagnostics": diagnostics}
        margin = min(row["cost_cases"][str(cost)]["metric"] for cost in COSTS_BPS) - rule["hurdle"]
        block = blocks[first]
        margins[block] = min(margin, margins.get(block, margin))
    episodes = [row.get("episode_id") for row in rows.values()]
    if any(not identifier(value) for value in episodes) or len(set(episodes)) != len(episodes):
        return {"status": "BLOCKED_EPISODE_REUSE", "diagnostics": diagnostics}
    ordered = sorted(margins.values())
    n = len(ordered)
    alpha = .05 / len(RULES)
    wins = sum(margin > 0 for margin in ordered)
    # Exact one-sided nonparametric order-statistic bound for median block margin.
    rank = int(binom.ppf(alpha, n, .5))
    lower = ordered[rank - 1] if rank else None
    win_lower = float(beta.ppf(alpha, wins, n-wins+1)) if wins else 0.
    passed = n >= rule["minimum_windows"] and lower is not None and lower > 0 and win_lower > .5
    return dict(status="PASS_CONDITIONAL_ON_INDEPENDENT_BLOCKS" if passed else "BLOCKED_HURDLE",
                blocks=n, wins=wins, economic_margin_lower=lower, win_fraction_lower=win_lower,
                confidence=1-alpha, diagnostics=diagnostics)


def checked_json(path, expected):
    """Parse exactly the bytes whose digest was verified."""
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not digest(expected):
        raise ValueError("Pinned regular JSON artifact required")
    payload = path.read_bytes()
    if sha256(payload).hexdigest() != expected:
        raise ValueError("Pinned JSON artifact digest changed")
    def unique_pairs(pairs):
        values = {}
        for key, value in pairs:
            if key in values:
                raise ValueError("Duplicate JSON key")
            values[key] = value
        return values

    def reject_constant(value):
        raise ValueError(f"Nonfinite JSON constant {value}")

    return json.loads(payload, object_pairs_hook=unique_pairs, parse_constant=reject_constant)


def review(root, packet, trust_path, trust_sha256, *, now):
    """Authenticate and reconcile local evidence. This review grants no authority."""
    try:
        trust = checked_json(trust_path, trust_sha256)
    except (OSError, ValueError) as exc:
        raise ValueError("Independently pinned trust registry hash required") from exc
    if packet["schema_version"] != 1:
        raise ValueError("Qualification packet schema version 1 required")
    scope = packet["scope"]
    artifacts = packet["artifacts"]
    gates, signoffs = assess_receipts(root, scope, trust, packet["attestations"], artifacts, now=now)

    def evidence_json(name):
        item = artifacts[name]
        return checked_json(safe_file(root, item["path"]), item["sha256"])

    validation = {"status": "BLOCKED_MISSING_VALIDATION_EVIDENCE"}
    if all(gates[gate] == "PASS" for gate in ("protocol_registration", "registration_witness", "model_validation")):
        design = evidence_json("design")
        stamp = evidence_json("timestamp_receipt")
        outcomes = evidence_json("validation_outcomes")
        first = min(window["first_close"] for window in design["windows"])
        opened = schedule("XNYS", first, first).market_open.iloc[0].to_pydatetime()
        registration = aware_time(design["registration_time"])
        registration_votes = [issued for (gate, _), (issued, expiry, status, _) in signoffs.items()
                              if gate == "protocol_registration" and status == "PASS" and expiry > now]
        observed = aware_time(stamp["observed_at"])
        witness_votes = [issued for (gate, _), (issued, expiry, status, _) in signoffs.items()
                         if gate == "registration_witness" and status == "PASS" and expiry > now]
        if (design["design_id"] != scope["design_id"] or stamp["design_sha256"] != artifacts["design"]["sha256"]
                or not identifier(stamp["external_receipt_id"]) or not registration <= observed < opened
                or not any(registration <= issued < opened for issued in registration_votes)
                or not any(observed <= issued < opened for issued in witness_votes)):
            raise ValueError("Release scope requires a witnessed preregistration before the first window")
        last_outcome = max((aware_time(row["sealed_at"]) for row in outcomes), default=opened)
        if any(issued < last_outcome for (gate, _), (issued, expiry, status, _) in signoffs.items()
               if gate in {"model_validation", "committee"} and status == "PASS" and expiry > now):
            raise ValueError("Validation and committee votes must follow sealed outcomes")
        validation = validation_review(design, outcomes, scope["strategy"], now=now)
    if gates["portfolio_qualification"] == "PASS":
        risk_report = evidence_json("institutional_risk_report")
        risk_scope = risk_report["scope"]
        checks = {"holdings", "exposures", "capacity", "budgets", "eligibility", "funding"}
        if (risk_report["status"] != "RESEARCH_REVIEW_ONLY"
                or risk_report.get("execution_enabled") is not False
                or risk_report.get("promotion_enabled") is not False
                or risk_report["scope_id"] != fingerprint(risk_scope)
                or any(risk_scope[name] != scope[name] for name in ("institution","jurisdiction","mandate_sha256"))
                or not identifier(risk_scope.get("account"))
                or aware_time(risk_report["as_of"]) > now
                or set(risk_report["checks"]) != checks
                or not all(value is True for value in risk_report["checks"].values())):
            gates["portfolio_qualification"] = "BLOCKED_INSTITUTIONAL_RISK_REPORT"
    if gates["release_operations"] == "PASS":
        operational = evidence_json("release_evidence")
        required = ("clean_release", "image_scan", "access_isolation", "liquidity_and_settlement_replay",
                    "restore", "rollback", "incident_ownership")
        if (operational["release_id"] != scope["release_id"] or operational["image_sha256"] != scope["image_sha256"]
                or any(operational["checks"].get(name) != "PASS" for name in required)):
            gates["release_operations"] = "BLOCKED_EXACT_RELEASE"
    ready = all(status == "PASS" for status in gates.values()) and (
        validation["status"] == "PASS_CONDITIONAL_ON_INDEPENDENT_BLOCKS")
    return dict(status="READY_FOR_EXTERNAL_DECISION" if ready else "BLOCKED",
                scope_id=fingerprint(scope), gates=gates, validation=validation,
                promotion_enabled=False, execution_enabled=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--trust", type=Path, required=True)
    parser.add_argument("--trust-sha256", required=True)
    args = parser.parse_args()
    try:
        result = review(args.packet.parent, strict_json(args.packet), args.trust, args.trust_sha256,
                        now=datetime.now(timezone.utc))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        result = dict(status="BLOCKED", reason=str(exc), promotion_enabled=False, execution_enabled=False)
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "READY_FOR_EXTERNAL_DECISION" else 2


if __name__ == "__main__":
    raise SystemExit(main())
