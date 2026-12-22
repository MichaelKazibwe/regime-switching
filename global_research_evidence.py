"""Reconcile supplied Cycle evidence and diagnose sealed macro quarantine decisions."""

import argparse
from collections import Counter
import math
from pathlib import Path

import numpy as np
import pandas as pd

from compare_portfolio_models import simulate
from growth_resilience import metrics
from portfolio_contract import extended_prices
from strategy_integrity import file_hash, strict_json
from strategy_receipts import atomic_json
from strategy_report import load_training_report


CYCLE_FIELDS = ("benchmark_id", "market_session", "test", "doubled_cost_test", "references",
                "conditional_blocks", "observed_training_transitions", "transition_matrix")


def compare_cycle(reference, reproduction):
    for report in (reference, reproduction):
        if (report.get("status") != "RESEARCH_BENCHMARK" or report.get("execution_enabled") is not False
                or report.get("promotion_enabled") is not False):
            raise ValueError("Research-only benchmark evidence required")
    checks = {key: reference[key] == reproduction[key] for key in CYCLE_FIELDS}
    return {"status": "MATCHED" if all(checks.values()) else "MISMATCH", "matches": checks,
            "test": reproduction["test"], "doubled_cost_test": reproduction["doubled_cost_test"],
            "references": reproduction["references"], "market_session": reproduction["market_session"],
            "observed_training_transitions": reproduction["observed_training_transitions"],
            "conditional_blocks": reproduction["conditional_blocks"]}


def bills_balanced_control(cycle, bundle_path):
    """Scale a 60/40 risky basket against bills using only prior-close data."""
    protocol = cycle["protocol"]
    if file_hash(bundle_path) != protocol["bundle_sha256"]:
        raise ValueError("Cycle comparison bundle mismatch")
    bundle = strict_json(bundle_path)
    if bundle["market_session"] != cycle["market_session"]:
        raise ValueError("Cycle comparison market session mismatch")
    prices = extended_prices(bundle["capture"], bundle["benchmark_extension"])
    returns = prices[["SPY", "IEF", "SGOV"]].pct_change(fill_method=None)
    window = returns.loc[protocol["test_start"]:cycle["market_session"]]
    target_vol = cycle["selected"]["validation"]["annual_volatility"]
    if not math.isfinite(target_vol) or target_vol <= 0 or len(window) != cycle["reconciliation"]["sessions"]:
        raise ValueError("Frozen validation volatility and matched test window required")
    if not np.isfinite(window.to_numpy()).all():
        return {"status": "UNAVAILABLE_MATCHED_PRICE_COVERAGE"}
    targets = {}
    for day in window.index[::21]:
        past = returns.loc[returns.index < day].tail(63)
        if len(past) != 63 or not np.isfinite(past.to_numpy()).all():
            return {"status": "UNAVAILABLE_PRIOR_WINDOW"}
        vol = float((past["SPY"] * .60 + past["IEF"] * .40).std(ddof=1) * np.sqrt(252))
        if vol <= 0:
            return {"status": "UNAVAILABLE_ZERO_REFERENCE_VARIANCE"}
        share = min(1., target_vol / vol)
        targets[day] = np.array([.60 * share, .40 * share, 1. - share])
    results = {}
    cash = pd.Series(0., index=window.index)
    for bps in (15, 30, 40):
        frame = simulate(window, targets, cost_rate=bps / 10_000, cash_returns=cash)
        results[str(bps)] = {
            **metrics(frame.equity.to_numpy(), frame["return"].to_numpy(), frame.turnover.to_numpy()),
            "trading_costs": float(frame["cost_as_initial_capital"].sum()),
        }
    return {"status": "HISTORICAL_CHALLENGER", "sizing_volatility_from_frozen_validation": target_vol,
            "start": str(window.index[0].date()), "end": str(window.index[-1].date()),
            "method": "Prior-63-session 60/40 volatility, next close fills, 21-session rebalancing, "
                      "residual exposure in SGOV, zero idle cash yield; realized total risk can differ.",
            "cost_sensitivity_bps": results}


