"""Second-order monitor: alert when the observation watchdog stops reporting.

The observation watchdog is the only component that notices a missed daily or
weekly publication. If it stops running nothing else notices, so this module
watches the watchdog's own heartbeat and raises an incident when that
heartbeat is missing, from the future, or older than two watchdog intervals.
"""

from datetime import datetime, timezone
import json
from pathlib import Path

from observation_watchdog import deliver_once, register_incident
from strategy_receipts import atomic_json

WATCHDOG_INTERVAL_SECONDS = 300  # deploy/com.regime.observation-watchdog.plist StartInterval
SEVERITY = "SEV1"


def raise_incident(root, result, *, env=None, send=None, now=None):
    """Register and announce one stale-watchdog incident, once per epoch."""
    trigger = dict(kind="watchdog_stale", reason=result["reason"],
                   watchdog_checked_at=result["watchdog_checked_at"])
    incident_id = register_incident(root, trigger, detected_at=result["checked_at"],
                                    severity=SEVERITY)
    message = dict(
        event_id=f"WATCHDOG-WATCH-{incident_id[:12]}",
        event_type="HEALTH_FAILED",
        severity="CRITICAL",
        source="SYSTEM",
        timestamp=result["checked_at"],
        message=(f"Observation watchdog heartbeat {result['reason']}: last checked_at "
                 f"{result['watchdog_checked_at']}, age {result['watchdog_age_seconds']} seconds"),
        metadata=dict(incident_id=incident_id, severity=SEVERITY, reason=result["reason"],
                      watchdog_checked_at=result["watchdog_checked_at"], execution_enabled=False),
    )
    return incident_id, deliver_once(root, incident_id, message, env=env, send=send, now=now)


def check(root=Path("var"), *, now=None, interval=WATCHDOG_INTERVAL_SECONDS, env=None, send=None):
    """Report whether the observation watchdog ran within twice its interval."""
    root = Path(root)
    now = now or datetime.now(timezone.utc)
    first_run = not (root / "observation-watchdog/watcher.json").exists()
    checked_at = age = None
    try:
        report = json.loads((root / "observation-watchdog/latest.json").read_text())
        checked_at = report["checked_at"]
        age = (now - datetime.fromisoformat(checked_at)).total_seconds()
        reason = ("watchdog_heartbeat_future" if age < 0
                  else "watchdog_heartbeat_stale" if age > 2 * interval else None)
    except (OSError, ValueError, KeyError, TypeError):
        reason = "watchdog_heartbeat_missing"
    result = dict(checked_at=now.isoformat(), stale_after_seconds=2 * interval,
                  status="ALERT_REQUIRED" if reason else "WATCHDOG_CURRENT", reason=reason,
                  watchdog_checked_at=checked_at, watchdog_age_seconds=age,
                  incident_id=None, external_delivery=False, execution_enabled=False)
    if reason == "watchdog_heartbeat_missing" and first_run:
        # One interval of grace so installing the pair does not raise a false alarm.
        result["status"] = "WATCHDOG_AWAITING_FIRST_RUN"
        reason = result["reason"] = None
    if reason:
        result["incident_id"], result["delivery"] = raise_incident(root, result, env=env,
                                                                   send=send, now=now)
        result["external_delivery"] = bool(result["delivery"].get("delivered"))
    atomic_json(root / "observation-watchdog/watcher.json", result)
    return result


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
