"""Independent missed-job monitor with one optional operator alert channel.

Local evidence stays authoritative: the incident register and latest.json are
written before any message is attempted. When the operator configures the
paper runner's SMTP settings (PAPER_SMTP_HOST, PAPER_SMTP_SENDER,
PAPER_ALERT_RECIPIENT) each new incident is also emailed once, so a repeating
condition cannot flood the mailbox.
"""

from datetime import datetime, timedelta, timezone
import argparse
import json
import os
from pathlib import Path
from strategy_healthcheck import health
from strategy_integrity import fingerprint
from strategy_receipts import atomic_json
from weekly_portfolios import weekly_session

INCIDENT_DIRECTORY = "operations-support/incidents"
DELIVERY_DIRECTORY = "observation-watchdog/deliveries"
ALERT_CHANNEL_ENV = ("PAPER_SMTP_HOST", "PAPER_SMTP_SENDER", "PAPER_ALERT_RECIPIENT")


def incident_severity(trigger):
    """Rank an incident by the first broken link of the publication chain."""
    if trigger["pipeline_failed"]:
        return "SEV1"
    if trigger["publications"]:
        return "SEV2"
    return "SEV3"


def register_incident(root, trigger, *, detected_at, severity):
    """Create or refresh the register entry for one incident trigger."""
    incident_id = fingerprint(trigger)
    path = Path(root) / INCIDENT_DIRECTORY / f"{incident_id}.json"
    try:
        atomic_json(path, dict(incident_id=incident_id, detected_at=detected_at,
                               last_seen_at=detected_at, occurrences=1, status="OPEN",
                               severity=severity, trigger=trigger, external_delivery=False),
                    exclusive=True)
        return incident_id
    except FileExistsError:
        pass
    incident = json.loads(path.read_text())
    incident["last_seen_at"] = detected_at
    incident["occurrences"] = incident.get("occurrences", 1) + 1
    if incident.get("status") == "CLOSED":
        closure = {key: incident.pop(key) for key in
                   ("closed_at", "closed_by", "resolution") if key in incident}
        incident.setdefault("closures", []).append(closure)
        incident["status"] = "OPEN"
        incident["reopened_at"] = detected_at
    atomic_json(path, incident)
    return incident_id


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
    return register_incident(root, trigger, detected_at=report["checked_at"],
                             severity=incident_severity(trigger))


def close_incident(root, incident_id, *, operator, note, now=None):
    """Close an open incident with a named operator and a written resolution."""
    if not operator or not note:
        raise ValueError("Closing an incident requires an operator and a resolution note")
    path = Path(root) / INCIDENT_DIRECTORY / f"{incident_id}.json"
    incident = json.loads(path.read_text())
    if incident.get("status") == "CLOSED":
        raise ValueError(f"Incident {incident_id} is already closed")
    incident.update(status="CLOSED", closed_at=(now or datetime.now(timezone.utc)).isoformat(),
                    closed_by=operator, resolution=note)
    atomic_json(path, incident)
    return incident


def open_incidents(root):
    """Return every incident still awaiting an operator, oldest detection first."""
    directory = Path(root) / INCIDENT_DIRECTORY
    if not directory.exists():
        return []
    incidents = [json.loads(path.read_text()) for path in sorted(directory.glob("*.json"))]
    return sorted((row for row in incidents if row.get("status") != "CLOSED"),
                  key=lambda row: row.get("detected_at") or "")


def alert_channel(env=None):
    """Return the shared operator alert channel settings, or None when unset."""
    env = os.environ if env is None else env
    host, sender, recipient = (env.get(name) for name in ALERT_CHANNEL_ENV)
    if not (host and sender and recipient):
        return None
    return dict(smtp_host=host, smtp_port=int(env.get("PAPER_SMTP_PORT") or 587),
                sender=sender, recipient=recipient,
                username=env.get("PAPER_SMTP_USERNAME") or None,
                password=env.get("PAPER_SMTP_PASSWORD") or None,
                use_tls=(env.get("PAPER_SMTP_USE_TLS") or "true").strip().lower()
                not in {"0", "false", "no", "off"})


