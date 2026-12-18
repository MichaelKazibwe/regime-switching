"""Mandate-specific research balance sheets and account eligibility."""

from collections import defaultdict
from datetime import date
import math

from clientmandate import aware_time, finite
from investment_policy import currency_code
from portfolio_mandate_checks import priced_funding_ledger

OBLIGATION_TYPES = {
    "central_bank_reserves": {"reserve_call"},
    "ministry_of_finance": {"appropriation", "debt"},
    "public_pension": {"benefit"},
    "sovereign_wealth": {"transfer"},
    "stabilization_fund": {"fiscal_support", "contingent"},
    "development_institution": {"committed_disbursement"},
    "insurance": {"claim"},
    "endowment": {"distribution"},
}
SPENDING_MANDATES = {"sovereign_wealth", "endowment"}
ELIGIBILITY_CHECKS = {"product_access", "tax", "custody", "settlement"}


def spending_schedule(rule, *, as_of):
    """Apply a fixed or trailing-NAV spending rule using prior observed marks."""
    cutoff = aware_time(as_of)
    dates = [date.fromisoformat(day) for day in rule["payment_dates"]]
    if not dates or dates != sorted(set(dates)) or dates[0] < cutoff.date():
        raise ValueError("Unique increasing future payment dates required")
    code = currency_code(rule["currency"])
    if rule["method"] == "fixed":
        amount = finite(rule["amount"], "fixed distribution", 1e-12)
    elif rule["method"] == "trailing_nav":
        history = rule["nav_history"]
        required = rule["minimum_observations"]
        if type(required) is not int or required < 2 or not required <= len(history) <= 120:
            raise ValueError("Insufficient trailing NAV observations")
        times = [aware_time(row["observed_at"]) for row in history]
        if times != sorted(set(times)) or times[-1] > cutoff:
            raise ValueError("NAV observations must be unique, chronological and available")
        if any(currency_code(row["currency"]) != code for row in history):
            raise ValueError("Spending NAV and currency must match")
        nav_average = math.fsum(finite(row["nav"], "NAV", 1e-12) for row in history[-required:])/required
        amount = nav_average*finite(rule["rate_per_payment"], "spending rate per payment", 1e-12, 1)
    else:
        raise ValueError("Explicit supported spending rule required")
    return [dict(due=day.isoformat(), currency=code, amount=amount) for day in dates]


