"""Research-only diagnostics on reconciled weekly decisions, with no investor writes."""

from pathlib import Path
import argparse

import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf, OAS

from completion_research import inputs
from investmentcatalog import catalogue
from strategy_integrity import strict_json, file_hash
from strategy_receipts import atomic_json
from weekly_portfolios import POLICIES, allocate, verify_risk_concentration


def shrink(sample, prior, delta, *, uncertainty=0.0, kappa=0.0):
    sample, prior = np.asarray(sample, float), np.asarray(prior, float)
    if sample.ndim != 1 or not sample.size or prior.shape != sample.shape:
        raise ValueError("Aligned annual return assumptions required")
    intensity = np.broadcast_to(np.asarray(delta, float), sample.shape)
    error = np.broadcast_to(np.asarray(uncertainty, float), sample.shape)
    if (
        not np.isfinite([sample, prior, intensity, error]).all()
        or np.any((intensity < 0) | (intensity > 1))
        or np.any(error < 0)
        or not np.isfinite(kappa)
        or kappa < 0
    ):
        raise ValueError("Invalid uncertainty or shrinkage")
    return sample * (1 - intensity) + prior * intensity - kappa * error


def risk_forecasts(history):
    """Test one-week variance forecasts on the same equal-weight research basket."""
    if (
        len(history) < 106
        or history.shape[1] < 2
        or not np.isfinite(history.values).all()
        or not history.index.is_unique
        or not history.index.is_monotonic_increasing
    ):
        raise ValueError("Complete aligned history required")
    rows = {}
    for i in range(104, len(history)):
        x = history.iloc[i - 104 : i].to_numpy()
        sample = np.cov(x, rowvar=False)
        lower, upper = np.quantile(x, [0.025, 0.975], axis=0)
        matrices = {
            "sample": sample,
            "diagonal_30": 0.7 * sample + 0.3 * np.diag(sample.diagonal()),
            "ledoit_wolf": LedoitWolf().fit(x).covariance_,
            "oas": OAS().fit(x).covariance_,
            "ewma_26": np.cov(
                x, rowvar=False, aweights=0.5 ** (np.arange(103, -1, -1) / 26)
            ),
            "winsorized": np.cov(np.clip(x, lower, upper), rowvar=False),
        }
        realized = float((history.iloc[i].mean() - x.mean()) ** 2)
        for key, matrix in matrices.items():
            eig = np.linalg.eigvalsh(matrix)
            if eig[0] < -1e-12 or not np.allclose(
                matrix, matrix.T, atol=1e-12, rtol=0.0
            ):
                raise ValueError("Invalid covariance")
            forecast = float(matrix.mean())
            rows.setdefault(key, []).append(
                dict(
                    week=history.index[i].date().isoformat(),
                    variance=forecast,
                    realized=realized,
                    squared_error=(forecast - realized) ** 2,
                    min_eigenvalue=float(eig[0]),
                    condition=float(eig[-1] / eig[0]) if eig[0] > 1e-14 else None,
                )
            )
    return {
        k: dict(mse=float(np.mean([r["squared_error"] for r in v])), origins=v)
        for k, v in rows.items()
    }


def frontier(history, horizon, rate):
    """Restricted ray search through independently feasible allocations, no global optimality claim."""
    policy = POLICIES[horizon]
    h = history.tail(104)
    controls = {}
    for name in ("incumbent", "uncertainty_shrink"):
        w, cov, mu = allocate(history, policy, return_estimator=name)
        controls[name] = (w, mu)
    symbols = list(h)
    equity = np.array([catalogue()[s].bucket == "equity" for s in symbols])
    menu = []
    for name, (w, _) in controls.items():
        for scale in np.linspace(0, 1, 21):
            risky = scale * w
            if (
                risky.min() < -1e-9
                or risky.max() > 0.2000001
                or risky.sum() > 1 - policy["cash"] + 1e-7
                or risky[equity].sum() > policy["equity"] + 1e-7
            ):
                raise ValueError("Capital or mandate constraint failure")
            verify_risk_concentration(risky, cov)
            variance = float(risky @ cov @ risky)
            path = h.values @ risky
            wealth = np.r_[1.0, np.cumprod(1 + path)]
            menu.append(
                (
                    risky,
                    dict(
                        ray=name,
                        scale=float(scale),
                        cash=float(1 - risky.sum()),
                        equity=float(risky[equity].sum()),
                        volatility=variance**0.5,
                        variance=variance,
                        weekly_tail=max(0.0, -float(np.sort(path)[:5].mean())),
                        drawdown=float(
                            np.max(1 - wealth / np.maximum.accumulate(wealth))
                        ),
                        concentration=float(risky @ risky),
                    ),
                )
            )
    raw = controls["incumbent"][1]
    result = []
    for prior_name, prior in {
        "zero": np.zeros_like(raw),
        "cash": np.full_like(raw, rate),
        "robust_history": np.clip(h.median().values * 52, -0.08, 0.12),
    }.items():
        for delta in [0, 0.25, 0.5, 0.75, 1.0]:
            forecast = shrink(raw, prior, delta)
            for opportunity in [0.0, rate]:
                for aversion in [0.5, 1.0, 2.0]:
                    candidates = []
                    for risky, r in menu:
                        excess = float(risky @ (forecast - opportunity))
                        value = (
                            excess
                            - policy["aversion"] * aversion * r["variance"]
                            - 0.1 * r["weekly_tail"]
                            - 0.05 * r["drawdown"]
                            - 0.01 * r["concentration"]
                        )
                        candidates.append(
                            dict(**r, annual_excess=excess, legacy_utility=value)
                        )
                    best = max(candidates, key=lambda x: x["legacy_utility"])
                    result.append(
                        dict(
                            prior=prior_name,
                            delta=delta,
                            opportunity=opportunity,
                            aversion_multiple=aversion,
                            **best,
                        )
                    )
    return dict(restricted_menu=[r for _, r in menu], sensitivity=result)