def alert_message(report, incident_id, now, severity):
    """Describe an incident as the certified event the alert engine accepts."""
    publications = sorted(name for name, row in report["publications"].items()
                          if row["status"] == "ALERT_REQUIRED")
    session = report["core"]["expected_session"]
    return dict(
        event_id=f"WATCHDOG-{incident_id[:12]}",
        event_type="HEALTH_FAILED",
        severity="CRITICAL" if severity == "SEV1" else "ERROR",
        source="SYSTEM",
        timestamp=now.isoformat(),
        message=(f"Observation incident {incident_id} ({severity}) for session {session}: "
                 f"observation={report['core']['reason']}, "
                 f"pipeline_failed={report['pipeline_failed']}, "
                 f"publications={publications or 'none'}"),
        metadata=dict(incident_id=incident_id, severity=severity, expected_session=session,
                      publications=publications, execution_enabled=False),
    )


def send_alert(message, channel):
    """Deliver one event through the alert engine and email transport."""
    from alertengine import AlertEngine, AlertPolicy
    from emailtransport import EmailNotificationTransport
    from operationalevent import OperationalEvent

    engine = AlertEngine(
        policy=AlertPolicy(),
        transport=EmailNotificationTransport(
            smtp_host=channel["smtp_host"],
            smtp_port=channel["smtp_port"],
            sender=channel["sender"],
            username=channel["username"],
            password=channel["password"],
            use_tls=channel["use_tls"],
        ),
        default_recipient=channel["recipient"],
    )
    return engine.process(OperationalEvent(**message)).to_dict()


def deliver_once(root, incident_id, message, *, env=None, send=None, now=None):
    """Send one prepared event once per incident id and record the outcome.

    ``send`` is injectable so the delivery path is testable without an SMTP
    server. Transport failures never change the incident: the local register
    stays the primary record and the failure is retained beside it.
    """
    path = Path(root) / DELIVERY_DIRECTORY / f"{incident_id}.json"
    if path.exists():
        return dict(json.loads(path.read_text()), repeated=True)
    now = now or datetime.now(timezone.utc)
    channel = alert_channel(env)
    if channel is None and send is None:
        return dict(incident_id=incident_id, attempted_at=now.isoformat(),
                    status="NOT_CONFIGURED", delivered=False, recipient=None, repeated=False,
                    reason="alert channel not configured")
    try:
        result = (send or send_alert)(message, channel)
        delivered = bool(result.get("delivered"))
        error, recipient = result.get("error"), result.get("recipient")
    except Exception as failure:  # delivery is best-effort; local evidence stands
        delivered, error, recipient = False, str(failure), None
    record = dict(incident_id=incident_id, attempted_at=now.isoformat(),
                  status="SENT" if delivered else "FAILED", delivered=delivered,
                  recipient=recipient, repeated=False, error=None if delivered else error,
                  channel=None if channel is None else
                  dict(smtp_host=channel["smtp_host"], smtp_port=channel["smtp_port"]))
    atomic_json(path, record)
    return record


def deliver_alert(root, report, *, env=None, send=None, now=None):
    """Email a registered incident once, ranked by the register's own severity."""
    incident_id = report["incident_id"]
    now = now or datetime.now(timezone.utc)
    severity = report.get("severity") or json.loads(
        (Path(root) / INCIDENT_DIRECTORY / f"{incident_id}.json").read_text())["severity"]
    message = alert_message(report, incident_id, now, severity)
    return deliver_once(root, incident_id, message, env=env, send=send, now=now)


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
    if result["incident_id"]:
        delivery = deliver_alert(root, result, now=now)
        result["external_delivery"] = bool(delivery.get("delivered"))
        result["delivery"] = delivery
    atomic_json(root / "observation-watchdog/latest.json", result)
    return result


def main(argv=None):
    """Run one check, or review and close entries in the incident register."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path("var"))
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--list", action="store_true", help="list incidents awaiting an operator")
    action.add_argument("--close", metavar="INCIDENT_ID", help="close an incident")
    parser.add_argument("--operator", help="who is closing the incident")
    parser.add_argument("--note", help="what was done about it")
    arguments = parser.parse_args(argv)
    if arguments.list:
        print(json.dumps(open_incidents(arguments.root), indent=2))
        return 0
    if arguments.close:
        if not (arguments.operator and arguments.note):
            parser.error("--close requires --operator and --note")
        print(json.dumps(close_incident(arguments.root, arguments.close, operator=arguments.operator,
                                        note=arguments.note), indent=2))
        return 0
    print(json.dumps(check(arguments.root), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
