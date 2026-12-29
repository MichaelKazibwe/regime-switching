from pathlib import Path
from types import SimpleNamespace

import pytest

import pilot_daily
from strategy_integrity import fingerprint
from strategy_receipts import atomic_json


def test_revision_rejects_traversal_and_manifest_mismatch(tmp_path, monkeypatch):
    atomic_json(tmp_path / "latest.json", dict(revision="../outside"))
    with pytest.raises(ValueError, match="revision"):
        pilot_daily.revision_directory(tmp_path)
    atomic_json(tmp_path / "latest.json", dict(revision="a" * 64))
    monkeypatch.setattr(pilot_daily, "verify_snapshot", lambda _: {"market_session": "2026-11-13"})
    with pytest.raises(ValueError, match="mismatch"):
        pilot_daily.revision_directory(tmp_path)


def test_atomic_refresh_preserves_state_on_failure_and_rejects_rollback(monkeypatch):
    app = SimpleNamespace(payload={"training": {"market_session": "2026-11-13"}}, document="original", synthetic=False)
    monkeypatch.setattr(pilot_daily, "revision_directory", lambda _: ("new", Path("snapshot")))
    def invalid(*_):
        raise ValueError("Bad PDF binding")
    monkeypatch.setattr(pilot_daily, "candidate", invalid)
    with pytest.raises(ValueError, match="PDF"):
        pilot_daily.refresh(app, "daily", "state", None)
    assert app.document == "original"
    monkeypatch.setattr(pilot_daily, "candidate", lambda *_: SimpleNamespace(payload={"training": {"market_session": "2026-11-12"}}, synthetic=False))
    with pytest.raises(ValueError, match="rollback"):
        pilot_daily.refresh(app, "daily", "state", None)
    assert app.document == "original"
    monkeypatch.setattr(pilot_daily, "candidate", lambda *_: SimpleNamespace(
        payload={"training": {"market_session": "2026-11-14"}}, synthetic=True))
    with pytest.raises(ValueError, match="Synthetic"):
        pilot_daily.refresh(app, "daily", "state", None)
    assert app.document == "original"


def test_refresh_swaps_all_bindings_and_deduplicates(monkeypatch):
    updated = SimpleNamespace(**{field: field for field in pilot_daily.FIELDS}, synthetic=False)
    updated.payload = {"training": {"market_session": "2026-11-16"}}
    app = SimpleNamespace(payload={"training": {"market_session": "2026-11-13"}}, synthetic=False)
    monkeypatch.setattr(pilot_daily, "revision_directory", lambda _: ("new", Path("snapshot")))
    calls = []
    def build(*args):
        calls.append(args)
        return updated
    monkeypatch.setattr(pilot_daily, "candidate", build)
    assert pilot_daily.refresh(app, "daily", "state", None) == "new"
    assert all(getattr(app, field) == getattr(updated, field) for field in pilot_daily.FIELDS)
    assert pilot_daily.refresh(app, "daily", "state", "new") == "new"
    assert len(calls) == 1


