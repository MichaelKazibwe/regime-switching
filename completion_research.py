"""Reconcile sealed weekly evidence and compare frozen shadow decisions. No execution."""

from pathlib import Path
import argparse

import numpy as np
import pandas as pd

from compare_portfolio_models import simulate
from portfolio_benchmarks import cash_accruals, load_cash_vintages
from portfolio_contract import extended_prices
from portfolio_research import replay
from strategy_integrity import strict_json, file_hash
from strategy_receipts import atomic_json
from weekly_portfolios import POLICIES, observations, verify, statistics


def inputs(bundle, weekly):
    sealed = verify(weekly)
    provenance = sealed["input_evidence"]
    source = strict_json(bundle)
    for path, key in [
        (bundle, "bundle_sha256"),
        (source["capture"], "capture_sha256"),
        (source["training_report"], "training_sha256"),
    ]:
        if file_hash(path) != provenance[key]:
            raise ValueError("Weekly inputs do not match this bundle")
    folder = Path(source["capture"]).parent
    capture = strict_json(source["capture"])
    manifest = folder / "macro-manifest.json"
    if file_hash(manifest) != capture["files"][manifest.name]:
        raise ValueError("Invalid cash source")
    vintages = load_cash_vintages(capture, strict_json(manifest), folder)
    if vintages is None:
        raise ValueError("No verified USD rates")
    panel = extended_prices(source["capture"], source["benchmark_extension"])
    history, _ = observations(panel, sealed["market_session"])
    rates, records = cash_accruals(history.index[103:], vintages)
    if len(rates) != 52 or records != sealed["benchmark_cash_observations"]:
        raise ValueError("Cash observation coverage or timing mismatch")
    return (
        sealed,
        history,
        rates,
        {pd.Timestamp(x["origin"]): x["annual_yield"] for x in records},
    )


def performance(returns, cash, benchmark, years):
    values = np.asarray(returns, float)
    rf, control = np.asarray(cash, float), np.asarray(benchmark, float)
    if (
        values.ndim != 1
        or len(values) < 2
        or values.shape != rf.shape
        or values.shape != control.shape
        or not np.isfinite(years)
        or years <= 0
        or not np.isfinite([values, rf, control]).all()
        or np.min([values, rf, control]) <= -1
    ):
        raise ValueError(
            "Aligned finite non-bankrupt weekly returns and elapsed years required"
        )
    total, base, ref = np.prod(1 + np.array([values, rf, control]), axis=1) - 1
    excess = values - rf
    relative = values - control

    def ratio(a, b):
        return float(a / b) if b > 1e-12 else None

    cagr = float((1 + total) ** (1 / years) - 1)
    result = statistics(values)
    result.update(
        cagr=cagr,
        annual_arithmetic=float(values.mean() * 52),
        excess_cash=float(total - base),
        excess_benchmark=float(total - ref),
        sharpe=ratio(excess.mean() * np.sqrt(52), excess.std(ddof=1)),
        sortino=ratio(
            excess.mean() * np.sqrt(52), np.sqrt(np.mean(np.minimum(excess, 0) ** 2))
        ),
        information_ratio=ratio(relative.mean() * np.sqrt(52), relative.std(ddof=1)),
        tracking_error=float(relative.std(ddof=1) * np.sqrt(52)),
        calmar=ratio(cagr, abs(result["max_drawdown"])),
    )
    return result


def run(bundle, weekly, out):
    sealed, h, rates, quotes = inputs(bundle, weekly)
    out.mkdir(parents=True, exist_ok=False)
    dates = h.index[104:]
    years = (dates[-1] - h.index[103]).days / 365.25
    cash = pd.Series(rates).reindex(dates)
    design = dict(
        source=file_hash(__file__),
        replay=file_hash("portfolio_research.py"),
        inputs=sealed["input_evidence"],
        research_id=sealed["research_id"],
        currency="USD",
        start=str(h.index[103].date()),
        end=sealed["market_session"],
        cash="DGS3MO simple ACT/365",
        fee_bps=[5, 15, 25, 40, 75, 100],
        promotion_enabled=False,
        execution_enabled=False,
        status="REUSED_HISTORY_RESEARCH_ONLY",
    )
    atomic_json(out / "design.json", design)
    for name, policy in POLICIES.items():
        rows = sealed["candidates"][name]["mandate_benchmarks"]["rows"]
        if (
            rows[0]["label"] != "Candidate"
            or rows[0]["status"] != "HISTORICAL_DIAGNOSTIC"
        ):
            raise ValueError("No comparable candidate")
        control = None
        for arm in (
            ["control"]
            if name == "aggregate"
            else ["control", "cash_aware", "unshrunk_cash_aware"]
        ):
            targets = {}
            result = replay(
                h,
                policy,
                estimator="incumbent"
                if arm.startswith("unshrunk")
                else "uncertainty_shrink",
                dated_cash=rates,
                targets=targets,
                opportunity=None if arm == "control" else quotes,
            )
            values = np.array([r["return_value"] for r in result["rows"]])
            if control is None:
                control = values
                result["sealed_difference"] = (
                    result["metrics"]["total_return"]
                    - rows[0]["result"]["total_return"]
                )
            result["metrics"] = performance(values, cash, control, years)
            costs = {}
            for bp in design["fee_bps"]:
                frame = simulate(
                    h.iloc[104:], targets, cost_rate=bp / 10000, cash_returns=cash
                )
                if bp == 15 and not np.allclose(
                    frame["return"], values, rtol=0, atol=1e-10
                ):
                    raise ValueError("Independent fee and return replay mismatch")
                costs[str(bp)] = dict(
                    total_return=float(frame.equity.iloc[-1] - 1),
                    fee=float(frame.cost_as_initial_capital.sum()),
                )
            result["same_decisions_fee_grid"] = costs
            result["targets"] = {
                str(k.date()): dict(zip(h.columns, map(float, v)))
                for k, v in targets.items()
            }
            atomic_json(out / f"{name}-{arm}.json", result)
            print(
                name,
                arm,
                result["metrics"]["total_return"],
                result.get("sealed_difference"),
                flush=True,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ["bundle", "weekly", "out"]:
        parser.add_argument("--" + key, type=Path, required=True)
    run(**vars(parser.parse_args()))
