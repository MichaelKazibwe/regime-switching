"""Point-in-time institutional exposure attribution from retained source records."""

from collections import defaultdict
from datetime import datetime
import math
from pathlib import Path

from clientmandate import aware_time
from institutional_authorization import checked_json
from investment_policy import currency_code
from paper_release import safe_file
from portfolio_exposures import assess_exposures, reviewed_evidence


DIMENSIONS = ("economic_fx", "key_rate_dv01", "credit_cs01", "counterparty_ead")


def exposure_review(weights, records, *, cutoff, reporting_currency, max_age_days, limits):
    """Sum sourced signed sensitivities per unit of reporting-currency NAV.

    FX maps currencies to exposure per unit NAV. DV01 and CS01 map curve/tenor
    identifiers to reporting-currency loss per +1 bp, per unit NAV.
    EAD is gross counterparty exposure per unit NAV, with no cross-fund netting.
    Null records or dimensions remain unknown. Empty reviewed maps denote zero.
    """
    when = aware_time(cutoff)
    currency_code(reporting_currency)
    if (type(max_age_days) is not int or not 1 <= max_age_days <= 366
            or set(limits) != set(DIMENSIONS) or any(
                type(limit) not in (int,float) or not math.isfinite(limit) or limit < 0
                for limit in limits.values()
            ) or not weights or any(type(w) not in (float,int) or not math.isfinite(w) or w<0
                                    for w in weights.values())
            or not math.isclose(math.fsum(weights.values()),1.,rel_tol=0.,abs_tol=1e-8)):
        raise ValueError("Fully funded weights and explicit institutional risk limits required")
    result = {}
    for dimension in DIMENSIONS:
        totals = defaultdict(float)
        unknown = []
        sources = {}
        for symbol, weight in weights.items():
            if not weight:
                continue
            row = records.get(symbol)
            if row is not None and row["reporting_currency"] != reporting_currency:
                raise ValueError("Economic exposure reporting currency mismatch")
            if row is None or row.get(dimension) is None or not (
                0 <= (when-aware_time(row["observed_at"])).total_seconds() <= max_age_days*86400
            ):
                unknown.append(symbol)
                continue
            for key, value in row[dimension].items():
                if (not key or type(value) not in (int,float) or not math.isfinite(value)
                        or (dimension == "counterparty_ead" and value < 0)):
                    raise ValueError("Invalid reviewed sensitivity or gross EAD")
                if dimension == "economic_fx":
                    currency_code(key)
                totals[key] += value*weight
            sources[symbol] = row["source_id"]
        # The FX budget measures foreign (non-base currency) positions separately.
        comparable = {key:value for key,value in totals.items()
                      if dimension!="economic_fx" or key!=reporting_currency}
        breaches = sorted(key for key,value in comparable.items() if abs(value)>limits[dimension]+1e-12)
        result[dimension] = dict(status="REVIEW_REQUIRED" if breaches else (
            "UNAVAILABLE_INCOMPLETE_COVERAGE" if unknown else "REVIEWED_INPUTS_WITHIN_LIMIT"),
            covered_capital_weight=max(0.,1.-math.fsum(weights[symbol] for symbol in unknown)),
            unknown_symbols=sorted(unknown), covered_contributions=dict(totals),
            portfolio_exposures=None if unknown else dict(totals), breaches=breaches,
            sources=sources)
    return dict(dimensions=result, reporting_currency=reporting_currency,
                execution_enabled=False, promotion_enabled=False)