def test_daily_tick_waits_for_current_capture(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = Path("var/dashboard-live")
    root.mkdir(parents=True)
    atomic_json(root / "latest.json", dict(market_session="2026-11-12"))
    monkeypatch.setattr(pilot_daily, "usable_session", lambda _: __import__("pandas").Timestamp("2026-11-13"))
    result = pilot_daily.tick(Path("state"))
    assert result["status"] == "WAITING_FOR_VERIFIED_DAILY_CAPTURE"


def test_revision_binds_the_complete_manifest(tmp_path, monkeypatch):
    manifest = dict(schema_version=1, market_session="2026-11-13", files={"prices.csv": "hash"})
    revision = fingerprint(manifest)
    atomic_json(tmp_path / "latest.json", dict(revision=revision))
    monkeypatch.setattr(pilot_daily, "verify_snapshot", lambda _: manifest)
    assert pilot_daily.revision_directory(tmp_path) == (revision, tmp_path / revision)


def test_frozen_green_heartbeat_expires_without_republishing():
    from datetime import datetime, timezone
    from dashboard_runtime import age_runtime
    original=dict(scheduler=dict(status='COMPLETED',checked_at='2026-11-16T20:00:00+00:00',heartbeat_recent=True))
    result=age_runtime(original,now=datetime(2026,11,17,0,tzinfo=timezone.utc))
    assert not result['scheduler']['heartbeat_recent']
    assert not result['scheduler']['healthy']
    assert original['scheduler']['heartbeat_recent']


def test_failed_daily_publish_keeps_revision_and_writes_failure(tmp_path, monkeypatch):
    atomic_json(tmp_path/'heartbeat.json',dict(status='PUBLISHED',revision='a'*64))
    def fail(*args, **kwargs):
        raise RuntimeError('Synthetic failure')
    monkeypatch.setattr(pilot_daily,'_tick',fail)
    with pytest.raises(RuntimeError):
        pilot_daily.tick(tmp_path)
    data=__import__('json').loads((tmp_path/'heartbeat.json').read_text())
    assert data['status']=='FAILED' and data['retained_revision']=='a'*64


def test_linux_filesystem_publication_is_verified_before_pointer(tmp_path, monkeypatch):
    from research_publisher import filesystem_publish
    import research_publisher
    monkeypatch.setattr(research_publisher,'historical_weekly_session',lambda _: '2026-11-13')
    import weekly_portfolios
    source=tmp_path/'source'
    source.mkdir()
    (source/'sample').write_text('verified')
    monkeypatch.setattr(weekly_portfolios,'verify',lambda _:dict(research_id='b'*64,market_session='2026-11-13'))
    result=filesystem_publish(source,tmp_path/'published',kind='weekly')
    assert result=='b'*64
    assert (tmp_path/'published'/result/'sample').read_text()=='verified'
    assert __import__('json').loads((tmp_path/'published/latest.json').read_text())['research_id']==result
    assert filesystem_publish(source,tmp_path/'published',kind='weekly')==result


def test_readiness_distinguishes_missing_capabilities(tmp_path):
    from pilot_readiness import inspect_features
    result=inspect_features(tmp_path)
    assert not result['ready']
    assert set(result['capabilities'])=={'research_snapshot','cycle_benchmark','macro_alpha','weekly_portfolios'}
    assert not result['production_approval'] and not result['execution_enabled']


def test_local_image_retirement_keeps_rollback_and_container_references(tmp_path):
    import pytest
    from pilot_image_retention import retire
    from strategy_receipts import atomic_json

    active, prior, failed = ["sha256:" + letter*64 for letter in "abc"]
    source = "e"*40
    tag = "regime-pilot:failed"
    queue = tmp_path / "retirements.json"
    failure = dict(tag=tag,image=failed,corrected_by=source,failure_evidence="CI run")
    atomic_json(queue,{"failed_images":[failure]})
    atomic_json(tmp_path/"rollout.json",dict(status="PASSED_LOCAL_ROLLOUT",ready=True,
                                            image=active,previous_image=prior,source_commit=source))
    removed = []
    containers = ["stopped-container"]
    observations = {"live":f"{active} true healthy","tag":failed}

    def docker(*args):
        if args[:2] == ("image","ls"):
            return tag
        if args[:2] == ("image","inspect"):
            return observations["tag"] if args[2] == tag else prior
        if args[0] == "inspect":
            return observations["live"]
        if args[0] == "ps":
            return "\n".join(containers)
        assert args == ("image","rm",tag)
        removed.append(tag)
        return ""

    assert retire(queue,apply=True,invoke=docker)["images"][0]["status"] == "HELD_BY_CONTAINER"
    containers.clear()
    assert retire(queue,invoke=docker)["images"][0]["status"] == "ELIGIBLE"
    observations["tag"] = "sha256:"+"d"*64
    assert retire(queue,apply=True,invoke=docker)["images"][0]["status"] == "TAG_DIGEST_CHANGED"
    observations["tag"] = failed
    observations["live"] = f"{active} true unhealthy"
    with pytest.raises(ValueError,match="healthy qualified"):
        retire(queue,apply=True,invoke=docker)
    observations["live"] = f"{active} true healthy"
    assert removed == []
    assert retire(queue,apply=True,invoke=docker)["images"][0]["status"] == "RETIRED"
    assert removed == [tag]
    atomic_json(queue,{"failed_images":[dict(failure,image=prior)]})
    with pytest.raises(ValueError,match="protected"):
        retire(queue,apply=True,invoke=docker)


def test_telemetry_timeout_preserves_daily_publication(tmp_path, monkeypatch):
    from subprocess import TimeoutExpired

    import dashboard_runtime
    import research_publisher
    from strategy_integrity import strict_json

    monkeypatch.setattr(dashboard_runtime, 'runtime', lambda: {})

    def timeout(_):
        heartbeat = strict_json(tmp_path / 'heartbeat.json')
        assert heartbeat['status'] == 'PUBLISHED'
        assert heartbeat['telemetry_status'] == 'PENDING'
        raise TimeoutExpired('isolated publisher', 90)

    monkeypatch.setattr(research_publisher, 'publish_runtime', timeout)
    result = pilot_daily.record_publication(tmp_path, dict(status='PUBLISHED', revision='a' * 64),
                                           publish_vm=True)
    assert result['status'] == 'PUBLISHED'
    assert result['telemetry_status'] == 'FAILED'
    assert strict_json(tmp_path / 'heartbeat.json') == result
    summary = dashboard_runtime.pipeline_summary({'stages': {'daily': result}})
    assert summary['stages']['daily']['telemetry_status'] == 'FAILED'


def test_close_monitor_caches_session_and_retains_original_date(monkeypatch):
    from datetime import datetime, timezone
    import pandas as pd
    import pilot_server

    monitor = pilot_server.CloseMonitor()
    now = datetime(2026, 12, 24, 21, tzinfo=timezone.utc)
    calls = []

    def provider(symbols, **options):
        calls.append(options)
        assert not options["threads"] and options["auto_adjust"]
        frame = pd.DataFrame([[100., 90., 80.]], columns=symbols, index=pd.to_datetime(["2026-12-24"]))
        return pd.concat({"Close": frame}, axis=1)

    monkeypatch.setattr(monitor, "download", provider)
    current = monitor.read(now)
    assert current["status"] == "CURRENT" and current["observation"]["quotes"]["IEF"] == 90.
    assert monitor.read(now) == current and len(calls) == 1
    late = monitor.read(now.replace(day=28, hour=22))
    assert late["expected"] == "2026-12-28" and late["status"] == "RETAINED"
    assert late["observation"] == current["observation"] and len(calls) == 2
    assert late["execution_enabled"] is False


def test_close_monitor_rejects_nan_and_future_rows(monkeypatch):
    from datetime import datetime, timezone
    import pandas as pd
    from pilot_server import CloseMonitor

    for day, price in (("2026-12-24", float("nan")), ("2026-12-28", 100.)):
        monitor = CloseMonitor()
        frame = pd.DataFrame([[100., 90., price]], columns=monitor.symbols, index=pd.to_datetime([day]))
        monkeypatch.setattr(monitor, "download", lambda *a, **k: pd.concat({"Close": frame}, axis=1))
        value = monitor.read(datetime(2026, 12, 24, 21, tzinfo=timezone.utc))
        assert value["status"] == "UNAVAILABLE" and value["observation"] is None


def test_local_mirror_opt_in_and_failed_delivery(tmp_path, monkeypatch):
    import research_publisher as publisher

    monkeypatch.setattr(publisher, "__file__", str(tmp_path / "research_publisher.py"))
    root = tmp_path / "var/development-preview"
    root.mkdir(parents=True)
    calls = []

    def publish(source, destination, *, kind):
        calls.append((destination, kind))
        if kind == "weekly":
            raise ValueError("unverified")
        return "a" * 64

    monkeypatch.setattr(publisher, "filesystem_publish", publish)
    publisher.mirror_preview(root.parent / "pilot-daily/snapshots/revision", kind="daily")
    assert calls == []
    (root / "enable-verified-mirror").touch()
    publisher.mirror_preview(root.parent / "pilot-daily/snapshots/revision", kind="daily")
    publisher.mirror_preview(root.parent / "weekly-portfolios/runs/revision", kind="weekly")
    assert calls == [(root / "daily-current", "daily"), (root / "weekly-current", "weekly")]
    assert (root / "daily-mirror.json").is_file()
    assert not (root / "weekly-mirror.json").exists()


def test_local_mirror_rejects_linked_target(tmp_path, monkeypatch):
    import research_publisher as publisher

    monkeypatch.setattr(publisher, "__file__", str(tmp_path / "research_publisher.py"))
    root = tmp_path / "var/development-preview"
    root.mkdir(parents=True)
    (root / "enable-verified-mirror").touch()
    (root / "daily-current").symlink_to(tmp_path)
    monkeypatch.setattr(publisher, "filesystem_publish", lambda *_a, **_kw: pytest.fail("linked target"))
    publisher.mirror_preview(root.parent / "pilot-daily/snapshots/revision", kind="daily")


def test_daily_image_mismatch_waits_for_changed_immutable_image(tmp_path, monkeypatch):
    monkeypatch.delenv("PILOT_DAILY_PUBLISH_ROOT", raising=False)
    current = "sha256:" + "a" * 64
    monkeypatch.setattr(pilot_daily, "installed_image", lambda: current)
    calls = []

    def publish(directory, image):
        calls.append(image)
        if image.endswith("a"):
            raise pilot_daily.DailyImageMismatch()

    monkeypatch.setattr(pilot_daily, "publish", publish)
    status, target = pilot_daily.deliver_daily(tmp_path, "one", {})
    assert status == "WAITING_FOR_COMPATIBLE_DAILY_IMAGE"
    previous = dict(status=status, target=target, revision="one")
    assert pilot_daily.deliver_daily(tmp_path, "one", previous) == (status, target)
    assert calls == [current]
    current = "sha256:" + "b" * 64
    assert pilot_daily.deliver_daily(tmp_path, "one", previous) == ("PUBLISHED", current)
    assert calls == [target, current]
