"""Committee policy hypotheses, separate from approved investment policies."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from global_policy_research import fraction, weights
from strategy_integrity import fingerprint, strict_json


PATH = Path(__file__).parent / "research/global_mandate_research_v1.json"
COLUMNS = set("global_equities government_bonds inflation_linked_bonds investment_grade_credit gold "
              "commodities managed_futures listed_property cash_bills".split())
POLICIES = {"private_growth", "firm_balanced", "public_long_reserve", "public_operating_treasury"}
MANDATES = {"private_investor": "private_growth", "investment_firm": "firm_balanced",
            "public_institution": None, "public_operating_treasury": "public_operating_treasury",
            "long_term_institutional_reserve": "public_long_reserve", "pension_intergenerational": None}


def load_research_policies(path=PATH):
    data = strict_json(path)
    if type(data["schema_version"]) is not int or data["schema_version"] != 1 or (
        data["status"], data["units"]
    ) != ("RESEARCH_ONLY", "decimal_fraction"):
        raise ValueError("Versioned, decimal-fraction research policies required")
    date.fromisoformat(data["as_of"])
    if set(data["policies"]) != POLICIES or data["mandates"] != MANDATES:
        raise ValueError("Distinct mandate profiles and policy columns required")
    for row in data["policies"].values():
        weights(row, keys=COLUMNS)
    treasury = data["policies"]["public_operating_treasury"]
    if any(fraction(value) for key, value in treasury.items() if key not in {"government_bonds", "cash_bills"}):
        raise ValueError("Operating treasury may only use government securities and cash")
    equity = fraction(data["policies"]["private_growth"]["global_equities"])
    if equity != Decimal(".65"):
        raise ValueError("Version 1 flagship requires 65% of total capital in equities")
    weights(data["growth_equity_regions"], total=equity, keys={
        "united_states", "europe_including_uk", "japan", "emerging_asia", "latin_america", "other_developed",
    })
    horizons = data["private_multi_goal"]
    weights({key: row["target"] for key, row in horizons.items()},
            keys={"short_liquidity", "medium_stability", "long_growth", "tactical"})
    for row in horizons.values():
        if set(row) != {"min", "target", "max"} or not (
            fraction(row["min"]) <= fraction(row["target"]) <= fraction(row["max"])
        ):
            raise ValueError("Each private multi-goal target must be inside its band")
    weights(data["return_ensemble"], keys={"historical", "fundamental", "black_litterman", "macro", "momentum"})
    weights(data["management_sleeves"], keys={"core", "factors", "tactical", "opportunistic"})
    if set(data["reporting_currencies"]) != {"USD", "EUR", "GBP", "UGX"} or len(data["reporting_currencies"]) != 4:
        raise ValueError("Expected distinct reporting currencies")
    return {
        **data, "configuration_id": fingerprint(data),
        "flagship_status": "BLOCKED_REVIEWED_HOLDINGS_AND_MANDATE",
        "funding_rule": "Ring-fence dated liabilities and emergency reserves before sizing discretionary sleeves.",
        "execution_enabled": False, "promotion_enabled": False,
    }


def bounded_policy(config, policy, multi_goal, editor):
    """Project the strategic mix onto integer basis-point limits, or check a manual mix."""
    if policy is None or not isinstance(editor, dict) or set(editor) != {"method", "rows"}:
        raise ValueError("A supported policy and allocation instructions are required")
    method, rows = editor["method"], editor["rows"]
    if method not in ("manual", "closest_policy") or not isinstance(rows, dict):
        raise ValueError("Choose manual weights or closest policy")
    base = config["private_multi_goal"] if multi_goal else config["policies"][policy]
    if set(rows) != set(base):
        raise ValueError("Complete allocation rows required")
    targets, bounds = {}, {}
    for key, row in rows.items():
        required = {"min", "max", "weight"} if method == "manual" else {"min", "max"}
        if not isinstance(row, dict) or set(row) != required or any(
                type(x) is not int or not 0 <= x <= 10000 for x in row.values()):
            raise ValueError("Use integer basis points between zero and 10000")
        strategic = base[key]["target"] if multi_goal else base[key]
        target = fraction(strategic) * 10000
        if target != int(target):
            raise ValueError("Strategic weight requires finer precision")
        targets[key] = int(target)
        lo, hi = row["min"], row["max"]
        lower = fraction(base[key]["min"]) * 10000 if multi_goal else 0
        upper = fraction(base[key]["max"]) * 10000 if multi_goal else (10000 if target else 0)
        if not lower <= lo <= hi <= upper:
            raise ValueError(f"{key} limits conflict with mandate eligibility or horizon bands")
        bounds[key] = (lo, hi)
    if sum(a for a, _ in bounds.values()) > 10000 or sum(b for _, b in bounds.values()) < 10000:
        raise ValueError("No feasible allocation under these limits")
    if method == "manual":
        selected = {k: row["weight"] for k, row in rows.items()}
    else:
        # The nearest box-constrained mix is a common shift of the targets
        # clipped at the bounds. Search the integer grid, then break ties by key.
        left, right = -10000, 10000
        while left < right:
            shift = (left + right + 1) // 2
            total = sum(min(hi, max(lo, targets[k] + shift)) for k, (lo, hi) in bounds.items())
            if total <= 10000:
                left = shift
            else:
                right = shift - 1
        selected = {k: min(hi, max(lo, targets[k] + left)) for k, (lo, hi) in bounds.items()}
        eligible = sorted(k for k, (lo, hi) in bounds.items() if lo <= targets[k] + left < hi)
        for k in eligible[:10000 - sum(selected.values())]:
            selected[k] += 1
    if sum(selected.values()) != 10000 or any(not lo <= selected[k] <= hi for k, (lo, hi) in bounds.items()):
        raise ValueError("Weights must total 100% and respect every limit")
    return {k: str(Decimal(selected[k]) / 10000) for k in base}


def funded_research_plan(mandate, *, as_of, cash_accounts, obligations, quotes=(),
                         settlement_buffer_days=0, multi_goal=False, editor=None):
    """Allocate only surplus in each currency, without crossing account currencies."""
    from portfolio_mandate_checks import priced_funding_ledger

    config = load_research_policies()
    if mandate not in MANDATES or type(multi_goal) is not bool:
        raise ValueError("Explicit supported mandate and allocation mode required")
    if multi_goal and mandate != "private_investor":
        raise ValueError("Multi-goal bands are restricted to private investors")
    ledger = priced_funding_ledger(
        as_of=as_of, cash_accounts=cash_accounts, obligations=obligations,
        quotes=quotes, settlement_buffer_days=settlement_buffer_days, optimize_quotes=True,
    )
    policy = MANDATES[mandate]
    result = dict(mandate=mandate, configuration_id=config["configuration_id"],
                  policy="private_multi_goal" if multi_goal else policy, funding=ledger,
                  execution_enabled=False, promotion_enabled=False, allocations={})
    if editor is not None:
        result["research_weights"] = bounded_policy(config, policy, multi_goal, editor)
        result["allocation_method"] = editor["method"]
    if ledger["status"] != "FUNDED_RESEARCH_ONLY":
        return {**result, "status": "FUNDING_BLOCKED"}
    if policy is None:
        return {**result, "status": "MANDATE_POLICY_REQUIRED"}
    targets = ({key: row["target"] for key, row in config["private_multi_goal"].items()}
               if multi_goal else config["policies"][policy])
    targets = result.get("research_weights", targets)
    for code, account in ledger["accounts"].items():
        surplus = Decimal(str(account["discretionary_cash"]))
        amounts = {name: surplus * fraction(target) for name, target in targets.items()}
        if sum(amounts.values()) != surplus:
            raise ValueError("Surplus allocation reconciliation failed")
        result["allocations"][code] = {key: str(value) for key, value in amounts.items()}
    return {**result, "status": "ILLUSTRATIVE_SURPLUS_ONLY"}


if __name__ == "__main__":
    import argparse

    from strategy_receipts import atomic_json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    atomic_json(args.output, funded_research_plan(**strict_json(args.inputs)), exclusive=True)