def reviewed_source_records(root, refs, *, cutoff, scope, purpose):
    """Load exact retained normalized records after review and use-rights checks.

    The artifact itself contains the values. Its digest and reviewer metadata must
    be verified against a separate institutional attestation for any formal use.
    """
    when = aware_time(cutoff)
    if len(refs)>10000:
        raise ValueError("Reviewed source record limit exceeded")
    records = {}
    for key, ref in refs.items():
        path = safe_file(Path(root),ref["path"])
        row = checked_json(path,ref["sha256"])
        observed, available, reviewed, rights_until = (
            aware_time(row[field]) for field in ("observed_at","available_at","reviewed_at","rights_until")
        )
        if (row["scope"] != scope or row["record_id"] != key or row["purpose"] != purpose
                or not observed <= available <= reviewed <= when < rights_until
                or any(not isinstance(row[field],str) or not row[field].strip() for field in (
                    "source_id","reviewer","rights_receipt_id"))):
            raise ValueError("Reviewed evidence scope, provenance, chronology or use rights are invalid")
        records[key] = row
    return records


def holdings_review(weights, holdings_root, *, cutoff, expected_sha256=None, reporting_currency="USD"):
    """Reuse the existing reviewed constituent controls without inferring exposures."""
    if holdings_root is None:
        return {"status":"UNAVAILABLE_REVIEWED_HOLDINGS","execution_qualified":False}
    now = cutoff if isinstance(cutoff,datetime) else aware_time(cutoff)
    own_cash = f"{currency_code(reporting_currency)}_CASH"
    if own_cash != "USD_CASH":
        weights = dict(weights)
        if weights.get("USD_CASH",0) > 0:
            # The legacy assessor reserves USD_CASH for the base-cash exclusion.
            raise ValueError("Non-base dollar cash requires a distinct reviewed deposit instrument ID")
        weights["USD_CASH"] = weights.pop(own_cash,0.)

    pinned = (checked_json(Path(holdings_root)/"manifest.json",expected_sha256)
              if expected_sha256 is not None else None)
    evidence = reviewed_evidence(holdings_root,now)
    if pinned is not None and (evidence["source_hashes"]["manifest.json"] != expected_sha256 or any(
        pinned[key] != evidence[key] for key in ("records","limits","minimum_coverage","max_age_days")
    )):
        raise ValueError("Holdings manifest changed during review")
    if (type(evidence["minimum_coverage"]) not in (int, float)
            or type(evidence["max_age_days"]) is not int):
        raise ValueError("Numeric coverage and integer freshness required")
    for symbol, record in evidence["records"].items():
        normalized = checked_json(safe_file(Path(holdings_root), record["source_file"]), record["source_sha256"])
        if (normalized.get("symbol") != symbol or normalized.get("as_of") != record["as_of"]
                or normalized.get("constituents") != record["constituents"]
                or normalized.get("capital_scope") != "LONG_ONLY_CAPITAL_HOLDINGS"):
            raise ValueError("Reviewed normalized holdings do not reconcile to the retained source")
        receipt = record.get("rights_receipt_id")
        if not isinstance(receipt, str) or not receipt.strip() or not now < aware_time(record["rights_until"]):
            raise ValueError("Current reviewed holdings use-rights evidence required")
        observed = datetime.fromisoformat(record["as_of"]).date()
        available = aware_time(record["available_at"])
        reviewed = aware_time(record["reviewed_at"])
        if observed > available.date() or not available <= reviewed <= now:
            raise ValueError("Holdings chronology is invalid")
        for row in record["constituents"]:
            if (type(row.get("weight")) not in (int, float)
                    or not math.isfinite(row["weight"]) or row["weight"] < 0
                    or any(not isinstance(row.get(k), str) or not row[k].strip()
                           or row[k] != row[k].strip() for k in evidence["limits"])):
                raise ValueError("Numeric capital and unambiguous exposure identifiers required")
    rows = assess_exposures(weights,evidence["records"],now.date(),limits=evidence["limits"],
                            minimum_coverage=evidence["minimum_coverage"],max_age_days=evidence["max_age_days"])
    from portfolio_holdings_diagnostics import overlap_and_duration

    return {**rows,"source_hashes":evidence["source_hashes"],"authority":evidence["authority"],
            "capital_scope":"LONG_ONLY_CAPITAL_HOLDINGS",
            "overlap":overlap_and_duration(weights,evidence)}
