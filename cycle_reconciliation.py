"""Reconstruct frozen Cycle statistics from the daily account path."""

import argparse
import csv
from datetime import date
import math
from pathlib import Path
from statistics import mean, stdev

from strategy_integrity import file_hash, strict_json
from strategy_receipts import atomic_json


def reconcile(directory):
    source = directory / "benchmark.json"
    path = directory / "held-out-test.csv"
    report = strict_json(source)
    if (report["execution_enabled"] is not False or report["promotion_enabled"] is not False
            or report["status"] != "RESEARCH_BENCHMARK"):
        raise ValueError("Frozen research evidence required")
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    if (len(rows) != report["reconciliation"]["sessions"] or len(rows) < 2
            or rows[0]["date"] != report["protocol"]["test_start"]
            or rows[-1]["date"] != report["market_session"]):
        raise ValueError("Frozen evaluation period mismatch")
    nav = peak = 1.
    worst = turnover = 0.
    returns = []
    previous = None
    for row in rows:
        day = date.fromisoformat(row["date"])
        if previous is not None and day <= previous:
            raise ValueError("Session order mismatch")
        previous = day
        rate, cash, traded, equity, drawdown = (
            float(row[key]) for key in ("return", "cash", "turnover", "equity", "drawdown")
        )
        if (not all(map(math.isfinite, (rate, cash, traded, equity, drawdown))) or rate <= -1
                or not -1e-10 <= cash <= 1 + 1e-10 or traded < 0):
            raise ValueError("Invalid daily account values")
        nav *= 1 + rate
        peak = max(peak, nav)
        decline = nav / peak - 1
        if abs(nav - equity) > 1e-10 or abs(decline - drawdown) > 1e-10:
            raise ValueError(f"Daily NAV or high-water mark mismatch on {day}")
        returns.append(rate)
        turnover += traded
        worst = min(worst, decline)
    cutoff = sorted(returns)[(len(rows) - 1) // 20]
    actual = dict(total_return=nav - 1, cagr=nav ** (252 / len(rows)) - 1,
                  annual_volatility=stdev(returns) * math.sqrt(252),
                  maximum_drawdown=worst, annual_turnover=turnover * 252 / len(rows),
                  daily_expected_shortfall95=-mean(value for value in returns if value <= cutoff))
    errors = {key: abs(value - report["test"][key]) for key, value in actual.items()}
    if max(errors.values()) > 1e-10:
        raise ValueError(f"Frozen statistics mismatch: {errors}")
    return dict(status="RECONCILED_DAILY_PATH", benchmark_id=report["benchmark_id"],
                source_sha256=file_hash(source), path_sha256=file_hash(path),
                sessions=len(rows), metrics=actual, absolute_errors=errors,
                execution_enabled=False, promotion_enabled=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    atomic_json(args.output, reconcile(args.directory), exclusive=True)
