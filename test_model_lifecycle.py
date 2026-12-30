from datetime import datetime, timedelta, timezone
import numpy as np
import pytest
import model_lifecycle as life
import model_diagnostics as diag


def move(root, v, *states):
    for state in states:
        e = life.record(root, v, state, "test")
    return e["version"]


def test_version_and_approval(tmp_path):
    a = {"model_id": "m", "fit": 1}
    v = move(
        tmp_path,
        a,
        "DEVELOPMENT",
        "INITIAL_VALIDATION",
        "VALIDATED_CANDIDATE",
        "PENDING_APPROVAL",
    )
    gates = dict.fromkeys(life.GATES, True)
    with pytest.raises(PermissionError):
        life.record(tmp_path, a, "APPROVED_INCUMBENT", "test", gates=gates)

    def verify(*args):
        return True

    with pytest.raises(PermissionError):
        life.record(tmp_path, a, "APPROVED_INCUMBENT", "test", approval_verifier=verify)
    life.record(
        tmp_path, a, "APPROVED_INCUMBENT", "test", approval_verifier=verify, gates=gates
    )
    b = dict(a, fit=2)
    move(
        tmp_path,
        b,
        "DEVELOPMENT",
        "CHALLENGER_TRAINING",
        "CHALLENGER_VALIDATION",
        "PROSPECTIVE_SHADOW",
        "PENDING_PROMOTION",
    )
    life.record(tmp_path, b, "PROMOTED", "test", approval_verifier=verify, gates=gates)
    move(tmp_path, b, "SUSPENDED")
    with pytest.raises(PermissionError):
        life.record(
            tmp_path, b, "ROLLED_BACK", "test", fallback=v, approval_verifier=verify
        )
    life.record(
        tmp_path,
        b,
        "ROLLED_BACK",
        "test",
        fallback=v,
        approval_verifier=verify,
        gates={"funding_and_risk_verified": True},
    )
    life.record(tmp_path, b, "RETIRED", "test", approval_verifier=verify)
    assert life.history(tmp_path)[-1]["state"] == "RETIRED"
    with life.locked(tmp_path), pytest.raises(BlockingIOError):
        life.record(tmp_path, dict(a, fit=3), "DEVELOPMENT", "test")
    (tmp_path / "versions" / (v + ".json")).write_text("{}")
    with pytest.raises(ValueError):
        life.history(tmp_path)


def test_rejection_and_maturity(tmp_path):
    a = {"model_id": "m"}
    move(tmp_path, a, "DEVELOPMENT", "INITIAL_VALIDATION", "REJECTED")
    with pytest.raises(ValueError):
        move(tmp_path, a, "PROMOTED")
    assert set(life.blockers({}, 0, 1)) == set(life.CHECKS) | {"new_observations"}
    t = datetime(2026, 1, 1, tzinfo=timezone.utc)
    dates = [t + timedelta(days=i) for i in range(8)]
    args = (dates[:6], dates[:6], dates[1:7], dates[5])
    assert diag.window(*args) == [0, 1, 2, 3]
    assert diag.window(*args, size=2, embargo=1) == [1, 2]
    assert diag.window(dates[:6], dates[1:7], dates[1:7], dates[5]) == []


def test_research_estimators():
    x = np.arange(100.0).reshape(50, 2)
    w, m, c, n = diag.moments(x, 13)
    assert w.sum() == pytest.approx(1) and w[-1] / w[-14] == pytest.approx(2)
    assert n == pytest.approx(1 / (w @ w)) and np.allclose(c, np.cov(x.T, aweights=w))
    assert np.allclose(m, w @ x)
    assert diag.normal_update(0, 1, [2], 1, prior_end=0, dates=[1]) == (1, 0.5)
    with pytest.raises(ValueError):
        diag.normal_update(0, 1, [2], 1, prior_end=1, dates=[1])
    assert np.allclose(
        diag.transition_posterior([[1, 1], [1, 1]], [[2, 0], [0, 2]]),
        [[0.75, 0.25], [0.25, 0.75]],
    )
    assert diag.adapt([1], [3], 0.5, 1, 0, 4)[0][0] == 1.5
    assert diag.drift(np.zeros(50), np.ones(50))["psi"] > 0.25
    assert diag.drift(x[:, 0], x[:, 0])["psi"] == 0
    assert diag.paired(x[:, 0], x[:, 0], family=6)["p_adjusted"] == 1
    with pytest.raises(ValueError):
        diag.drift([np.nan] * 50, np.ones(50))


def test_repeated_warnings_cooldown():
    from strategy_integrity import strict_json
    from scheduled_model_review import CONFIG, period

    p = strict_json(CONFIG)
    day = datetime(2026, 12, 31).date()
    history = []
    for i in range(3):
        history.append(
            diag.warnings(
                dict(brier=[0.4, 0.46], volatility=[0.1, 0.2], psi=0.26),
                p,
                history,
                day + timedelta(days=i),
            )
        )
    assert not history[0]["emitted"] and not history[2]["emitted"]
    assert history[1]["emitted"] == ["brier", "volatility", "psi"]
    for cadence in ("annual", "semiannual", "quarterly", "monthly"):
        assert period(day, cadence)[1] == day + timedelta(days=1)
    assert period(day, "weekly")[0].weekday() == 0


def test_scheduler_recovery_and_stale_ui(tmp_path, monkeypatch):
    from pilot_server import lifecycle_summary
    import scheduled_model_review as jobs
    import local_observation_scheduler

    bundle = tmp_path / "bundle"
    bundle.write_text("{}")
    (tmp_path / "manifest.json").write_text("{}")
    stamp = datetime(2026, 1, 7, tzinfo=timezone.utc)

    def run():
        return jobs.tick(bundle, tmp_path, root=tmp_path, now=stamp)

    monkeypatch.setattr(
        local_observation_scheduler, "resource_ready", lambda root: True
    )

    def fail(*args):
        raise ValueError("bad input")

    monkeypatch.setattr(jobs, "snapshot", fail)
    with pytest.raises(ValueError):
        run()
    assert (tmp_path / "operator-alert.json").exists() and not (
        tmp_path / "latest.json"
    ).exists()

    def ok(*args):
        return dict(
            models=[dict(model_id="test", version="a")],
            research_id="new",
            cutoff="2026-01-02",
            execution_enabled=False,
            promotion_enabled=False,
            drift={},
            decision="RETAIN_INCUMBENT",
            blockers=["holdout_clean"],
            gates_missing=list(life.GATES),
        )

    monkeypatch.setattr(jobs, "snapshot", ok)
    first = run()
    assert first["attempt"] == 2 and run() == first
    assert len(life.history(tmp_path / "registry")) == 2
    assert lifecycle_summary("old", tmp_path) is None
    assert lifecycle_summary("new", tmp_path)["models"] == first["models"]
    (tmp_path / "jobs" / first["job"] / "review.json").write_text("{}")
    assert lifecycle_summary("new", tmp_path) is None


def test_qlike_forecast_comparison():
    xs = np.random.default_rng(42).normal(size=(156, 3))
    scores = diag.forecast_score(xs, [13, 26, 52, 104])
    assert scores["13"]["effective_n"] < scores["52"]["effective_n"] < 104
    assert scores["26"]["paired"]["family"] == 4
    with pytest.raises(ValueError):
        diag.forecast_score(np.ones((156, 3)), [13])
