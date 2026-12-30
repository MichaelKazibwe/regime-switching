"""Reconcile the archived weekly simulations and vary only cash and implementation cost."""

import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from completion_research import inputs
from portfolio_benchmarks import (
    cash_accruals,
    load_cash_vintages,
    cash_rate_sensitivities,
)
from strategy_integrity import strict_json, file_hash
from strategy_receipts import atomic_json
from weekly_portfolios import projections


def paths(origin, annual):
    # Fixed seven-day research intervals, not a future trading calendar.
    dates = pd.date_range(origin, periods=157, freq="7D")
    return cash_rate_sensitivities(
        dates,
        annual,
        {
            "zero": np.full(156, -annual),
            "flat": np.zeros(156),
            "minus_200bp": np.full(156, -0.02),
            "plus_200bp": np.full(156, 0.02),
        },
    )


def verify_control(calculated, sealed):
    if set(calculated) != set(sealed):
        raise ValueError("Projection horizon mismatch")
    for horizon, metrics in sealed.items():
        if metrics.keys() != calculated[horizon].keys() or any(
            not np.isclose(v, calculated[horizon][k], atol=1e-10, rtol=0)
            for k, v in metrics.items()
        ):
            raise ValueError("Historical zero-yield projection mismatch")


def review(bundle, weekly, output):
    if output.exists():
        raise ValueError("Preserve prior study")
    sealed, h, _, _ = inputs(bundle, weekly)
    path = Path(strict_json(bundle)["capture"])
    vintages = load_cash_vintages(
        strict_json(path), strict_json(path.parent / "macro-manifest.json"), path.parent
    )
    rates, quotes = cash_accruals(
        pd.date_range(h.index[-1], periods=2, freq="7D"), vintages
    )
    if len(rates) != 1:
        raise ValueError("No eligible cash observation")
    cases = paths(h.index[-1], quotes[0]["annual_yield"])
    results = {}
    for key, candidate in sealed["candidates"].items():
        rows = candidate["allocations"]
        w = {r["symbol"]: r["weight"] for r in rows if r["bucket"] != "cash"}
        if (
            len(set(r["symbol"] for r in rows)) != len(rows)
            or not set(w).issubset(h.columns)
            or min(r["weight"] for r in rows) < 0
            or not np.isclose(sum(r["weight"] for r in rows), 1, atol=1e-9, rtol=0)
        ):
            raise ValueError("Unreconciled allocation")
        weights = np.array([w.get(s, 0.0) for s in h])
        study = {}
        for fee in (15, 40):
            for name, carry in cases.items():
                samples = []
                stats = projections(
                    h,
                    weights,
                    seed=187,
                    fee=fee / 10000,
                    cash_weekly_returns=carry,
                    terminal_paths=samples,
                )
                if name == "zero":
                    zero = samples[0]
                    if fee == 15:
                        verify_control(stats, candidate["projections"])
                study[f"{name}_{fee}"] = dict(
                    quantiles=stats,
                    median_paired_52w_effect=float(np.median(samples[0] - zero)),
                )
        results[key] = study
    atomic_json(
        output,
        dict(
            research_id=sealed["research_id"],
            source=file_hash(__file__),
            seed=187,
            paths=1000,
            rate_observation=quotes[0],
            basis="USD simple ACT/365. Weekly intervals, fixed historical opening yield and parallel sensitivities. No future rates observed.",
            execution_enabled=False,
            promotion_enabled=False,
            results=results,
        ),
        exclusive=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "weekly", "output"):
        p.add_argument("--" + name, required=True, type=Path)
    review(**vars(p.parse_args()))
