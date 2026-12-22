import fcntl

import local_v1_check as qa


def test_pressure_blocks_launch(monkeypatch, tmp_path):
    monkeypatch.setattr(qa, "STATE", tmp_path)
    for metrics in (dict(load=8, free_percent=50), dict(load=1, free_percent=24)):
        monkeypatch.setattr(qa, "sample", lambda: metrics)
        assert qa.run(["pytest"]) == 75
    assert not list(tmp_path.glob("*.log"))


def test_duplicate_is_blocked(monkeypatch, tmp_path):
    monkeypatch.setattr(qa, "STATE", tmp_path)
    with (tmp_path / "qa.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        assert qa.run(["webkit"]) == 75


def test_full_browser_fixture_rejects_live_metadata(monkeypatch, tmp_path):
    import pytest
    monkeypatch.setattr(qa, "STATE", tmp_path)
    monkeypatch.setattr(qa, "sample", lambda: dict(load=1, free_percent=50))
    monkeypatch.setenv("REGIME_QA_FIXTURE", str(tmp_path))
    (tmp_path / "fixture.json").write_text(
        '{"synthetic_fixture":true,"execution_enabled":true,"public_data_qualification":false}'
    )
    with pytest.raises(ValueError, match="disabled synthetic"):
        qa.run(["chromium", "--full-fixture"])
    assert not list(tmp_path.glob("*.log"))
