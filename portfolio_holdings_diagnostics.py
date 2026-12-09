"""Look-through diagnostics for evidence already reviewed for a publication."""

from datetime import datetime
import math
from collections import defaultdict

from portfolio_exposures import reviewed_evidence


def overlap_and_duration(weights, evidence):
    """Measure only known issuer overlap and documented duration."""
    cutoff = datetime.fromisoformat(evidence["cutoff"]).date()
    issuer_weights = defaultdict(dict)
    duration_weighted = duration_covered = issuer_covered = 0.
    risky = sum(w for symbol, w in weights.items() if symbol != "USD_CASH")
    for symbol, weight in weights.items():
        record = evidence["records"].get(symbol)
        if symbol == "USD_CASH" or not weight or not record:
            continue
        as_of = datetime.fromisoformat(record["as_of"]).date()
        if not 0 <= (cutoff - as_of).days <= evidence["max_age_days"]:
            continue
        rows = record["constituents"]
        if (not rows or any(not math.isfinite(row["weight"]) or row["weight"] < 0 for row in rows)
                or abs(sum(row["weight"] for row in rows) - 1.) > 1e-6
                or any(not row.get("issuer") for row in rows)):
            raise ValueError("Normalized reviewed issuer weights required")
        issuer_covered += weight
        for row in rows:
            capital = row["weight"] * weight
            if capital <= 0:
                continue
            by_fund = issuer_weights[row["issuer"]]
            by_fund[symbol] = by_fund.get(symbol, 0.) + capital
            duration = row.get("modified_duration_years")
            if (isinstance(duration, (int, float)) and not isinstance(duration, bool)
                    and math.isfinite(duration) and duration >= 0.):
                duration_weighted += duration * capital
                duration_covered += capital
    overlaps = [
        dict(issuer=issuer, funds=sorted(funds), combined_weight=sum(funds.values()),
             shared_weight=sum(funds.values()) - max(funds.values()))
        for issuer, funds in issuer_weights.items() if len(funds) > 1
    ]
    overlaps.sort(key=lambda row: (-row["shared_weight"], row["issuer"]))
    return dict(status="REVIEWED_INPUTS", issuer_coverage=issuer_covered / risky if risky else None,
                known_overlap=overlaps[:10],
                duration_covered_capital=duration_covered,
                covered_capital_duration_years=duration_weighted / duration_covered if duration_covered else None)


def fx_illustration(exposure, risky_capital):
    """Standalone translation shock on fully documented economic currency weights."""
    currencies = exposure.get("exposures", {}).get("currency", {})
    coverage = exposure.get("covered_risky_fraction")
    if (risky_capital <= 0 or not isinstance(coverage, (float, int))
            or abs(1. - coverage) > 1e-8 or not currencies
            or any(not math.isfinite(w) or w < 0 for w in currencies.values())
            or abs(sum(currencies.values()) - risky_capital) > 1e-6):
        return None
    non_usd = sum(w for name, w in currencies.items() if name.strip().upper() != "USD")
    return dict(non_usd_unhedged_weight=non_usd, non_usd_currency_shock=-.10,
                illustrative_return=-.10 * non_usd)

def publication_holdings(research, holdings_root):
    """Only reuse the same point-in-time holdings evidence bound to the release."""
    sealed = research.get("holdings_evidence")
    if not holdings_root or not sealed:
        return {"status": "NOT_SUPPLIED"}
    evidence = reviewed_evidence(holdings_root, datetime.fromisoformat(sealed["cutoff"]))
    if evidence["source_hashes"] != sealed["source_hashes"]:
        return {"status": "RELEASE_EVIDENCE_MISMATCH"}
    return {key: overlap_and_duration({r["symbol"]: r["weight"] for r in candidate["allocations"]}, evidence)
            for key, candidate in research["candidates"].items()}
