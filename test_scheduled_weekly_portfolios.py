"""A rejected image must not consume weekly generation attempts."""

from datetime import datetime, timezone

import scheduled_weekly_portfolios as worker
from strategy_receipts import atomic_json


def test_reuses_candidate_and_waits_until_image_changes(tmp_path, monkeypatch):
    pointer = {"market_session": "2026-12-16", "bundle": "sealed", "bundle_sha256": "hash",
               "document_sha256": "doc"}
    monkeypatch.setattr(worker, "strict_json", lambda path: pointer if str(path).startswith("var/") else
                        __import__("strategy_integrity").strict_json(path))
    monkeypatch.setattr(worker, "file_hash", lambda _: "hash")
    monkeypatch.setattr(worker, "weekly_session", lambda _: "2026-12-11")
    monkeypatch.setattr(worker, "fingerprint", lambda _: "test-key")
    monkeypatch.setattr(worker, "verify", lambda path: {"research_id": "verified"})
    monkeypatch.delenv("PILOT_WEEKLY_PUBLISH_ROOT", raising=False)
    images = ["old"]
    monkeypatch.setattr(worker, "installed_image", lambda: images[0])
    directory = tmp_path / "verified"
    atomic_json(tmp_path/"latest.json", dict(key="test-key", attempt=2, market_session="2026-12-11",
                status="FAILED", failure_class="PUBLICATION", directory=str(directory)))
    calls = []

    def publish(path, image):
        calls.append((path,image))
        if image=="old":
            raise worker.WeeklyImageMismatch("different image sources")

    monkeypatch.setattr(worker, "publish", publish)
    now = datetime(2026,12,17,tzinfo=timezone.utc)
    result = worker.tick(tmp_path, now=now, publish_vm=True)
    assert result["status"]=="WAITING_FOR_COMPATIBLE_WEEKLY_IMAGE"
    assert result["attempt"]==2
    assert worker.tick(tmp_path, now=now, publish_vm=True)==result
    images[0]="new"
    assert worker.tick(tmp_path, now=now, publish_vm=True)["status"]=="COMPLETED_REVIEW_ONLY"
    assert calls==[(directory,"old"),(directory,"new")]