def asset_liability_review(profile, *, as_of, cash_accounts, obligations, assets, spot_rates,
                           quotes=(), settlement_buffer_days=0, spending_rule=None):
    """Compare same-currency discounted cashflows and independently test cash prefunding.

    Contractual asset cashflows are used for present value. Only cash and matched
    custody quotes contribute to the existing cash prefunding ledger.
    """
    as_of = aware_time(as_of)
    if profile not in OBLIGATION_TYPES:
        raise ValueError("Unsupported institutional mandate")
    if len(assets)+len(obligations) > 2000:
        raise ValueError("Institutional cashflow bound exceeded")
    base = {"profile": profile, "execution_enabled": False, "promotion_enabled": False}
    kinds = {row["kind"] for row in obligations}
    missing = OBLIGATION_TYPES[profile] - kinds
    if profile in SPENDING_MANDATES and spending_rule is not None:
        missing -= {"distribution", "transfer"}
    if missing or (profile in SPENDING_MANDATES and spending_rule is None):
        return {**base, "status": "BLOCKED_MANDATE_INPUTS", "missing_obligation_types": sorted(missing),
                "spending_rule_required": profile in SPENDING_MANDATES and spending_rule is None}
    if spending_rule is not None and kinds & {"distribution", "transfer"}:
        raise ValueError("Scheduled spending already appears among direct obligations")
    liabilities = [{key: row[key] for key in ("due","currency","amount")} for row in obligations]
    if spending_rule is not None:
        liabilities.extend(spending_schedule(spending_rule, as_of=as_of))
    funding = priced_funding_ledger(as_of=as_of, cash_accounts=cash_accounts, obligations=liabilities,
                                    quotes=quotes, settlement_buffer_days=settlement_buffer_days,
                                    optimize_quotes=True)
    flows = {"assets": defaultdict(list), "liabilities": defaultdict(list)}
    for side, rows in (("assets", assets), ("liabilities", liabilities)):
        for row in rows:
            code = currency_code(row["currency"])
            day = date.fromisoformat(row["due"])
            if day < as_of.date():
                raise ValueError("Past cashflow outside the valuation")
            amount = finite(row["amount"], "cashflow", 1e-12)
            years = (day-as_of.date()).days/365
            rate = spot_rates.get(code, {}).get(day.isoformat())
            flows[side][code].append((amount, years, rate))
    by_currency = {}
    for code in sorted(set(flows["assets"]) | set(flows["liabilities"]) | set(cash_accounts)):
        pv, duration, dv01 = {}, {}, {}
        for side in flows:
            rows = flows[side][code]
            cash = cash_accounts.get(code)
            if (any(rate is None for _, _, rate in rows) or (side == "assets" and cash is None)
                    or (side == "assets" and not rows and not cash)):
                pv[side] = duration[side] = dv01[side] = None
                continue
            values = [(amount/(1+finite(rate,"nominal spot rate",-.95,10))**years, years, rate)
                      for amount,years,rate in rows]
            opening = finite(cash["opening_cash"], "opening cash") if side=="assets" else 0.
            pv[side] = opening + math.fsum(value for value, _, _ in values)
            weighted = math.fsum(value*years for value,years,_ in values)
            duration[side] = weighted/pv[side] if pv[side] else None
            dv01[side] = .0001*math.fsum(value*years/(1+rate) for value,years,rate in values)
        av, lv = pv["assets"], pv["liabilities"]
        by_currency[code] = dict(asset_pv=av, liability_pv=lv,
            funded_ratio=av/lv if av is not None and lv else None,
            net_pv=av-lv if av is not None and lv is not None else None,
            cashflow_duration_years=duration,
            net_dv01=dv01["assets"]-dv01["liabilities"] if None not in dv01.values() else None)
    incomplete = any(row["net_pv"] is None for row in by_currency.values())
    underfunded = any(row["net_pv"] is not None and row["net_pv"] < -1e-8 for row in by_currency.values())
    return {**base,"status": "BLOCKED_VALUATION_INPUTS" if incomplete else (
        "FUNDING_REVIEW_REQUIRED" if underfunded or funding["status"]!="FUNDED_RESEARCH_ONLY" else "RESEARCH_FUNDING_CHECKS_MET"),
        "valuation_basis": "Currency-specific nominal spot curves, annual compounding and ACT/365",
        "balances": by_currency, "funding": funding, "spending_obligations": liabilities}


def eligibility_review(instruments, decisions, *, institution, account, jurisdiction, as_of):
    """Require instrument-specific, time-bounded account use decisions."""
    cutoff = aware_time(as_of)
    if not all(isinstance(value,str) and value.strip() for value in (institution, account, jurisdiction)):
        raise ValueError("Explicit institution, account and jurisdiction required")
    if not instruments or len(set(instruments)) != len(instruments):
        raise ValueError("Unique instrument identifiers required")
    rows = {}
    for symbol in instruments:
        record = decisions.get(symbol)
        if not record or (record["institution"],record["account"],record["jurisdiction"]) != (
                institution,account,jurisdiction):
            rows[symbol] = "UNAVAILABLE_SCOPE"
        elif not aware_time(record["effective_at"]) <= cutoff < aware_time(record["expires_at"]):
            rows[symbol] = "UNAVAILABLE_EFFECTIVE_DECISION"
        elif set(record["checks"]) != ELIGIBILITY_CHECKS or not record.get("source_id"):
            rows[symbol] = "UNAVAILABLE_CHECKS"
        elif any(value not in {"PASS","FAIL","UNKNOWN"} for value in record["checks"].values()):
            raise ValueError("Invalid eligibility decision")
        elif "FAIL" in record["checks"].values():
            rows[symbol] = "INELIGIBLE"
        elif "UNKNOWN" in record["checks"].values():
            rows[symbol] = "REVIEW_REQUIRED"
        else:
            rows[symbol] = "SUPPLIED_CHECKS_MET"
    return dict(status="RESEARCH_CHECKS_MET" if set(rows.values())=={"SUPPLIED_CHECKS_MET"} else "REVIEW_REQUIRED",
                instruments=rows, execution_enabled=False)
