"""Reprice archived strategy fills with dated cash carry, holding decisions fixed."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from assetuniverse import DIVERSIFIED_ASSETS
from compare_portfolio_models import simulate
from pilot_release import contained, verify_snapshot
from portfolio_benchmarks import cash_accruals, load_cash_vintages
from strategy_integrity import file_hash, strict_json
from strategy_receipts import atomic_json
from strategy_report import load_training_report


def decompose(frame, cash_rates, recorded):
    prior_value = frame["equity"].shift(fill_value=1.)
    prior_cash = frame["cash"].shift(fill_value=1.)
    credit = prior_value * prior_cash * cash_rates
    total = frame["equity"].iloc[-1] - 1
    fees = frame["cost_as_initial_capital"].sum()
    prior_state = recorded["macro_quadrant"].shift(fill_value="INITIAL")
    quarantine = prior_state.eq("DATA_UNAVAILABLE")
    locked = recorded["cash_locked"].shift(fill_value=False) & ~quarantine
    return dict(total_return=float(total),cash_interest=float(credit.sum()),
                invested_pnl=float(total+fees-credit.sum()),trading_costs=float(fees),
                mean_opening_cash=float(prior_cash.mean()),
                cash_interest_after_macro_quarantine=float(credit[quarantine].sum()),
                cash_interest_after_cash_lock=float(credit[locked].sum()),
                cash_interest_other=float(credit[~(quarantine|locked)].sum()))


def run(root):
    root = Path(root).resolve()
    verify_snapshot(root)
    launch = strict_json(root/"launch.json")
    capture = contained(root,launch["capture"])
    training = contained(root,launch["training_report"])
    report = load_training_report(training)
    if report["capture_sha256"] != file_hash(capture):
        raise ValueError("Archived fills do not match cash research inputs")
    dates = report["evaluation"]
    prices = pd.read_csv(capture.parent/"prices.csv",index_col=0,parse_dates=True)
    symbols = list(DIVERSIFIED_ASSETS)
    window = prices.loc[dates["new_account_start"]:dates["end"],symbols]
    vintages = load_cash_vintages(strict_json(capture),strict_json(capture.parent/"macro-manifest.json"),capture.parent)
    if vintages is None:
        raise ValueError("Sealed DGS3MO vintages required")
    rates, evidence = cash_accruals(window.index,vintages)
    if len(rates) != len(window)-1:
        return dict(status="UNAVAILABLE_DATED_CASH_GAPS", cash_observations=evidence, execution_enabled=False)
    cash = pd.Series(rates).reindex(window.index[1:])
    zero = cash*0
    rates_per_asset = window.pct_change(fill_method=None).iloc[1:]
    summaries = {}
    for entry in report["strategies"]:
        name = entry["name"]
        archived = pd.read_csv(training.parent/f"{name}.csv",index_col="date",parse_dates=True)
        if not archived.index.equals(rates_per_asset.index):
            raise ValueError("Sealed strategy evaluation dates changed")
        trades = strict_json(training.parent/f"{name}-audit.json")["trades"]
        targets = {pd.Timestamp(trade["date"]):np.array([trade["weights"].get(s,0.) for s in symbols])
                   for trade in trades}
        values = rates_per_asset.copy()
        held = np.zeros(len(symbols),dtype=bool)
        for day in values.index:
            row = values.loc[day].to_numpy()
            if not np.isfinite(row[held]).all():
                raise ValueError("Missing sealed return for a held instrument")
            values.loc[day] = np.where(np.isfinite(row),row,0.)
            if day in targets:
                held = targets[day] > 0
        fee = dates["cost_bps"]/10000
        baseline = simulate(values,targets,cost_rate=fee,cash_returns=zero)
        if not np.allclose(baseline["equity"],archived["equity"],atol=1e-10,rtol=0.):
            raise ValueError(f"{name} cannot reproduce the sealed zero-yield NAV")
        dated = simulate(values,targets,cost_rate=fee,cash_returns=cash)
        summaries[name] = dict(zero_yield=decompose(baseline,zero,archived),
                               dated_cash=decompose(dated,cash,archived))
    return dict(status="FIXED_FILL_CASH_SENSITIVITY",execution_enabled=False,promotion_enabled=False,
                market_session=report["market_session"],cash_proxy="Prior-close DGS3MO, simple ACT/365",
                training_sha256=file_hash(training),cash_observations=evidence,
                cash_only_return=float((1+cash).prod()-1),strategies=summaries)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    atomic_json(args.output,run(args.snapshot),exclusive=True)
