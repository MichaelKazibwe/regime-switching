from datetime import datetime, timezone

from observation_watchdog import publication_checks, retain_incident
from strategy_integrity import strict_json
from strategy_receipts import atomic_json


def test_publication_checks_distinguish_current_pending_failed_and_overdue(tmp_path):
    daily = tmp_path / "pilot-daily/heartbeat.json"
    weekly = tmp_path / "weekly-portfolios/latest.json"
    daily.parent.mkdir()
    weekly.parent.mkdir()
    now = datetime(2026, 12, 9, 15, tzinfo=timezone.utc)
    atomic_json(daily, dict(status="PUBLISHED", market_session="2026-12-08", checked_at=now.isoformat()))
    atomic_json(weekly, dict(status="COMPLETED_REVIEW_ONLY", market_session="2026-12-04",
                             finished_at=now.isoformat()))
    current = publication_checks(tmp_path, now, "2026-12-08")
    assert current["daily"]["status"] == current["weekly"]["status"] == "CURRENT"
    assert current["weekly"]["recorded_at"] == now.isoformat()

    next_close = datetime(2026, 12, 11, 23, tzinfo=timezone.utc)
    assert publication_checks(tmp_path, next_close, "2026-12-11")["weekly"]["status"] == "PENDING"
    overdue = datetime(2026, 12, 12, 1, tzinfo=timezone.utc)
    assert publication_checks(tmp_path, overdue, "2026-12-11")["weekly"]["status"] == "ALERT_REQUIRED"

    atomic_json(weekly, dict(status="FAILED", market_session="2026-12-11"))
    assert publication_checks(tmp_path, next_close, "2026-12-11")["weekly"]["status"] == "ALERT_REQUIRED"


def test_incident_retention_preserves_first_detection_after_repeat_and_recovery(tmp_path):
    report = dict(status="ALERT_REQUIRED", checked_at="2026-12-11T23:00:00+00:00",
                  core=dict(expected_session="2026-12-11", reason="linked_current_session"),
                  publications={"weekly": dict(status="ALERT_REQUIRED", source_status="FAILED",
                                               expected_session="2026-12-11")},
                  pipeline_failed=True)
    incident_id = retain_incident(tmp_path, report)
    assert retain_incident(tmp_path, {**report, "checked_at": "2026-12-11T23:05:00+00:00"}) == incident_id
    assert retain_incident(tmp_path, {**report, "status": "HEALTHY_LOCAL_OBSERVATIONS"}) is None
    incident = strict_json(tmp_path / "operations-support/incidents" / f"{incident_id}.json")
    assert incident["detected_at"] == report["checked_at"]
    assert incident["status"] == "OPEN"
