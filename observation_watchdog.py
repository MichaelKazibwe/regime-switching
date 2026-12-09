"""Independent local missed-job monitor; no external message delivery."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from strategy_healthcheck import health
from strategy_integrity import fingerprint
from strategy_receipts import atomic_json
from weekly_portfolios import weekly_session


def retain_incident(root, report):
    """Keep local alert evidence after the latest watchdog status recovers."""
    if report["status"] != "ALERT_REQUIRED":
        return None
    active_publications = {
        name: {"expected_session": row["expected_session"], "source_status": row["source_status"]}
        for name, row in report["publications"].items()
        if row["status"] == "ALERT_REQUIRED"
    }
    trigger = dict(session=report["core"]["expected_session"],
                   observation_reason=report["core"]["reason"],
                   pipeline_failed=report["pipeline_failed"], publications=active_publications)
    incident_id = fingerprint(trigger)
    path = root / "operations-support/incidents" / f"{incident_id}.json"
    try:
        atomic_json(path, dict(incident_id=incident_id, detected_at=report["checked_at"],
                               status="OPEN", trigger=trigger, external_delivery=False),
                    exclusive=True)
    except FileExistsError:
        pass
    return incident_id


def publication_checks(root, now, daily_session):
    """Keep local publication alerts independent of the job that publishes data."""
    failed = {"FAILED", "RETRY_LIMIT_REACHED", "RETRY_BUDGET_EXHAUSTED"}
    checks = {}
    for name, file, expected, success, clock in (
        ("daily", "pilot-daily/heartbeat.json", daily_session, "PUBLISHED", "checked_at"),
        ("weekly", "weekly-portfolios/latest.json", weekly_session(now), "COMPLETED_REVIEW_ONLY", "finished_at"),
    ):
        deadline = datetime.fromisoformat(expected + "T22:30:00+00:00") + timedelta(hours=2, minutes=15)
        try:
            record = json.loads((root / file).read_text())
            session = record.get("market_session")
            status = record["status"]
            stamp = record.get(clock)
            recorded = datetime.fromisoformat(stamp) if stamp else None
            if recorded and recorded > now:
                raise ValueError("Future publication timestamp")
            current = session == expected
            if current and status == success and stamp:
                state = "CURRENT"
            elif status in failed or (session and session > expected) or now >= deadline:
                state = "ALERT_REQUIRED"
            else:
                state = "PENDING"
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            session, stamp, status = None, None, "UNVERIFIED"
            recorded = None
            state = "ALERT_REQUIRED" if now >= deadline else "PENDING"
        checks[name] = dict(status=state, source_status=status, expected_session=expected,
                            recorded_session=session, recorded_at=stamp, deadline_at=deadline.isoformat(),
                            weekly_completed_after_deadline=(recorded > deadline
                                                             if name == "weekly" and state == "CURRENT" else None))
    return checks


def check(root=Path("var"), *, now=None):
    root = Path(root)
    now = now or datetime.now(timezone.utc)
    core = health(root / "strategy-operations-integrated-v1", now)
    okay = False
    pending = False
    try:
        tick = json.loads(
            (root / "local-observation-scheduler/heartbeat.json").read_text()
        )
        age = (now - datetime.fromisoformat(tick["checked_at"])).total_seconds()
        cycle = json.loads((root / "live-observation-cycle/latest.json").read_text())
        okay = (
            core["status"] == "HEALTHY_SHADOW_JOB"
            and 0 <= age <= 7200
            and tick["status"] in {"COMPLETED", "CURRENT_SESSION_ALREADY_VALIDATED"}
            and cycle["status"] == "PASSED_SHADOW_ONLY"
            and cycle["market_session"] == core["expected_session"]
        )
        pending = (
            core["status"] == "PENDING_SHADOW_JOB"
            and 0 <= age <= 7200
            and tick["status"] not in {"FAILED", "RETRY_BUDGET_EXHAUSTED"}
            and (
                cycle.get("status") == "RUNNING"
                or cycle.get("market_session") != core["expected_session"]
            )
        )
    except (OSError, ValueError, KeyError, TypeError):
        pass
    publications = publication_checks(root, now, core["expected_session"])
    try:
        pipeline = json.loads((root / "pilot-pipeline/heartbeat.json").read_text())
        pipeline_failed = pipeline.get("status") == "FAILED"
    except (OSError, ValueError, AttributeError):
        pipeline_failed = False
    publication_alert = pipeline_failed or any(row["status"] == "ALERT_REQUIRED" for row in publications.values())
    result = dict(
        checked_at=now.isoformat(),
        status="ALERT_REQUIRED"
        if publication_alert
        else "HEALTHY_LOCAL_OBSERVATIONS"
        if okay
        else "PENDING_SHADOW_JOB"
        if pending
        else "ALERT_REQUIRED",
        core=core,
        publications=publications,
        pipeline_failed=pipeline_failed,
        external_delivery=False,
        execution_enabled=False,
    )
    result["incident_id"] = retain_incident(root, result)
    atomic_json(root / "observation-watchdog/latest.json", result)
    return result


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
