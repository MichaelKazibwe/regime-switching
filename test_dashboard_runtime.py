from datetime import datetime, timezone
from io import BytesIO
from types import SimpleNamespace

from dashboard_runtime import runtime
from strategy_dashboard_server import handler


def test_absent_observations_are_unavailable_not_zero_performance(tmp_path):
    report = runtime(tmp_path, now=datetime(2026, 11, 2, 14, tzinfo=timezone.utc))
    assert report["scheduler"]["heartbeat_recent"] is False
    assert report["prospective"]["status"] == "UNAVAILABLE"
    assert "metrics" not in report["prospective"]
    assert not report["execution_enabled"]


def test_runtime_endpoint_auth_and_same_origin(monkeypatch):
    import dashboard_runtime

    calls = []
    monkeypatch.setattr(
        dashboard_runtime, "runtime", lambda: calls.append(True) or {"status": "safe"}
    )
    h = object.__new__(handler(SimpleNamespace(), "a" * 64))
    h.server = SimpleNamespace(server_port=8769)
    h.path = "/api/observations"
    h.headers = {"Host": "127.0.0.1:8769"}
    h.wfile = BytesIO()
    h.send_response = lambda code: setattr(h, "code", code)
    h.send_header = lambda *args: None
    h.end_headers = lambda: None
    h.do_GET()
    assert h.code == 401 and not calls
    h.headers["Authorization"] = "Bearer " + "a" * 64
    h.do_GET()
    assert h.code == 200 and calls == [True]
    h.headers["Origin"] = "https://untrusted.invalid"
    h.do_GET()
    assert h.code == 403 and calls == [True]


def test_pipeline_records_success_and_failed_stage_timing(tmp_path, monkeypatch):
    import json
    import pytest
    import pilot_pipeline

    monkeypatch.setenv("PILOT_TELEMETRY_ROOT", str(tmp_path / "telemetry"))
    for name in ("collect", "bootstrap_snapshot", "benchmark", "train", "daily"):
        monkeypatch.setattr(pilot_pipeline, name, lambda *args, **kwargs: {
            "status": "COMPLETED", "directory": "/private/operator-data",
        })

    def failed_weekly(*args, **kwargs):
        raise ValueError("invalid input")

    monkeypatch.setattr(pilot_pipeline, "weekly", failed_weekly)
    with pytest.raises(ValueError, match="invalid input"):
        pilot_pipeline.run(tmp_path)

    published = json.loads((tmp_path / "telemetry/current.json").read_text())["pipeline"]
    assert published["status"] == "FAILED"
    assert published["stage"] == "weekly"
    assert published["duration_seconds"] >= 0
    assert published["stages"]["collection"]["status"] == "COMPLETED"
    assert published["stages"]["weekly"]["status"] == "FAILED"
    assert all(stage["duration_seconds"] >= 0 for stage in published["stages"].values())
    assert "/private/" not in json.dumps(published)


def test_observation_monitor_recovers_from_invalid_telemetry(tmp_path):
    import json
    from dashboard_runtime import observation_runtime

    now = datetime(2026, 12, 18, 19, tzinfo=timezone.utc)
    snapshot = tmp_path / "monitoring-runtime.json"
    telemetry = tmp_path / "telemetry.json"
    evidence = runtime(tmp_path, now=now)
    evidence["prospective"] = {"status": "PROSPECTIVE_SHADOW_TRACK_RECORD", "return_sessions": 16}
    snapshot.write_text(json.dumps(evidence))
    telemetry.write_text('{"synthetic": true}')
    report = observation_runtime(telemetry, snapshot, now=now)
    assert report["evidence_source"] == "SEALED_SNAPSHOT"
    assert report["prospective"]["return_sessions"] == 16

    telemetry.write_text(json.dumps(evidence))
    assert observation_runtime(telemetry, snapshot, now=now)["evidence_source"] == "LIVE_TELEMETRY"


def test_runtime_publisher_rejects_placeholder_before_writing(tmp_path, monkeypatch):
    import pytest
    from research_publisher import publish_runtime

    monkeypatch.setenv("PILOT_TELEMETRY_ROOT", str(tmp_path))
    path = tmp_path / "current.json"
    path.write_text('{"existing": true}')
    with pytest.raises(ValueError, match="Invalid runtime evidence"):
        publish_runtime({"synthetic": True})
    assert path.read_text() == '{"existing": true}'


def test_local_status_during_collection_preserves_frozen_research(tmp_path):
    import json
    from dashboard_runtime import observation_runtime

    now = datetime(2026, 12, 18, 19, tzinfo=timezone.utc)
    snapshot = tmp_path / "snapshot.json"
    frozen = runtime(tmp_path, now=datetime(2026, 12, 17, 19, tzinfo=timezone.utc))
    snapshot.write_text(json.dumps(frozen))
    path = tmp_path / "local-observation-scheduler/heartbeat.json"
    path.parent.mkdir()
    path.write_text(json.dumps(dict(status="RUNNING", checked_at=now.isoformat(), log="/private/path")))
    result = observation_runtime(None, snapshot, now=now, local_operations=tmp_path)
    assert result["scheduler"]["heartbeat_recent"] and not result["scheduler"]["healthy"]
    assert result["scheduler"]["status"] == "RUNNING"
    assert result["checked_at"] == frozen["checked_at"]
    assert result["prospective"] == frozen["prospective"]
    assert "/private/path" not in json.dumps(result)
    assert observation_runtime(None, snapshot, now=now)["scheduler"]["status"] == "UNAVAILABLE"
