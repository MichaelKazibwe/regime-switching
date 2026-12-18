"""Versioned institutional research policy layered over client mandate primitives."""

from dataclasses import dataclass
from datetime import date
import math
from pathlib import Path
import re

from clientmandate import finite
from strategy_integrity import fingerprint, strict_json

BUCKETS = ("equity", "nominal_bonds", "inflation_linked_bonds", "diversifiers", "cash_bills")
REQUIRED = {
    "mandate_id", "version", "investor_type", "base_currency", "liability_currencies",
    "horizon_years", "objective", "target_basis", "target_return", "liabilities",
    "minimum_liquidity", "funding_reserve", "risk_capacity", "risk_tolerance",
    "maximum_drawdown", "tail_loss_budget", "approved_asset_classes", "approved_instruments",
    "strategic_policy", "policy_bands", "concentration_limits", "factor_limits",
    "leverage_allowed", "shorting_allowed", "turnover_budget", "cost_budget",
    "rebalancing_rule", "tax_eligibility", "approval_provenance",
}


def currency_code(code):
    if not isinstance(code, str) or not re.fullmatch(r"[A-Z]{3}", code):
        raise ValueError("An uppercase three-letter currency is required")
    return code


def _identifier(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} is required")
    return value


def policy_weights(weights):
    if not isinstance(weights,dict) or set(weights) != set(BUCKETS):
        raise ValueError("All five strategic policy buckets must be explicit")
    parsed = {name:finite(weights[name],name,0.,1.) for name in BUCKETS}
    if not math.isclose(sum(parsed.values()), 1., rel_tol=0., abs_tol=1e-10):
        raise ValueError("Strategic policy weights must sum to one")
    return parsed


@dataclass(frozen=True)
class PolicyAssessment:
    status: str
    blockers: tuple[str, ...]
    policy_id: str | None = None

    def payload(self):
        return dict(status=self.status, blockers=list(self.blockers), policy_id=self.policy_id,
                    execution_enabled=False, promotion_enabled=False)


def assess_policy(record):
    """Review a versioned policy without creating or changing an approval."""
    if not isinstance(record,dict) or record.get("schema_version") != 1:
        raise ValueError("Investment policy schema version 1 required")
    extras = set(record)-REQUIRED-{"schema_version"}
    if extras:
        raise ValueError(f"Unknown investment policy fields: {sorted(extras)}")
    missing = tuple(sorted(k for k in REQUIRED if k not in record or record[k] is None))
    if missing:
        return PolicyAssessment("INCOMPLETE_MANDATE",missing)
    for field in ("mandate_id","version","investor_type","objective","rebalancing_rule"):
        _identifier(record[field],field)
    currency_code(record["base_currency"])
    currencies = record["liability_currencies"]
    if not isinstance(currencies,list) or len(set(map(currency_code,currencies))) != len(currencies):
        raise ValueError("Unique liability currencies are required")
    finite(record["horizon_years"],"horizon",0.01,100.)
    if record["target_basis"] not in ("nominal","real"):
        raise ValueError("Explicit nominal or real target required")
    finite(record["target_return"],"target return",-0.999)
    for key in ("risk_capacity","risk_tolerance","maximum_drawdown","tail_loss_budget","cost_budget"):
        finite(record[key],key,0.,1.)
    finite(record["turnover_budget"],"turnover budget")
    for key in ("minimum_liquidity","funding_reserve"):
        amount = record[key]
        if not isinstance(amount,dict) or amount.keys()-set(currencies)-{record["base_currency"]}:
            raise ValueError(f"{key} must be denominated by mandate currency")
        for code,value in amount.items():
            currency_code(code)
            finite(value,key)

    liabilities = record["liabilities"]
    if not isinstance(liabilities,list) or len(liabilities)>1000:
        raise ValueError("Bounded dated liability list required")
    for row in liabilities:
        if set(row)!={"due","currency","amount"} or row["currency"] not in currencies:
            raise ValueError("Liability must use a declared currency")
        date.fromisoformat(row["due"])
        finite(row["amount"],"liability amount",1e-12)

    weights = policy_weights(record["strategic_policy"])
    classes = record["approved_asset_classes"]
    instruments = record["approved_instruments"]
    if (not isinstance(classes,list) or len(set(classes))!=len(classes) or set(classes)-set(BUCKETS)
            or not isinstance(instruments,list) or len(set(instruments))!=len(instruments)):
        raise ValueError("Declared eligible asset classes and instruments required")
    for instrument in instruments:
        _identifier(instrument,"instrument")
    if any(w>0 and bucket not in classes for bucket,w in weights.items()):
        raise ValueError("Strategic weights use an ineligible asset class")

    bands = record["policy_bands"]
    if not isinstance(bands,dict) or set(bands)!=set(BUCKETS):
        raise ValueError("Explicit policy bands required for all buckets")
    for bucket,(low,high) in bands.items():
        low = finite(low,"lower policy band",0.,1.)
        high = finite(high,"upper policy band",low,1.)
        if not low<=weights[bucket]<=high or (bucket not in classes and high>0):
            raise ValueError(f"Policy anchor or band infeasible for {bucket}")
    for key in ("concentration_limits","factor_limits"):
        limits=record[key]
        if not isinstance(limits,dict) or not limits:
            raise ValueError(f"Explicit {key} required")
        for name,limit in limits.items():
            _identifier(name,key)
            finite(limit,name,0.,1. if key=="concentration_limits" else float("inf"))

    if any(type(record[k]) is not bool for k in ("shorting_allowed","leverage_allowed")):
        raise ValueError("Leverage and short permissions must be explicit booleans")
    if record["tax_eligibility"] not in {"REVIEW_REQUIRED","REVIEWED_ELIGIBLE","REVIEWED_INELIGIBLE"}:
        raise ValueError("Tax and account eligibility status required")
    provenance=record["approval_provenance"]
    if not isinstance(provenance,dict) or provenance.get("status") not in {"UNAPPROVED","EXTERNAL_REVIEW_RECORDED"}:
        raise ValueError("Explicit approval provenance required")
    blockers=["INDEPENDENT_APPROVAL_REQUIRED"]
    if record["tax_eligibility"]!="REVIEWED_ELIGIBLE":
        blockers.append("TAX_AND_ACCOUNT_ELIGIBILITY_REVIEW")
    if record["shorting_allowed"] or record["leverage_allowed"]:
        blockers.append("UNSUPPORTED_IN_LONG_ONLY_RESEARCH")
    if not instruments:
        blockers.append("NO_APPROVED_INSTRUMENTS")
    return PolicyAssessment("RESEARCH_REVIEW_REQUIRED",tuple(blockers),fingerprint(record))


def strategic_family(directory=None):
    """Load committee anchors as policy hypotheses with no executable mapping."""
    path = Path(directory) if directory is not None else Path(__file__).parent/"research/strategic_policy_families.json"
    data = strict_json(path)
    if data["schema_version"]!=1 or data["status"]!="ILLUSTRATIVE_RESEARCH_ONLY" or data["execution_enabled"] is not False:
        raise ValueError("Illustrative strategic policy family required")
    for row in data["policies"].values():
        policy_weights(row["weights"])
        if row.get("approved_bands") is not None:
            raise ValueError("Illustrative family cannot carry approved bands")
    return {**data,"configuration_id":fingerprint(data)}
