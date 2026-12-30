"""Reallocate causal weekly sleeves, then net the underlying trades once. Shadow only."""

from pathlib import Path
import argparse
import numpy as np
import pandas as pd
from completion_research import inputs
from completion_utility import check_groups
from compare_portfolio_models import simulate
from global_asset_registry import load_registry
from investmentcatalog import catalogue
from model_diagnostics import paired
from strategy_integrity import strict_json, file_hash
from strategy_receipts import atomic_json
from weekly_portfolios import POLICIES, verify_risk_concentration, statistics

HORIZONS = ("short", "medium", "long")
GRID = (
    np.array(
        [
            (a, b, c, 10 - a - b - c)
            for a in range(11)
            for b in range(11 - a)
            for c in range(11 - a - b)
        ],
        float,
    )
    / 10
)


def select(excess, previous, targets, covariance, switch_rate):
    """Annualisation is unnecessary. All objective terms use one-week units."""
    if (
        excess.shape != (26, 3)
        or previous.shape != (4,)
        or targets.shape[0] != 3
        or not all(
            np.isfinite(v).all() for v in (excess, previous, targets, covariance)
        )
        or abs(previous.sum() - 1) > 1e-8
        or previous.min() < 0
        or targets.min() < 0
        or targets.sum(axis=1).max() > 1 + 1e-9
        or not 0 <= switch_rate <= 0.01
    ):
        raise ValueError("Invalid weekly sleeve decision")
    means = excess.mean(axis=0)
    cov = np.cov(excess, rowvar=False)
    m = GRID[:, :3]
    change = GRID - previous
    variance = np.maximum(0, (m @ cov * m).sum(axis=1))
    value = (
        m @ means
        - 6 * variance
        - 0.5 * np.sqrt(variance / len(excess))
        - 0.0001 * (change**2).sum(axis=1)
        - switch_rate * np.abs(change).sum(axis=1) / 2
    )
    for i in np.argsort(-value, kind="stable"):
        w = m[i] @ targets
        if w.max() > 0.2000001 or w.sum() > 1 - POLICIES["aggregate"]["cash"] + 1e-7:
            continue
        if 0 < w.max() < 0.0025:
            continue
        try:
            verify_risk_concentration(w, covariance)
        except ValueError:
            continue
        return GRID[i].copy(), w, float(value[i])
    raise ValueError("No feasible portfolio")


def run(bundle, weekly, replays, output):
    if output.exists():
        raise ValueError("Preserve previous experiment")
    sealed, h, rates, _ = inputs(bundle, weekly)
    design = strict_json(replays / "design.json")
    if (
        design["research_id"] != sealed["research_id"]
        or design["source"] != file_hash("completion_research.py")
        or design["replay"] != file_hash("portfolio_research.py")
    ):
        raise ValueError("Incompatible replay")
    returns = h.iloc[104:]
    cash = pd.Series(rates).reindex(returns.index)
    paths = {}
    menu = {}
    for name in (*HORIZONS, "aggregate"):
        arm = strict_json(replays / (name + "-control.json"))
        targets = {
            pd.Timestamp(t): np.array([w[s] for s in h])
            for t, w in arm["targets"].items()
        }
        if sorted(targets) != list(returns.index[1:]):
            raise ValueError("Mismatched fills")
        f = simulate(returns, targets, cost_rate=0.0015, cash_returns=cash)
        ref = sealed["candidates"][name]["mandate_benchmarks"]["rows"][0]["result"][
            "total_return"
        ]
        if abs(f.equity.iloc[-1] - 1 - ref) > 1e-10:
            raise ValueError("Unreconciled sleeve")
        paths[name] = f["return"] - cash
        menu[name] = targets
    xs = pd.DataFrame(paths)[list(HORIZONS)].values
    panel = returns.iloc[26:]
    decisions = {
        k: {} for k in ("adaptive", "without_switch_penalty", "equal", "legacy", "cash")
    }
    previous = {
        k: np.array([0.0, 0.0, 0.0, 1.0])
        for k in ("adaptive", "without_switch_penalty")
    }
    trace = []
    cat, registry = catalogue(), load_registry()
    breaches = []
    for i, t in enumerate(panel.index, 26):
        matrix = np.array([menu[k][t] for k in HORIZONS])
        hist = h.iloc[i : i + 104]
        if hist.index[-1] != returns.index[i - 1]:
            raise ValueError("Unexpected information cutoff")
        sample = hist.cov().values * 52
        cov = (
            0.7 * sample + 0.3 * np.diag(sample.diagonal()) + np.eye(len(sample)) * 1e-8
        )
        decisions["equal"][t] = matrix.mean(axis=0)
        decisions["legacy"][t] = menu["aggregate"][t]
        decisions["cash"][t] = np.zeros(len(h.columns))
        for key in previous:
            mix, w, value = select(
                xs[i - 26 : i],
                previous[key],
                matrix,
                cov,
                0.0015 if key == "adaptive" else 0,
            )
            decisions[key][t] = w
            trace.append(
                dict(
                    arm=key,
                    decision=str(hist.index[-1].date()),
                    fill=str(t.date()),
                    mix=mix.tolist(),
                    embedded_cash=float(1 - w.sum() - mix[-1]),
                    utility=value,
                )
            )
            previous[key] = mix
        for key, ts in decisions.items():
            w = ts[t]
            try:
                if (
                    w.min() < 0
                    or w.max() > 0.2000001
                    or w.sum() > 1 - POLICIES["aggregate"]["cash"] + 1e-7
                ):
                    raise ValueError("Capital limit")
                verify_risk_concentration(w, cov)
                check_groups(w, list(h), cat, registry, POLICIES["aggregate"])
            except ValueError as exc:
                breaches.append(dict(arm=key, fill=str(t.date()), reason=str(exc)))
    result = {}
    for bp in (15, 40):
        frames = {
            k: simulate(panel, v, cost_rate=bp / 10000, cash_returns=cash)
            for k, v in decisions.items()
        }
        for k, f in frames.items():
            net = f["return"].values
            result[k + "_" + str(bp)] = dict(
                **statistics(net),
                fee=float(f.cost_as_initial_capital.sum()),
                eligible_for_review=not any(b["arm"] == k for b in breaches),
                incremental_vs_equal=float(
                    f.equity.iloc[-1] - frames["equal"].equity.iloc[-1]
                ),
                paired_weekly=paired(
                    net, frames["equal"]["return"].values, block=4, family=4
                ),
                path=net.tolist(),
            )
    atomic_json(
        output,
        dict(
            research_id=sealed["research_id"],
            source=file_hash(__file__),
            status="REUSED_HISTORY_ONLY",
            order=[*HORIZONS, "separate_cash"],
            start=str(panel.index[0].date()),
            end=design["end"],
            trace=trace,
            results=result,
            breaches=breaches,
            execution_enabled=False,
            promotion_enabled=False,
        ),
        exclusive=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "weekly", "replays", "output"):
        p.add_argument("--" + name, required=True, type=Path)
    run(**vars(p.parse_args()))
