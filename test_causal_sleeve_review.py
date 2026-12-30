import numpy as np
import pytest
from causal_sleeve_review import select, GRID


def test_sleeve_grid_and_feasibility():
    assert len(GRID) == 286 and np.allclose(GRID.sum(axis=1), 1)
    x = np.zeros((26, 3))
    old = np.array([0, 0, 0, 1.0])
    positions = np.array([[0.1] * 5, [0] * 5, [0.1, 0, 0, 0, 0]])
    cov = np.eye(5)
    x[:, 2] = 0.04
    mix, w, _ = select(x, old, positions, cov, 0.0015)
    assert w.sum() <= 0.98 and mix.sum() == pytest.approx(1)
    if w.sum():
        assert max(w * w / (w @ w)) <= 0.35001
    x[:] = -0.01
    mix, w, _ = select(x, old, positions, cov, 0.0015)
    assert np.allclose(mix, old) and w.sum() == 0
    with pytest.raises(ValueError):
        select(x[:-1], old, positions, cov, 0)


def test_lagged_sleeve_decision_does_not_consume_next_return():
    old = np.array([0.0, 0.0, 0.0, 1.0])
    positions = np.eye(3).repeat(4, axis=1) * 0.15
    xs = np.random.default_rng(42).normal(0.002, 0.003, (27, 3))

    def decide():
        return select(xs[:26], old, positions, np.eye(12), 0)[0]

    a = decide()
    xs[-1] = 10
    assert np.array_equal(a, decide())
    assert a[:3].sum() > 0