def macro_quarantine(training_path):
    report = load_training_report(training_path)
    return _macro_quarantine(report, training_path.parent)


def _macro_quarantine(report, root):
    features = strict_json(root / "features.json")
    by_date = {row["date"]: row for row in features}
    if len(features) != len(by_date) or list(by_date) != sorted(by_date):
        raise ValueError("Training decision dates must be unique and ordered")
    unavailable = Counter(row.get("macro_unavailable_reason", "UNSPECIFIED") for row in features
                          if row["macro_valid"] is False)
    if sum(unavailable.values()) != report["macro_quarantined_sessions"]:
        raise ValueError("Training-period quarantine counts do not reconcile")
    names = [entry["name"] for entry in report["strategies"]]
    result = {}
    decision_window = None
    for name in names:
        frame = pd.read_csv(root / f"{name}.csv", dtype={"date": str})
        days = [report["evaluation"]["new_account_start"], *frame["date"]]
        decisions = [by_date[day] for day in days[:-1]]
        flags = [row["macro_valid"] is False for row in decisions]
        actual = frame["macro_quadrant"].eq("DATA_UNAVAILABLE")
        if (flags != actual.tolist() or sum(flags) != report["evaluation_quarantined_sessions"]
                or (decision_window is not None and decision_window != days)):
            raise ValueError("Decision-date quarantine labels do not reconcile")
        decision_window = days
        opening_nav = frame["equity"].shift(fill_value=1)
        fees = frame["cost_as_initial_capital"]
        gross = opening_nav * frame["gross_return"]
        net = float(frame["equity"].iloc[-1] - 1)
        if not math.isclose(float(gross.sum() - fees.sum()), net, abs_tol=1e-10):
            raise ValueError("Strategy P&L and fees do not reconcile")
        result[name] = {
            "net_return": net,
            "gross_pnl_on_quarantine_labelled_sessions": float(gross[actual].sum()),
            "gross_pnl_on_other_sessions": float(gross[~actual].sum()),
            "fees_on_quarantine_labelled_sessions": float(fees[actual].sum()),
            "fees_on_other_sessions": float(fees[~actual].sum()),
        }
    reasons = Counter(row.get("macro_unavailable_reason", "UNSPECIFIED")
                      for row in decisions if row["macro_valid"] is False)
    return {
        "market_session": report["market_session"], "run_id": report["run_id"],
        "source_match": report["current_numerical_source_match"], "evaluation_sessions": len(decisions),
        "evaluation_quarantines": sum(reasons.values()), "evaluation_reasons": dict(reasons),
        "all_feature_reasons": dict(unavailable), "strategies": result,
        "forecast": report["classifier"]["latest_forecast"],
        "frozen_gate": report["classifier"]["frozen_gate"],
        "qualification": "Macro-invalid features are excluded by the existing forecast filter. "
                         "The simulator reduces requested risky exposure and retains next-close execution. "
                         "Grouped realised P&L is descriptive and cannot identify the counterfactual cost of quarantine.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("reproduction", type=Path)
    parser.add_argument("training_report", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cycle-bundle", type=Path)
    args = parser.parse_args()
    reproduction = strict_json(args.reproduction)
    evidence = {
        "execution_enabled": False, "promotion_enabled": False,
        "input_sha256": {label: file_hash(path) for label, path in vars(args).items()
                         if label != "output" and path is not None},
        "cycle": compare_cycle(strict_json(args.reference), reproduction),
        "macro_quarantine": macro_quarantine(args.training_report),
    }
    if args.cycle_bundle:
        evidence["cycle"]["bills_balanced_control"] = bills_balanced_control(reproduction, args.cycle_bundle)
    atomic_json(args.output, evidence, exclusive=True)
    if evidence["cycle"]["status"] != "MATCHED":
        raise SystemExit(1)
