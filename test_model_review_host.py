from datetime import datetime, timezone
import numpy as np
from model_diagnostics import variance_scale_review
import model_review_host as host
from strategy_receipts import atomic_json
from strategy_integrity import file_hash


def test_recalibration_excludes_current_innovation():
    history = np.random.default_rng(42).normal(size=(156, 4))
    a = variance_scale_review(history)
    history[130] += 10
    b = variance_scale_review(history)
    assert a["rows"][0]["scale"] == b["rows"][0]["scale"]
    assert a["rows"][1]["scale"] != b["rows"][1]["scale"]
    assert len(a["rows"]) == 26 and not a["activation"]


def test_review_uses_matching_weekly_bundle_and_defers_on_pressure(
    tmp_path, monkeypatch
):
    import local_observation_scheduler

    stamp = datetime(2026, 1, 7, tzinfo=timezone.utc)
    mirror = tmp_path / "var/development-preview/weekly-current"
    rid = "a" * 64
    atomic_json(mirror / "latest.json", dict(research_id=rid))
    saved = (
        tmp_path
        / "var/strategy-operations-integrated-v1/runs/old/dashboard/latest-strategy-run.json"
    )
    atomic_json(saved, dict(version=1))
    signature = file_hash(saved)
    atomic_json(
        tmp_path / "var/dashboard-live/latest.json",
        dict(bundle="unrelated", bundle_sha256="b" * 64),
    )
    monkeypatch.setattr(
        host,
        "verify",
        lambda path: dict(
            research_id=rid, input_evidence=dict(bundle_sha256=signature)
        ),
    )
    monkeypatch.setattr(local_observation_scheduler, "resource_ready", lambda _: False)
    assert host.review(tmp_path, now=stamp)["status"] == "WAITING_FOR_RESOURCES"
    monkeypatch.setattr(local_observation_scheduler, "resource_ready", lambda _: True)
    assert host.source_pair(tmp_path) == (saved, mirror / rid)
    atomic_json(saved, dict(version=2))
    assert host.review(tmp_path, now=stamp)["status"] == "FAILED"
    assert (tmp_path / "var/lifecycle/operator-alert.json").exists()
