import pytest

from global_investment_baseline import _comparison, freeze_revision


def test_archived_comparison_preserves_precision():
    rows = [
        {"label": "Candidate", "status": "HISTORICAL_DIAGNOSTIC", "result": {"total_return": .03787352}},
        {"label": "USD cash proxy", "status": "HISTORICAL_DIAGNOSTIC", "result": {"total_return": .03941680}},
    ]
    spread = _comparison(rows)
    assert spread["display_spread_basis_points"] == -15
    assert spread["spread_basis_points"] == "-15.43280000"
    assert spread["candidate_display_percent"] == "3.79"
    assert spread["cash_display_percent"] == "3.94"
    assert _comparison(rows[:1])["status"] == "UNAVAILABLE_MATCHED_CASH"
    with pytest.raises(ValueError, match="Duplicate"):
        _comparison(rows + rows[:1])


def test_rejects_mismatched_reference_pdf(tmp_path, monkeypatch):
    for name in ("manifest.json", "recommendations.json", "dashboard-report.pdf", "other.pdf"):
        (tmp_path / name).write_text(name, encoding="utf-8")
    monkeypatch.setattr("global_investment_baseline.verify", lambda _: {})
    with pytest.raises(ValueError, match="Reference PDF does not match"):
        freeze_revision(tmp_path, reference_pdf=tmp_path / "other.pdf")
