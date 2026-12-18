"""Indicative UGX/USD research conversion. This module has no funding interface."""

from datetime import datetime, date, timedelta
from decimal import Decimal, ROUND_HALF_UP, localcontext
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from strategy_integrity import fingerprint, strict_json

PAIR = "UGX_PER_USD"
MINOR_UNIT = {"USD": Decimal("0.01"), "UGX": Decimal("1")}
VALUE = re.compile(r"-?(?:0|[1-9][0-9]{0,15})(?:\.[0-9]{1,10})?")
KAMPALA = ZoneInfo("Africa/Kampala")


def decimal_input(value, *, label, minimum, maximum):
    if not isinstance(value, str) or not VALUE.fullmatch(value):
        raise ValueError(f"{label} must be a plain decimal with up to 10 fractional digits.")
    result = Decimal(value)
    if not minimum <= result <= maximum:
        raise ValueError(f"{label} is outside the supported range.")
    return result


def rate_value(value):
    return decimal_input(value, label="UGX per USD", minimum=Decimal("0.0000000001"),
                         maximum=Decimal("1000000000"))


def money(value, currency):
    return format(value.quantize(MINOR_UNIT[currency], rounding=ROUND_HALF_UP), "f")


def report_date(value):
    if not isinstance(value, str):
        raise ValueError("An ISO calendar date is required.")
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError("An ISO calendar date is required.")
    return day


def approved_quotes(path, now):
    """Read an operator-approved, read-only snapshot of licensed indicative rates."""
    if not path:
        return {}, None
    path = Path(path)
    try:
        if path.is_symlink() or path.stat().st_size > 2_000_000:
            raise ValueError("Invalid FX registry")
        registry = strict_json(path)
        if (registry["schema_version"] != 1 or registry["pair"] != PAIR
                or registry["status"] != "APPROVED_FOR_PRIVATE_INDICATIVE_DISPLAY"):
            raise ValueError("Invalid FX registry")
        ttl = registry["freshness_hours"]
        fields = ("source", "rights_reference", "approved_by")
        if (type(ttl) is not int or not 1 <= ttl <= 168
                or not all(isinstance(registry[key], str) and 0 < len(registry[key].strip()) <= 200
                           for key in fields)
                or not isinstance(registry["quotes"], list) or not 1 <= len(registry["quotes"]) <= 5000):
            raise ValueError("Invalid FX registry")
        quotes = {}
        for row in registry["quotes"]:
            if set(row) != {"date", "observed_at", "received_at", "rate"}:
                raise ValueError("Invalid FX observation")
            day = report_date(row["date"])
            observed = datetime.fromisoformat(row["observed_at"])
            received = datetime.fromisoformat(row["received_at"])
            if (observed.utcoffset() is None or received.utcoffset() is None
                    or observed.astimezone(KAMPALA).date() != day
                    or not observed <= received <= now or day in quotes):
                raise ValueError("Invalid FX observation")
            rate_value(row["rate"])
            item = {**row, "pair": PAIR, "source": registry["source"], "kind": "APPROVED_INDICATIVE"}
            quotes[day] = {**item, "quote_id": fingerprint(item)}
        return quotes, timedelta(hours=ttl)
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise ValueError("The approved indicative rate file is invalid or unavailable.") from error


