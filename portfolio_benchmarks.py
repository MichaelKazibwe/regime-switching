"""Mandate reference policies and point-in-time USD cash carry for private research."""

import math

import numpy as np
import pandas as pd

from macrovintage import MacroVintageData


POLICIES = {
    "short": ("Treasury-bill fund", {"SGOV": 1.}, .02),
    "medium": ("60% SPY / 40% IEF", {"SPY": .60, "IEF": .40}, .05),
    "long": ("70% SPY / 30% IEF", {"SPY": .70, "IEF": .30}, .08),
    "aggregate": ("Equal mix of the three mandate sleeves", None, .05),
}


def cash_accruals(dates, vintages):
    """Apply the prior valuation day's as-known annual quote on simple ACT/365."""
    result = {}
    evidence = []
    for origin, ending in zip(dates[:-1], dates[1:], strict=True):
        cutoff = pd.Timestamp(origin).tz_localize("America/New_York") + pd.Timedelta(hours=16)
        known = vintages.as_of(cutoff).loc[:origin].dropna()
        if known.empty or (origin-known.index[-1]).days > 7:
            evidence.append(dict(origin=str(origin.date()), ending=str(ending.date()), status="MISSING_OR_STALE"))
            continue
        annual = float(known.iloc[-1])/100
        days = (ending-origin).days
        if not math.isfinite(annual) or annual <= -1 or days <= 0:
            raise ValueError("Invalid USD cash accrual inputs")
        result[ending] = annual*days/365
        evidence.append(dict(origin=str(origin.date()), ending=str(ending.date()), cutoff=cutoff.isoformat(),
                             observation=str(known.index[-1].date()), annual_yield=annual, days=days))
    return result, evidence


def load_cash_vintages(capture, manifest, directory):
    label = "DGS3MO.csv"
    digest = capture["files"].get(label)
    if not digest:
        return None
    if manifest["series"]["DGS3MO"]["sha256"] != digest:
        raise ValueError("Cash-rate vintage hashes disagree")
    return MacroVintageData.from_csv(directory/label, expected_sha256=digest)


def cap_weights(history, weights, volatility_cap):
    risk = float(np.std(history.tail(26).to_numpy() @ weights, ddof=1)*np.sqrt(52))
    return weights * min(1., volatility_cap/risk) if risk > 0 else weights


def table_lines(references):
    for candidate in references:
        if candidate["status"] != "HISTORICAL_DIAGNOSTIC":
            yield f"{candidate['label']} — unavailable ({candidate['reason']})."
            continue
        value = candidate["result"]
        yield (f"{candidate['label']} — net {value['total_return']:.2%}; invested assets "
               f"{value['invested_pnl']:+.2%}; cash interest {value['cash_interest']:+.2%}; "
               f"trading costs {value['trading_costs']:.2%} of starting capital; "
               f"mean opening cash {value['mean_opening_cash']:.2%}.")


def cash_rate_sensitivities(valuation_dates, opening_annual_rate, annual_rate_shocks):
    """Research-only paths with explicit additive annual quote shocks and ACT/365."""
    dates=pd.DatetimeIndex(valuation_dates)
    if len(dates)<2 or not dates.is_unique or not dates.is_monotonic_increasing:
        raise ValueError("Strictly increasing valuation dates required")
    elapsed=np.diff(dates.normalize().to_numpy(dtype="datetime64[D]")).astype("timedelta64[D]").astype(float)
    if np.any(elapsed<=0):
        raise ValueError("Distinct calendar valuation dates required")
    paths={}
    for name,deviation in annual_rate_shocks.items():
        changes=np.asarray(deviation,float)
        if changes.shape!=(len(elapsed),):
            raise ValueError("One documented annual-rate adjustment per period required")
        rates=opening_annual_rate+changes
        if not np.isfinite(rates).all() or np.any(rates<=-1) or np.any(rates>1):
            raise ValueError("Finite bounded cash scenario rates required")
        paths[name]=rates*elapsed/365
    return paths
