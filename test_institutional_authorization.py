"""Synthetic trust, evidence and holdout fixtures for the offline review."""

from datetime import datetime, timezone

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import pytest

from institutional_authorization import assess_receipts, review, signed_message, validation_review
from strategy_integrity import file_hash, fingerprint
from strategy_promotion import RULES

NOW = datetime(2026, 12, 16, tzinfo=timezone.utc)
SCOPE = dict(institution="Synthetic", jurisdiction="TEST", mandate_sha256="a"*64,
             release_id="b"*64, image_sha256="c"*64, strategy="economic_balance",
             design_id="d"*64, limits_sha256="e"*64, use="SHADOW_ONLY")


def test_independent_pinned_registry_cannot_authorize_without_evidence(tmp_path):
    trust_path = tmp_path / "trust.json"
    trust_path.write_text('{"schema_version":1,"institution":"Synthetic","principals":{}}')
    packet = dict(schema_version=1, scope=SCOPE, artifacts={}, attestations=[])
    with pytest.raises(ValueError, match="pinned"):
        review(tmp_path, packet, trust_path, "0"*64, now=NOW)
    result = review(tmp_path, packet, trust_path, file_hash(trust_path), now=NOW)
    assert result["status"] == "BLOCKED"
    assert result["promotion_enabled"] is result["execution_enabled"] is False
    assert set(result["gates"].values()) == {"BLOCKED"}


def test_committee_signatures_quorum_scope_expiry_and_revocation(tmp_path):
    artifacts = {}
    for name in ("committee_minutes", "shadow_limits"):
        path = tmp_path / name
        path.write_text(f"Synthetic {name}")
        artifacts[name] = dict(path=name, sha256=file_hash(path))
    scope = {**SCOPE, "limits_sha256": artifacts["shadow_limits"]["sha256"]}
    trust = dict(schema_version=1, institution="Synthetic", principals={})
    envelopes = []
    for signer in ("voter1", "voter2"):
        key = Ed25519PrivateKey.generate()
        trust["principals"][signer] = dict(
            public_key=key.public_key().public_bytes_raw().hex(), roles=["committee_voter"],
            jurisdictions=["TEST"], uses=["SHADOW_ONLY"], revoked=False,
            valid_from="2026-01-01T00:00:00Z", valid_until="2027-01-01T00:00:00Z")
        receipt = dict(signer=signer, gate="committee", scope_id=fingerprint(scope),
                       status="PASS", issued_at="2026-12-01T00:00:00Z", expires_at="2026-12-30T00:00:00Z",
                       evidence={name: row["sha256"] for name,row in artifacts.items()})
        envelopes.append(dict(receipt=receipt, signature=key.sign(signed_message(receipt)).hex()))
    assert assess_receipts(tmp_path, scope, trust, envelopes[:1], artifacts, now=NOW)[0]["committee"]=="BLOCKED"
    assert assess_receipts(tmp_path, scope, trust, envelopes, artifacts, now=NOW)[0]["committee"]=="PASS"
    trust["committee_quorum"] = 3
    assert assess_receipts(tmp_path, scope, trust, envelopes, artifacts, now=NOW)[0]["committee"]=="BLOCKED"
    trust["committee_quorum"] = 2
    expired = datetime(2026, 12, 31, tzinfo=timezone.utc)
    assert assess_receipts(tmp_path, scope, trust, envelopes, artifacts, now=expired)[0]["committee"]=="BLOCKED"
    with pytest.raises(ValueError, match="scope"):
        assess_receipts(tmp_path, {**scope, "image_sha256":"0"*64}, trust, envelopes, artifacts, now=NOW)
    envelopes[0]["receipt"]["status"] = "FAIL"
    with pytest.raises(ValueError, match="signature"):
        assess_receipts(tmp_path, scope, trust, envelopes, artifacts, now=NOW)
    envelopes[0]["receipt"]["status"] = "PASS"
    trust["principals"]["voter1"]["revoked"] = True
    with pytest.raises(ValueError, match="delegation"):
        assess_receipts(tmp_path, scope, trust, envelopes, artifacts, now=NOW)


def test_validation_requires_complete_and_independent_enough_blocks(monkeypatch):
    # The existing sealed-window engine is tested separately; isolate the stricter layer.
    monkeypatch.setattr("institutional_authorization.evaluate_windows", lambda *args, **kwargs: {})
    strategy = "economic_balance"
    evidence = dict(sealed=True, inputs_verified=True, pair_matched=True, complete=True,
                    risky_turnover=.5, metric=RULES[strategy]["hurdle"]+.001)
    rows = [dict(strategy=strategy, first_close=str(i), episode_id=str(i),
                 eligibility_review="INDEPENDENT_APPROVAL_RECORDED",
                 cost_cases={"15": evidence.copy(), "40": evidence.copy()}) for i in range(12)]
    design = dict(windows=[dict(first_close=str(i)) for i in range(12)],
                  dependence_blocks={str(i):str(i) for i in range(12)})
    passed = validation_review(design, rows, strategy, now=NOW)
    assert passed["status"] == "PASS_CONDITIONAL_ON_INDEPENDENT_BLOCKS"
    assert passed["economic_margin_lower"] == pytest.approx(.001)
    assert validation_review(design, rows[:-1], strategy, now=NOW)["status"] == "BLOCKED_INCOMPLETE_HOLDOUT"
    rows[0]["cost_cases"]["40"]["metric"] = 0.
    assert validation_review(design, rows, strategy, now=NOW)["status"] == passed["status"]
    rows[1]["cost_cases"]["40"]["metric"] = 0.
    assert validation_review(design, rows, strategy, now=NOW)["status"] == "BLOCKED_HURDLE"
    design["dependence_blocks"] = {str(i):"same episode" for i in range(12)}
    assert validation_review(design, rows, strategy, now=NOW)["blocks"] == 1


def test_pinned_json_checks_the_exact_parsed_bytes(tmp_path):
    from institutional_authorization import checked_json

    path = tmp_path / "evidence.json"
    path.write_text('{"status":"PASS"}')
    pinned = file_hash(path)
    assert checked_json(path, pinned) == {"status": "PASS"}
    path.write_text('{"status":"PASS","status":"FAIL"}')
    with pytest.raises(ValueError, match="digest changed"):
        checked_json(path, pinned)
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        checked_json(path, file_hash(path))
