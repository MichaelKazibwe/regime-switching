"""Read-only, allowlisted runtime diagnostics for the authenticated local viewer."""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3

from prospective_strategy_ledger import summary
from strategy_integrity import strict_json
from strategy_training_data import usable_session
from forward_cohort import database as cohort_database


def pipeline_summary(evidence):
    """Expose timing and status without internal paths or exception text."""
    if not isinstance(evidence, dict):
        return {"status": "UNAVAILABLE", "stages": {}}
    stages = {}
    for name in ("collection", "bootstrap", "benchmark", "alpha_training", "daily", "weekly", "strategy_experiment"):
        value = evidence.get("stages", {}).get(name)
        if isinstance(value, dict):
            stages[name] = {key: value[key] for key in ("status", "duration_seconds") if key in value}
            if name == "daily" and value.get("telemetry_status") in {"PUBLISHED", "FAILED", "PENDING"}:
                stages[name]["telemetry_status"] = value["telemetry_status"]
            if name == "strategy_experiment":
                stages[name].update({key: value[key] for key in ("scored", "outstanding")
                                     if type(value.get(key)) is int and value[key] >= 0})
    return {
        "status": evidence.get("status", "UNAVAILABLE"),
        "stage": evidence.get("stage"),
        "finished_at": evidence.get("finished_at"),
        "duration_seconds": evidence.get("duration_seconds"),
        "stages": stages,
    }


def operation_status(root, now):
    """Allowlisted status only. Do not copy private logs or change evidence dates."""
    result = {}
    try:
        result["pipeline"] = pipeline_summary(strict_json(root / "pilot-pipeline/heartbeat.json"))
    except (OSError, ValueError, TypeError, AttributeError):
        result["pipeline"] = pipeline_summary(None)
    try:
        tick = strict_json(root / "local-observation-scheduler/heartbeat.json")
        age = (now - datetime.fromisoformat(tick["checked_at"])).total_seconds()
        result["scheduler"] = dict(
            status=tick["status"],
            checked_at=tick["checked_at"],
            heartbeat_recent=0 <= age <= 7200,
        )
    except (OSError, ValueError, KeyError, TypeError):
        result["scheduler"] = dict(status="UNAVAILABLE", heartbeat_recent=False)
    return result


def runtime(root=Path("var"), *, now=None):
    now = now or datetime.now(timezone.utc)
    root = Path(root)
    result = dict(
        checked_at=now.isoformat(),
        expected_session=str(usable_session(now).date()),
        execution_enabled=False,
        promotion_enabled=False,
    )
    result.update(operation_status(root, now))
    try:
        result["prospective"] = summary(
            cohort_database(root / "strategy-operations-integrated-v1")
        )
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
        result["prospective"] = dict(status="UNAVAILABLE")
    from strategy_monthly_report import read_events

    result["cohorts"] = {}
    for name, directory in (
        ("institutional", "return-engine-shadow-v1"),
        ("dynamic", "dynamic-forward-v1"),
    ):
        try:
            events = read_events(cohort_database(root / directory))
            last = events[-1][0]
            metrics = {}
            for key, state in last["states"].items():
                marks = [m for event, _ in events for m in event["marks"][key]]
                metrics[key] = dict(
                    total_return=state["nav"] - 1,
                    maximum_drawdown=state["maximum_drawdown"],
                    return_sessions=len(marks),
                    cost_as_initial_capital=sum(
                        m["cost_as_initial_capital"] for m in marks
                    ),
                )
            result["cohorts"][name] = dict(
                last_session=last["session"], metrics=metrics
            )
        except (OSError, ValueError, KeyError, TypeError, IndexError, sqlite3.Error):
            result["cohorts"][name] = dict(status="UNAVAILABLE")
    return result


def age_runtime(evidence, *, now=None):
    """Recompute liveness at read time without modifying frozen research evidence."""
    from copy import deepcopy
    now = now or datetime.now(timezone.utc)
    result = deepcopy(evidence)
    result["served_at"] = now.isoformat()
    result["current_expected_session"] = str(usable_session(now).date())
    scheduler = result.setdefault('scheduler', {})
    try:
        stamp = datetime.fromisoformat(scheduler['checked_at'])
        if stamp.tzinfo is None:
            raise ValueError('Aware heartbeat required')
        age = (now-stamp).total_seconds()
        scheduler['heartbeat_age_seconds'] = max(0.,age)
        scheduler['heartbeat_recent'] = 0 <= age <= 7200
    except (KeyError, TypeError, ValueError):
        scheduler['heartbeat_recent'] = False
        scheduler['heartbeat_age_seconds'] = None
    scheduler['healthy'] = scheduler['heartbeat_recent'] and scheduler.get('status') in {
        'COMPLETED', 'CURRENT_SESSION_ALREADY_VALIDATED', 'IMPORTED_SESSION_READ_ONLY'}
    return result


def runtime_evidence_time(evidence, now):
    if not isinstance(evidence, dict):
        raise ValueError("Invalid runtime evidence")
    try:
        stamp = datetime.fromisoformat(evidence.get("checked_at"))
    except (TypeError, ValueError) as error:
        raise ValueError("Invalid runtime evidence timestamp") from error
    if (stamp.tzinfo is None or stamp > now or evidence.get("execution_enabled") is not False
            or evidence.get("promotion_enabled") is not False
            or not all(isinstance(evidence.get(key), dict)
                       for key in ("scheduler", "prospective", "cohorts", "pipeline"))):
        raise ValueError("Invalid runtime evidence")
    return stamp


def observation_runtime(telemetry, snapshot, *, now=None, local_operations=None):
    """Choose validated operational evidence while retaining a dated fallback."""
    now = now or datetime.now(timezone.utc)
    available = []
    for path, source in ((telemetry, "LIVE_TELEMETRY"), (snapshot, "SEALED_SNAPSHOT")):
        if path is None:
            continue
        try:
            evidence = strict_json(path)
            stamp = runtime_evidence_time(evidence, now)
            available.append((stamp, evidence, source))
        except (OSError, ValueError, TypeError, KeyError):
            continue
    if available:
        _, evidence, source = max(available, key=lambda row: row[0])
    else:
        evidence, source = runtime(now=now), "LOCAL_RUNTIME"
    if local_operations is not None:
        evidence = {**evidence, **operation_status(Path(local_operations), now),
                    "operations_source": "LOCAL_RUNTIME"}
    return {**age_runtime(evidence, now=now), "evidence_source": source}
