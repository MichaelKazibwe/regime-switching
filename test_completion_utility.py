import pytest
from completion_utility import evaluate, check_groups
from types import SimpleNamespace as Record


def test_ablation_frontier():
    hold = dict(
        variance=0, net=0, reward=0, fee=0, tail=0, deviation=0, concentration=0
    )
    buy = dict(hold, reward=0.001, fee=0.002, net=-0.001, variance=0.0001)
    result = evaluate([hold, buy])
    assert result["efficient"] == [0]
    assert result["winners"]["return_only"]["index"] == 1
    assert result["winners"]["cost"]["index"] == 0
    with pytest.raises(ValueError):
        evaluate([dict(hold, tail=float("nan"))])


def test_country_floor_uses_issuer_mapping():
    cat = {s: Record(bucket="equity", satellite=False) for s in ("a", "b")}
    registry = Record(
        instruments={
            s: Record(region=r, sector="industry")
            for s, r in [("a", "us"), ("b", "eu")]
        }
    )
    with pytest.raises(ValueError):
        check_groups([0.2, 0], list(cat), cat, registry, dict(equity=0.35))
    assert check_groups([0.2, 0.05], list(cat), cat, registry, dict(equity=0.35))[
        "international"
    ] == pytest.approx(0)
