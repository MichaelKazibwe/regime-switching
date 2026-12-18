"""Check scoring and genuine forecast maturity without issuing observations."""

import pytest

from macro_challenger_review import issued_review, scores
from strategy_integrity import fingerprint
from strategy_receipts import atomic_json


def test_scores_use_multiclass_brier_and_leave_empty_sets_unavailable():
    assert scores([])["brier"] is None
    assert scores([([.25]*4, 0)])["brier"]==pytest.approx(.75)
    with pytest.raises(ValueError,match="normalized"):
        scores([([.2]*4, 0)])


def test_sealed_forecast_waits_for_maturity_then_preserves_missing_outcome(tmp_path):
    draft=dict(protocol_id="test",market_session="2026-01-02",source_hashes={"method":"sealed"},
               prediction=dict(settings={"horizon_sessions":1},probabilities=[.25]*4,baseline=[.25]*4))
    atomic_json(tmp_path/"2026-01-02-test.json",dict(issued_at="2026-01-02T22:00:00Z",
                 forecast={**draft,"forecast_id":fingerprint(draft)}))
    features=[{"date":"2026-01-02"},{"date":"2026-01-05","macro_valid":False}]
    pending=issued_review(tmp_path,features,label_sources={"method":"sealed"},cutoff="2026-01-02")["test"]
    assert pending["pending"]==1 and pending["model"]["outcomes"]==0
    matured=issued_review(tmp_path,features,label_sources={"method":"sealed"},cutoff="2026-01-05")["test"]
    assert matured["pending"]==0 and matured["unscorable"]==1 and matured["model"]["brier"] is None
