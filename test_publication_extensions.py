"""Financial and operational checks for companion publications."""

from datetime import datetime, timezone
import json
import numpy as np
import pytest
from publication_analytics import diagnostics
from publication_schedule import issue
from sovereign_publications import configure, prepare, render


def test_identical_and_inverse_frozen_paths():
    def row(name, sign):
        r = np.tile([0.01, -0.01], 40) * sign
        return dict(
            name=name,
            history=[(i, x) for i, x in enumerate(np.cumprod(1 + r))],
            metrics=dict(volatility=float(np.std(r, ddof=1) * np.sqrt(252))),
        )

    t = dict(strategies=[row("a", 1), row("b", -1)], benchmarks=[row("cash", 0)])
    d = diagnostics(t)
    assert d["corr"][0, 1] == pytest.approx(-1)
    assert np.isnan(d["corr"][2]).all()
    assert d["cov"][0, 1] == pytest.approx(-(0.01**2) * 80 / 79 * 252)
    assert len(d["rolling"][0]["total"]) == 18
    assert d["rolling"][0]["total"][0] == pytest.approx(0.9999**31 * 1.01 - 1)
    assert np.isnan(d["rolling"][2]["ratio"]).all()
    t["strategies"][0]["history"].pop()
    with pytest.raises(ValueError):
        diagnostics(t)


def test_archive_replay_keeps_legacy_layout(data):
    spec = configure(dict(kind="quant", edition="Technical"))
    original = render(spec, data)
    data["extended"] = True
    assert ("covariance", 0) in prepare(data, spec)["pages"]
    assert render(spec, data) != original
    del data["extended"]
    assert render(spec, data) == original


def test_private_schedule_repeat_and_corruption(tmp_path, data):
    now = datetime.now(timezone.utc)
    key = issue(tmp_path, data, "weekly", now)
    assert issue(tmp_path, data, "weekly", now) == key
    folder = tmp_path / "weekly" / key
    assert not json.loads((folder / "receipt.json").read_bytes())["distribution"]
    (folder / "report.pdf").write_bytes(b"changed")
    with pytest.raises(ValueError):
        issue(tmp_path, data, "weekly", now)


def test_no_personal_evidence_without_pin(data, monkeypatch):
    from publication_evidence import bind_account

    spec = configure(dict(kind="wealth"))
    monkeypatch.delenv("REGIME_PUBLICATION_ACCESS_SHA256", raising=False)
    bind_account(data, spec, "one", datetime.now(timezone.utc))
    assert "private_review" not in data
    assert ("issuers", 0) not in prepare(data, spec)["pages"]


def test_signed_grant_requires_right_actor_and_live_dates(data, tmp_path, monkeypatch):
    from publication_evidence import bind_account
    from sovereign_publications import digest, canonical

    policy = {
        "users": {
            digest("one"): {
                "aggregate": {
                    "valid_from": "2020-01-01T00:00:00Z",
                    "valid_until": "2021-01-01T00:00:00Z",
                }
            }
        }
    }
    (tmp_path / "access.json").write_bytes(canonical(policy))
    monkeypatch.setenv("REGIME_PUBLICATION_EVIDENCE_ROOT", str(tmp_path))
    monkeypatch.setenv("REGIME_PUBLICATION_ACCESS_SHA256", digest(policy))
    data["stale"] = False
    spec = configure(dict(kind="wealth"))
    bind_account(data, spec, "two", datetime.now(timezone.utc))
    assert "private_review" not in data
    with pytest.raises(ValueError):
        bind_account(data, spec, "one", datetime.now(timezone.utc))
