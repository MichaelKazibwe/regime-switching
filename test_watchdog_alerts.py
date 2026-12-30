"""Alerts, severities and close-out for the watchdog incident register."""

from datetime import datetime, timedelta, timezone
import json
import plistlib
from pathlib import Path

import pytest

from observation_watchdog import (
    alert_channel,
    close_incident,
    deliver_alert,
    open_incidents,
    retain_incident,
)
from strategy_receipts import atomic_json
import watchdog_watch

NOW = datetime(2026, 12, 11, 23, 0, tzinfo=timezone.utc)
CHANNEL = dict(PAPER_SMTP_HOST="smtp.example", PAPER_SMTP_SENDER="alerts@example",
               PAPER_ALERT_RECIPIENT="operator@example")


def report(checked_at=NOW, *, pipeline_failed=True, publication_status="ALERT_REQUIRED"):
    return dict(status="ALERT_REQUIRED", checked_at=checked_at.isoformat(),
                core=dict(expected_session="2026-12-11", reason="linked_current_session"),
                publications={"weekly": dict(status=publication_status, source_status="FAILED",
                                             expected_session="2026-12-11")},
                pipeline_failed=pipeline_failed)


def test_incident_severity_and_repeat_counting(tmp_path):
    incident_id = retain_incident(tmp_path, report())
    incident = json.loads((tmp_path / "operations-support/incidents" / f"{incident_id}.json").read_text())
    assert incident["severity"] == "SEV1" and incident["occurrences"] == 1
    later = report(NOW + timedelta(minutes=5), pipeline_failed=False)
    assert retain_incident(tmp_path, later) != incident_id
    assert open_incidents(tmp_path)[0]["severity"] == "SEV1"
    repeated = retain_incident(tmp_path, report(NOW + timedelta(minutes=10)))
    assert repeated == incident_id
    incident = json.loads((tmp_path / "operations-support/incidents" / f"{incident_id}.json").read_text())
    assert incident["occurrences"] == 2 and incident["detected_at"] == NOW.isoformat()


def test_closing_requires_an_operator_and_a_resolution_and_keeps_history(tmp_path):
    incident_id = retain_incident(tmp_path, report())
    with pytest.raises(ValueError):
        close_incident(tmp_path, incident_id, operator="ops", note="")
    closed = close_incident(tmp_path, incident_id, operator="ops", note="weekly job restarted",
                            now=NOW + timedelta(hours=1))
    assert closed["status"] == "CLOSED" and closed["closed_by"] == "ops"
    assert open_incidents(tmp_path) == []
    with pytest.raises(ValueError):
        close_incident(tmp_path, incident_id, operator="ops", note="again")
    retain_incident(tmp_path, report(NOW + timedelta(hours=2)))
    reopened = json.loads((tmp_path / "operations-support/incidents" / f"{incident_id}.json").read_text())
    assert reopened["status"] == "OPEN" and reopened["closures"][0]["closed_by"] == "ops"


def test_alert_is_sent_once_per_incident_and_failures_are_retained(tmp_path):
    sent = []

    def send(message, channel):
        sent.append((message, channel))
        return dict(delivered=True, recipient=channel["recipient"], error=None)

    incident_id = retain_incident(tmp_path, report())
    first = deliver_alert(tmp_path, dict(report(), incident_id=incident_id), env=CHANNEL,
                          send=send, now=NOW)
    assert first["status"] == "SENT" and first["delivered"] is True and len(sent) == 1
    assert sent[0][0]["event_id"].startswith("WATCHDOG-") and sent[0][0]["severity"] == "CRITICAL"
    again = deliver_alert(tmp_path, dict(report(), incident_id=incident_id), env=CHANNEL,
                          send=send, now=NOW + timedelta(minutes=1))
    assert again["repeated"] is True and len(sent) == 1

    def broken(message, channel):
        raise OSError("smtp unreachable")

    other = retain_incident(tmp_path, report(pipeline_failed=False))
    failed = deliver_alert(tmp_path, dict(report(pipeline_failed=False), incident_id=other),
                           env=CHANNEL, send=broken, now=NOW)
    assert failed["status"] == "FAILED" and "smtp unreachable" in failed["error"]
    assert json.loads((tmp_path / "operations-support/incidents" / f"{other}.json").read_text())[
        "status"] == "OPEN"


def test_unconfigured_channel_reports_without_writing_a_delivery(tmp_path):
    incident_id = retain_incident(tmp_path, report())
    result = deliver_alert(tmp_path, dict(report(), incident_id=incident_id), env={}, now=NOW)
    assert result["status"] == "NOT_CONFIGURED" and result["delivered"] is False
    assert not (tmp_path / "observation-watchdog/deliveries").exists()
    assert alert_channel(CHANNEL)["smtp_port"] == 587
    assert alert_channel({**CHANNEL, "PAPER_SMTP_USE_TLS": "false"})["use_tls"] is False
    assert alert_channel({"PAPER_SMTP_HOST": "smtp.example"}) is None


def test_staleness_monitor_graces_first_run_then_alerts(tmp_path):
    atomic_json(tmp_path / "observation-watchdog/latest.json",
                dict(checked_at=(NOW - timedelta(seconds=120)).isoformat(),
                     status="HEALTHY_LOCAL_OBSERVATIONS"))
    current = watchdog_watch.check(tmp_path, now=NOW)
    assert current["status"] == "WATCHDOG_CURRENT" and current["incident_id"] is None
    assert current["watchdog_age_seconds"] == 120

    (tmp_path / "observation-watchdog/latest.json").unlink()
    stale = watchdog_watch.check(tmp_path, now=NOW + timedelta(minutes=5))
    assert stale["status"] == "ALERT_REQUIRED" and stale["reason"] == "watchdog_heartbeat_missing"
    assert stale["incident_id"] and stale["external_delivery"] is False
    assert open_incidents(tmp_path)[0]["severity"] == "SEV1"
    assert json.loads((tmp_path / "observation-watchdog/watcher.json").read_text())[
        "reason"] == "watchdog_heartbeat_missing"


def test_staleness_monitor_graces_a_fresh_install_then_flags_stale_heartbeat(tmp_path):
    fresh = watchdog_watch.check(tmp_path, now=NOW)
    assert fresh["status"] == "WATCHDOG_AWAITING_FIRST_RUN" and fresh["incident_id"] is None
    atomic_json(tmp_path / "observation-watchdog/latest.json",
                dict(checked_at=(NOW - timedelta(seconds=900)).isoformat()))
    stale = watchdog_watch.check(tmp_path, now=NOW)
    assert stale["status"] == "ALERT_REQUIRED" and stale["reason"] == "watchdog_heartbeat_stale"
    future = watchdog_watch.check(tmp_path, now=NOW - timedelta(hours=1))
    assert future["reason"] == "watchdog_heartbeat_future" and future["incident_id"]


def test_watcher_launch_agent_matches_the_monitored_interval():
    plist = Path(__file__).resolve().parent / "deploy/com.regime.watchdog-watch.plist"
    with plist.open("rb") as stream:
        loaded = plistlib.load(stream)
    assert loaded["Label"] == "com.regime.watchdog-watch"
    assert loaded["ProgramArguments"][-1].endswith("/watchdog_watch.py")
    assert loaded["StartInterval"] == watchdog_watch.WATCHDOG_INTERVAL_SECONDS
    watchdog = plistlib.loads((plist.parent / "com.regime.observation-watchdog.plist").read_bytes())
    assert watchdog["StartInterval"] == watchdog_watch.WATCHDOG_INTERVAL_SECONDS
