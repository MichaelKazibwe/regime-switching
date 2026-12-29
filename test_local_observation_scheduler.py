import json

import local_observation_scheduler as scheduler


def test_current_session_skips_job_and_writes_heartbeat(tmp_path, monkeypatch):
    import dashboard_publication

    published = []
    monkeypatch.setattr(
        dashboard_publication, "publish", lambda *args: published.append(args)
    )
    monkeypatch.setattr(
        scheduler,
        "usable_session",
        lambda _: __import__("datetime").datetime(2026, 10, 30),
    )
    path = tmp_path / "var/live-observation-cycle/latest.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(dict(status="PASSED_SHADOW_ONLY", market_session="2026-10-30"))
    )
    monkeypatch.setattr(
        scheduler,
        "run_bounded",
        lambda *_, **__: (_ for _ in ()).throw(AssertionError("duplicate")),
    )
    assert scheduler.tick(tmp_path) == 0
    assert len(published) == 1
    report = json.loads(
        (tmp_path / "var/local-observation-scheduler/heartbeat.json").read_text()
    )
    assert report["status"] == "CURRENT_SESSION_ALREADY_VALIDATED"
    assert not report["execution_enabled"]


def test_job_failure_is_retained(tmp_path, monkeypatch):
    monkeypatch.setattr(
        scheduler,
        "usable_session",
        lambda _: __import__("datetime").datetime(2026, 10, 30),
    )
    monkeypatch.setattr(
        scheduler,
        "run_bounded",
        lambda *_, **__: __import__("types").SimpleNamespace(returncode=2),
    )
    assert scheduler.tick(tmp_path) == 2
    report = json.loads(
        (tmp_path / "var/local-observation-scheduler/heartbeat.json").read_text()
    )
    assert report["status"] == "FAILED"
    assert report["exit_code"] == 2


def test_calendar_failure_writes_actionable_heartbeat(tmp_path, monkeypatch):
    def unavailable(_):
        raise ValueError("no valid calendar")

    monkeypatch.setattr(scheduler, "usable_session", unavailable)
    assert scheduler.tick(tmp_path) == 1
    state = tmp_path / "var/local-observation-scheduler"
    failed = json.loads((state / "heartbeat.json").read_text())
    assert failed["status"] == "FAILED" and failed["stage"] == "CALENDAR"
    assert not (state / "attempts.json").exists()


def test_concurrent_tick_does_not_consume_previous_success(tmp_path):
    import fcntl
    from pilot_collect import collect

    state = tmp_path / "var/local-observation-scheduler"
    state.mkdir(parents=True)
    (state / "heartbeat.json").write_text('{"status":"COMPLETED"}')
    with (state / "tick.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        assert collect(tmp_path)["status"] == "WAITING_FOR_OBSERVATION_LOCK"
    assert not (state / "attempts.json").exists()


def test_reviewed_training_collector_identity():
    # A change requires a separately reviewed cohort before rollout.
    assert scheduler.file_hash(scheduler.ROOT / "strategy_training_data.py") == (
        "9d412017230b9e0c24067ac5aad937aef022a495e1676d5bc43e90aeaee5c418"
    )


def test_pipeline_waits_for_busy_collector_before_bootstrap(tmp_path, monkeypatch):
    import pilot_pipeline

    monkeypatch.setenv("PILOT_TELEMETRY_ROOT", str(tmp_path / "telemetry"))
    monkeypatch.setattr(pilot_pipeline, "collect", lambda _: {"status": "WAITING_FOR_OBSERVATION_LOCK"})
    result = pilot_pipeline.run(tmp_path)
    assert result["status"] == "WAITING"
    assert list(result["stages"]) == ["collection"]
    assert result["waiting_stages"] == ["collection"]


def test_failed_worker_exit_75_is_not_lock_contention(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import pytest
    from pilot_collect import collect

    monkeypatch.setattr(scheduler, "run_bounded", lambda *a, **k: SimpleNamespace(returncode=75))
    with pytest.raises(RuntimeError, match="validation did not pass"):
        collect(tmp_path)


def test_resource_pause_retains_retry_budget_and_skips_pipeline(tmp_path, monkeypatch):
    import pilot_pipeline

    monkeypatch.setattr(scheduler, "resource_ready", lambda _: False)
    monkeypatch.setenv("PILOT_TELEMETRY_ROOT", str(tmp_path / "telemetry"))
    result = pilot_pipeline.run(tmp_path)
    assert result["status"] == "WAITING"
    assert result["stages"]["collection"]["status"] == "WAITING_FOR_RESOURCES"
    assert list(result["stages"]) == ["collection"]
    assert not (tmp_path / "var/local-observation-scheduler/attempts.json").exists()
