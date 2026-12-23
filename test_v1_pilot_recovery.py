"""End-to-end local recovery using only disposable research state."""

from pilot_auth import AuthStore
from pilot_funding import funding_request
from pilot_recovery import backup, init_key, restore
from review_workflow import history, record_decision
from strategy_integrity import fingerprint


def test_recover_private_funding_review_and_authentication(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    auth = AuthStore(source / "auth.sqlite3")
    email = "recovery@example.test"
    password = "Synthetic-recovery-password-123!"
    auth.add_user(email, password, role="tester", must_change=False)
    actor = auth.session(auth.login(email, password, "fixture"))["user_id"]
    account = source / "funding" / actor
    inputs = dict(name="Test plan", mandate="private_investor", multi_goal=False,
                  profile=dict(objective="income", base_currency="EUR", horizon_months=36, loss_limit_bps=500),
                  as_of="2026-12-22T00:00:00+00:00", settlement_buffer_days=0,
                  cash_accounts={"USD": {"opening_cash": 1000, "reserve": 200}},
                  obligations=[dict(due="2027-01-03", amount=100, currency="USD")])
    preview = funding_request(account, dict(action="preview", inputs=inputs))
    saved = funding_request(account, dict(action="save", inputs=inputs, revision=preview["revision"]))
    target = dict(recommendation_id=saved["revision"], mandate=inputs["mandate"], as_of=inputs["as_of"],
                  release={"release_id": "test"}, allocation=saved["plan"]["allocations"])
    decision = record_decision(source / "reviews" / actor, target, reviewer=actor,
                               decision="CHANGES_REQUESTED", rationale="Review scheduled payments.",
                               expected_revision=fingerprint(target))
    key = tmp_path / "key"
    init_key(key)
    archive = tmp_path / "archive"
    receipt = backup({"state": source}, archive, key, quiescence_receipt="Fixture writers stopped")
    destination = tmp_path / "isolated"
    restored = restore(archive, destination, key)
    assert restored["manifest_id"] == receipt["manifest_id"]
    assert restored["off_host_recovery_proven"] is False
    state = destination / "state"
    recovered = AuthStore(state / "auth.sqlite3")
    user = recovered.session(recovered.login(email, password, "fixture"))
    assert user["user_id"] == actor and user["role"] == "tester"
    reopened = funding_request(state / "funding" / actor, dict(action="open", revision=saved["revision"]))
    assert reopened == saved
    assert history(state / "reviews" / actor, reviewer=actor) == [decision]


def test_damaged_receipts_do_not_hide_valid_history(tmp_path):
    import json
    import pytest
    inputs = dict(mandate="private_investor", multi_goal=False,
                  as_of="2026-12-22T00:00:00+00:00", settlement_buffer_days=2,
                  cash_accounts={"USD": {"opening_cash": 1000, "reserve": 200}},
                  obligations=[])
    preview = funding_request(tmp_path, dict(action="preview", inputs=inputs))
    saved = funding_request(tmp_path, dict(action="save", inputs=inputs, revision=preview["revision"]))
    for index, content in enumerate(["{", "[]", "{}", json.dumps(dict(saved, saved_at="invalid"))]):
        revision = f"{index:064x}"
        (tmp_path / (revision + ".json")).write_text(content)
        with pytest.raises(ValueError):
            funding_request(tmp_path, dict(action="open", revision=revision))
    history = funding_request(tmp_path, dict(action="list"))
    assert history["unavailable"] == 4
    assert [row["revision"] for row in history["records"]] == [saved["revision"]]
    assert funding_request(tmp_path, dict(action="open", revision=saved["revision"])) == saved


def test_empty_history_is_frozen_personal_and_cannot_replace_existing(tmp_path):
    import pytest
    import sqlite3
    from pilot_admin import provision_empty_history
    from pilot_history import private_history

    auth = AuthStore(tmp_path / "auth.sqlite3")
    password = "Synthetic-recovery-password-123!"
    auth.add_user("alice@example.test", password, role="tester", must_change=False)
    auth.add_user("bob@example.test", password, role="viewer", must_change=False)
    with pytest.raises(ValueError):
        provision_empty_history(auth, "bob@example.test", "USD")
    report = provision_empty_history(auth, "alice@example.test", "USD")
    assert report["observations"] == 0 and not report["execution_enabled"]
    assert report["status"] == "INSUFFICIENT_OBSERVED_CLOSES" and not report["promotion_enabled"]
    assert private_history(tmp_path, "unrelated")["status"] == "NO_ASSIGNED_PAPER_HISTORY"
    with sqlite3.connect(tmp_path / "paper-history/managed.sqlite3") as db:
        assert db.execute("SELECT frozen FROM accounts").fetchall() == [(1,)]
        assert db.execute("SELECT COUNT(*) FROM journals").fetchone()[0] == 0
    with pytest.raises(ValueError, match="preserved"):
        provision_empty_history(auth, "alice@example.test", "EUR")
