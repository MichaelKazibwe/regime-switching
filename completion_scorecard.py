"""Generate read-only historical comparisons from a sealed weekly reporting snapshot."""

import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median


def score(arm, history, benchmarks):
    rows = history["rows"]
    dates = [r["date"] for r in rows]
    if (
        len(set(dates)) != 52
        or dates != sorted(set(dates))
        or sorted(history["targets"]) != dates[1:]
    ):
        raise ValueError("Unmatched decision dates")
    m = history["metrics"].copy()
    total = math.prod(1 + r["return_value"] for r in rows) - 1
    amounts = {
        key: history[key]
        for key in ("invested_pnl", "cash_interest", "trading_costs", "modeled_tax")
    }
    for check in [
        m["total_return"],
        amounts["invested_pnl"]
        + amounts["cash_interest"]
        - amounts["trading_costs"]
        - amounts["modeled_tax"],
        history["same_decisions_fee_grid"]["15"]["total_return"],
    ]:
        if not math.isclose(check, total, abs_tol=1e-10, rel_tol=0):
            raise ValueError("Unreconciled net wealth")
    if (
        len(benchmarks) < 3
        or [b["label"] for b in benchmarks[:2]] != ["Candidate", "USD cash proxy"]
        or any(
            b["status"] != "HISTORICAL_DIAGNOSTIC" or b["result"]["weeks"] != 52
            for b in benchmarks[:3]
        )
    ):
        raise ValueError("Missing matched control")
    for key, b in zip(("excess_benchmark", "excess_cash"), benchmarks):
        if not math.isclose(
            total - b["result"]["total_return"], m[key], abs_tol=1e-10, rel_tol=0
        ):
            raise ValueError("Mismatched spread")
    m["excess_control"] = m.pop("excess_benchmark")
    sizes = []
    for date in dates[1:]:
        w = list(history["targets"][date].values())
        if (
            not w
            or any(not math.isfinite(x) or x < -1e-9 for x in w)
            or sum(w) > 1 + 1e-9
        ):
            raise ValueError("Invalid capital")
        sizes.append(sum(w))
    reference = benchmarks[2]
    return dict(
        arm=arm,
        through=dates[-1],
        status="SHADOW_REUSED_HISTORY",
        **m,
        **amounts,
        mandate=reference["label"],
        excess_mandate=total - reference["result"]["total_return"],
        dollars_traded_per_initial_dollar=history["turnover"],
        last_target_cash=1 - sizes[-1],
        median_target_cash=1 - median(sizes),
        **{
            "net_bps_" + k: v["total_return"]
            for k, v in history["same_decisions_fee_grid"].items()
        },
    )


def generate(baseline, replays, out):
    weekly = json.loads(baseline.read_text())["weekly_report"]
    design = json.loads((replays / "design.json").read_text())
    if (
        weekly["research_id"] != design["research_id"]
        or design["execution_enabled"]
        or design["promotion_enabled"]
    ):
        raise ValueError("Incompatible study")
    results = []
    for h in ("short", "medium", "long", "aggregate"):
        for a in (
            ["control"]
            if h == "aggregate"
            else ["control", "cash_aware", "unshrunk_cash_aware"]
        ):
            arm = h + "-" + a
            history = json.loads((replays / (arm + ".json")).read_text())
            results.append(
                score(
                    arm, history, weekly["candidates"][h]["mandate_benchmarks"]["rows"]
                )
            )
    if {r["through"] for r in results} != {design["end"]}:
        raise ValueError("Cutoff mismatch")
    payload = json.dumps(
        dict(design=design, results=results), allow_nan=False, indent=2
    )
    out.mkdir(parents=True, exist_ok=False)
    (out / "BASELINE_VS_FINAL_SCORECARD.json").write_text(payload)
    with (out / "BASELINE_VS_FINAL_SCORECARD.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0])
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "replays", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    generate(**vars(parser.parse_args()))