def blocks(candidate, control, seed=20261230):
    pair = np.column_stack([candidate, control])
    if len(pair) != 52 or not np.isfinite(pair).all() or pair.min() <= -1:
        raise ValueError("Aligned 52-week net paths required")
    rng = np.random.default_rng(seed)
    results = {}
    for size in (4, 8, 13, 26):
        starts = rng.integers(
            0, len(pair), size=(1000, int(np.ceil(len(pair) / size)), 1)
        )
        ids = ((starts + np.arange(size)) % len(pair)).reshape(1000, -1)[:, :52]
        wealth = np.prod(1 + pair[ids], axis=1)
        d = wealth[:, 0] - wealth[:, 1]
        results[str(size)] = dict(
            p05=float(np.quantile(d, 0.05)),
            median=float(np.median(d)),
            p95=float(np.quantile(d, 0.95)),
            positive_share=float(np.mean(d > 0)),
            independent_blocks_at_most=52 // size,
            interpretation="Descriptive paired resampling only",
        )
    return results


def run(bundle, weekly, replays, output):
    if output.exists():
        raise ValueError("Preserve earlier diagnostics")
    data, h, rates, _ = inputs(bundle, weekly)
    design = strict_json(replays / "design.json")
    if (
        design["research_id"] != data["research_id"]
        or design["replay"] != file_hash("portfolio_research.py")
        or design["source"] != file_hash("completion_research.py")
    ):
        raise ValueError("Replay lineage mismatch")
    rate = data["investment_foundations"]["convergence"]["long"][
        "dated_cash_opportunity"
    ]
    if not rate.get("feasible"):
        raise ValueError("Missing dated rate diagnostic")
    from portfolio_benchmarks import cash_accruals, load_cash_vintages

    source = Path(strict_json(bundle)["capture"])
    vintages = load_cash_vintages(
        strict_json(source),
        strict_json(source.parent / "macro-manifest.json"),
        source.parent,
    )
    _, quotes = cash_accruals(
        pd.date_range(h.index[-1], periods=2, freq="7D"), vintages
    )
    rate = quotes[0]["annual_yield"]
    sensitivity = {}
    uncertainty = {}
    sleeves = {}
    for key in POLICIES:
        control = strict_json(replays / f"{key}-control.json")
        if abs(control["sealed_difference"]) > 1e-10:
            raise ValueError("Control mismatch")
        if key == "aggregate":
            continue
        sensitivity[key] = frontier(h, key, rate)
        sleeves[key] = [x["return_value"] for x in control["rows"]]
        for arm in ("cash_aware", "unshrunk_cash_aware"):
            rows = strict_json(replays / f"{key}-{arm}.json")["rows"]
            if [x["date"] for x in rows] != [x["date"] for x in control["rows"]]:
                raise ValueError("Unmatched return periods")
            uncertainty[key + "-" + arm] = blocks(
                [x["return_value"] for x in rows], sleeves[key]
            )
    frame = pd.DataFrame(sleeves, index=h.index[104:])
    atomic_json(
        output,
        dict(
            status="RESEARCH_ONLY",
            execution_enabled=False,
            promotion_enabled=False,
            source_sha256=file_hash(__file__),
            decision_cash_rate=rate,
            model_sensitivity=sensitivity,
            risk_forecasts=risk_forecasts(h),
            paired_intervals=uncertainty,
            sleeve_covariance_weekly=frame.cov().to_dict(),
            sleeve_correlation=frame.corr().to_dict(),
            sleeve_mean_excess_weekly=frame.sub(pd.Series(rates), axis=0)
            .mean()
            .to_dict(),
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("bundle", "weekly", "replays", "output"):
        p.add_argument("--" + arg, type=Path, required=True)
    run(**vars(p.parse_args()))