def quote_status(path, now):
    try:
        quotes, freshness = approved_quotes(path, now)
    except ValueError:
        return {"status": "UNAVAILABLE", "quote": None}
    if not quotes:
        return {"status": "UNCONFIGURED", "quote": None}
    quote = quotes[max(quotes)]
    fresh = now - datetime.fromisoformat(quote["observed_at"]) <= freshness
    return {"status": "CURRENT" if fresh else "STALE", "quote": quote,
            "freshness_hours": int(freshness.total_seconds() // 3600)}


def conversion_quote(body, path, now):
    mode = body["mode"]
    if mode == "manual" and set(body) == {"mode", "currency", "amount", "rate"}:
        rate_value(body["rate"])
        item = {"kind": "ENTERED_ASSUMPTION", "source": "User-entered rate", "pair": PAIR,
                "rate": body["rate"], "date": None, "observed_at": None}
        return {**item, "quote_id": fingerprint(item)}
    if mode == "latest" and set(body) == {"mode", "currency", "amount", "quote_id"}:
        result = quote_status(path, now)
        if result["status"] != "CURRENT":
            raise ValueError("A current approved indicative rate is unavailable.")
        if body["quote_id"] != result["quote"]["quote_id"]:
            raise ValueError("The rate changed. Refresh the quote before recalculating.")
        return result["quote"]
    if mode == "historical" and set(body) == {"mode", "currency", "amount", "date"}:
        quotes, _ = approved_quotes(path, now)
        quote = quotes.get(report_date(body["date"]))
        if quote is None:
            raise ValueError("There is no approved observation on the selected date.")
        return quote
    raise ValueError("Invalid conversion fields.")


def calculate_fx(body, path, *, now):
    output = {"calculated_at": now.isoformat(), "execution_enabled": False,
              "fees_included": False, "settled_amount": None}
    with localcontext() as context:
        context.prec = 48
        if body.get("mode") in {"stress", "historical_returns"}:
            return {**output, **return_scenario(body, path, now)}
        currency = body.get("currency")
        if currency not in ("UGX", "USD") or "mode" not in body:
            raise ValueError("Choose UGX or USD and a conversion mode.")
        amount = decimal_input(body.get("amount"), label="Amount", minimum=Decimal("0"),
                               maximum=Decimal("1000000000000"))
        if amount != amount.quantize(MINOR_UNIT[currency]):
            raise ValueError("Use whole shillings or at most two USD decimal places.")
        quote = conversion_quote(body, path, now)
        rate = rate_value(quote["rate"])
        target = "USD" if currency == "UGX" else "UGX"
        estimate = amount / rate if currency == "UGX" else amount * rate
        return {**output, "mode": body["mode"], "quote": quote, "original_currency": currency,
                "original_amount": money(amount, currency), "estimated_currency": target,
                "estimated_amount": money(estimate, target)}


def return_scenario(body, path, now):
    percentages = dict(minimum=Decimal("-100"), maximum=Decimal("10000"))
    portfolio = decimal_input(body.get("portfolio_return"), label="USD portfolio return", **percentages)
    benchmark = decimal_input(body.get("benchmark_return"), label="USD benchmark return", **percentages)
    required = {"mode", "portfolio_return", "benchmark_return"}
    if body["mode"] == "stress" and set(body) == required | {"fx_change", "liability", "rate"}:
        fx_change = decimal_input(body["fx_change"], label="Change in UGX per USD", **percentages)
        if fx_change <= -100:
            raise ValueError("The ending exchange rate must stay positive.")
        opening = rate_value(body["rate"])
        ending = opening * (1 + fx_change / 100)
        liability = decimal_input(body["liability"], label="UGX liability", minimum=Decimal("0"),
                                  maximum=Decimal("1000000000000"))
        if liability != liability.quantize(MINOR_UNIT["UGX"]):
            raise ValueError("Enter the liability in whole shillings.")
        evidence = {"liability_ugx": money(liability, "UGX"), "liability_usd_at_start": money(liability / opening, "USD"),
                    "liability_usd_under_stress": money(liability / ending, "USD"),
                    "opening_rate": format(opening, "f"), "ending_rate": format(ending, "f"),
                    "rate_basis": "ENTERED_ASSUMPTION"}
    elif body["mode"] == "historical_returns" and set(body) == required | {"start_date", "end_date"}:
        quotes, _ = approved_quotes(path, now)
        start, end = report_date(body["start_date"]), report_date(body["end_date"])
        if start >= end or start not in quotes or end not in quotes:
            raise ValueError("Choose two ordered dates with approved FX observations.")
        opening, ending = rate_value(quotes[start]["rate"]), rate_value(quotes[end]["rate"])
        evidence = {"opening_quote": quotes[start], "ending_quote": quotes[end],
                    "rate_basis": "DATED_INDICATIVE_OBSERVATIONS"}
    else:
        raise ValueError("Invalid FX scenario fields.")
    ratio = ending / opening

    def display(value):
        return format(value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP), "f")

    return {"mode": body["mode"], **evidence, "return_basis": "USER_ENTERED_USD_RETURNS",
            "portfolio_usd_return_pct": format(portfolio, "f"),
            "benchmark_usd_return_pct": format(benchmark, "f"),
            "fx_change_pct": display((ratio - 1) * 100),
            "portfolio_ugx_return_pct": display((1 + portfolio / 100) * ratio * 100 - 100),
            "benchmark_ugx_return_pct": display((1 + benchmark / 100) * ratio * 100 - 100)}
