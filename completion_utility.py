"""One-week utility ablations over the independently checked diagnostic menu."""

import argparse
from pathlib import Path
import numpy as np
from compare_portfolio_models import rebalance_fee
from completion_research import inputs
from weekly_portfolios import allocate, POLICIES, verify_risk_concentration
from investmentcatalog import catalogue
from global_asset_registry import load_registry
from strategy_integrity import strict_json, file_hash
from strategy_receipts import atomic_json

ARMS = {
    "return_only": (),
    "variance": ("variance",),
    "cost": ("variance", "fee"),
    "tail": ("variance", "tail"),
    "anchored": ("deviation", "fee"),
    "complete": ("variance", "fee", "tail", "deviation", "concentration"),
}


def evaluate(menu):
    if not menu or any(not np.isfinite(list(row.values())).all() for row in menu):
        raise ValueError("Finite weekly utilities required")
    winners = {}
    for name, terms in ARMS.items():
        scores = [row["reward"] - sum(row[k] for k in terms) for row in menu]
        idx = int(np.argmax(scores))
        winners[name] = dict(
            index=idx,
            utility=scores[idx],
            binding_menu_ties=sum(abs(s - scores[idx]) < 1e-12 for s in scores),
        )
    efficient = [
        i
        for i, r in enumerate(menu)
        if not any(
            q["variance"] <= r["variance"]
            and q["net"] >= r["net"]
            and (q["variance"] < r["variance"] or q["net"] > r["net"])
            for q in menu
        )
    ]
    return dict(menu=menu, winners=winners, efficient=efficient)


def check_groups(w, symbols, cat, registry, policy):
    def total(predicate):
        return sum(x for x, s in zip(w, symbols, strict=True) if predicate(s))

    equity = total(lambda s: cat[s].bucket == "equity")
    residuals = {}
    for bucket, cap in dict(
        equity=policy["equity"],
        credit=0.15,
        real_assets=0.25,
        alternative=0.15,
        government=0.8,
    ).items():
        residuals[bucket] = cap - total(lambda s, b=bucket: cat[s].bucket == b)
    core = {s for s in symbols if cat[s].bucket == "equity" and not cat[s].satellite}
    foreign = {
        s
        for s in symbols
        if cat[s].bucket == "equity"
        and registry.instruments[s].region not in ("us", "unknown")
    }
    residuals["satellite"] = (0.25 if core else policy["equity"]) - total(
        lambda s: cat[s].satellite
    )
    residuals["financials"] = 0.15 - total(
        lambda s: any(
            k in registry.instruments[s].sector.lower()
            for k in ("financial", "insurance", "bank")
        )
    )
    if core:
        residuals["core"] = total(core.__contains__) - 0.5 * equity
    if foreign:
        residuals["international"] = total(foreign.__contains__) - 0.2 * equity
    if min(residuals.values()) < -1e-7:
        raise ValueError("Group mandate breach")
    return residuals


def study(bundle, weekly, replays, diagnostics, output):
    if output.exists():
        raise ValueError("Preserve previous studies")
    sealed, h, _, _ = inputs(bundle, weekly)
    design = strict_json(replays / "design.json")
    diag = strict_json(diagnostics)
    if design["research_id"] != sealed["research_id"] or diag[
        "source_sha256"
    ] != file_hash("completion_diagnostics.py"):
        raise ValueError("Evidence mismatch")
    cat, registry = catalogue(), load_registry()
    rate = diag["decision_cash_rate"]
    rf = rate * 7 / 365
    out = {}
    eq = np.array([catalogue()[s].bucket == "equity" for s in h])
    for key in ("short", "medium", "long"):
        policy = POLICIES[key]
        targets = strict_json(replays / f"{key}-control.json")["targets"][design["end"]]
        current = np.array([targets[s] for s in h])
        fits = {
            name: allocate(h, policy, return_estimator=name)
            for name in ("incumbent", "uncertainty_shrink")
        }
        anchor, cov, mu = fits["uncertainty_shrink"]
        rows = []
        for r in diag["model_sensitivity"][key]["restricted_menu"]:
            w = fits[r["ray"]][0] * r["scale"]
            if (
                np.min(w) < -1e-9
                or np.max(w) > 0.2000001
                or w[eq].sum() > policy["equity"] + 1e-7
                or 1 - w.sum() < policy["cash"] - 1e-7
                or abs(1 - w.sum() - r["cash"]) > 1e-8
            ):
                raise ValueError("Infeasible candidate")
            verify_risk_concentration(w, cov)
            slack = check_groups(w, list(h), cat, registry, policy)
            reward = float(w @ (mu / 52 - rf))
            fee = rebalance_fee(current, w, 0.0015)
            losses = -(h.tail(104).values - rf) @ w
            # Fractional order statistic for exactly 5% probability mass.
            n = len(losses) * 0.05
            a = np.sort(losses)[::-1]
            es = max(0.0, float((a[: int(n)].sum() + a[int(n)] * (n - int(n))) / n))
            rows.append(
                dict(
                    **{"slack_" + k: float(v) for k, v in slack.items()},
                    cash=float(1 - w.sum()),
                    equity=float(w[eq].sum()),
                    reward=reward,
                    fee=fee,
                    net=reward - fee,
                    variance=float(policy["aversion"] * (w @ cov @ w) / 52),
                    volatility=float((w @ cov @ w / 52) ** 0.5),
                    tail=0.1 * es,
                    deviation=float(0.001 * ((w - anchor) @ (w - anchor))),
                    concentration=float(0.01 / 52 * (w @ w)),
                )
            )
        out[key] = evaluate(rows)
    atomic_json(
        output,
        dict(
            research_id=design["research_id"],
            source=file_hash(__file__),
            diagnostics=file_hash(diagnostics),
            execution_enabled=False,
            promotion_enabled=False,
            units="weekly decimal excess, linear fee approximation",
            anchor="static uncertainty-shrunk fit, research proxy only",
            results=out,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "weekly", "replays", "diagnostics", "output"):
        p.add_argument("--" + name, required=True, type=Path)
    study(**vars(p.parse_args()))
